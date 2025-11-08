"""src.workflow.py
인스타그램 릴스 게시물 처리 파이프라인입니다.
"""
from src.modules.preprocess.sns import get_instagram_content
from src.modules.preprocess.sns import get_youtube_content
from src.modules.preprocess.audio import get_audio
from src.modules.models.stt import get_transcription
from src.modules.models.llm import get_response
from src.modules.models.ocr import get_post_text
from src.modules.preprocess.video import get_video_dimensions
from src.modules.preprocess.video import extract_unique_subtitle_frames
from src.modules.preprocess.video import calculate_roi_coordinates


# TODO: 릴스/사진 게시물 파이프라인 각각 구현해야 함

# 릴스 처리 파이프라인 
def process_reel(reel_url: str):
    """
    인스타그램 릴스 URL을 입력받아 모든 처리 파이프라인을 실행하고 최종 결과를 반환합니다.
    모든 단계에서 예외 처리를 수행하여 안정성을 확보합니다.

    Args:
        - reel_url(str): 릴스 URL
    
    Returns:
        - result(str): 릴스의 장소 정보 정리본 문자열
    """
    try:
        # 1. 비디오/캡션 가져오기
        video_stream, caption = get_instagram_content(reel_url)
        if not video_stream:
            print("❌ 비디오 스트림을 가져오지 못했습니다.")
            return None

        # 2. 오디오 추출하기
        audio_stream = get_audio(video_stream)
        if not audio_stream:
            print("❌ 오디오 스트림을 추출하지 못했습니다.")
            return None

        # 3. 음성 텍스트 변환 (STT)
        transcription = get_transcription(audio_stream)

        # 비디오 스트림 처음으로 되돌림
        # video_stream.seek(0) <- 삭제 (get_video_dimensions에서 진행)

        # 4-1. ROI 좌표 추출 
        video_width, video_height = get_video_dimensions(video_stream)
        if video_width is None: 
            print("❌ 비디오 크기를 분석하지 못했습니다. (ffprobe 오류)")
            return None
        
        # ----- 설정값은 workflow에서 결정합니다. -----
        ROI_Y_START_PERCENT = 0.60 # 하단 40% 시작 지점
        ROI_HEIGHT_PERCENT = 0.40 # 높이 40%
        SAMPLE_FPS = 2
        HASH_THRESHOLD = 5 
        # --------------------------------------------- 

        # 4-2. 관심 영역 설정 (roi_rect 계산)
        roi_rect = calculate_roi_coordinates(
            video_width,
            video_height,
            ROI_Y_START_PERCENT,
            ROI_HEIGHT_PERCENT
        )

        # 비디오 스트림 처음으로 되돌림 (크기 분석 시 사용했으므로)
        # video_stream.seek(0) <- 삭제 (extract_unique_subtilte에서 진행)


        # 4-3. 비디오 프레임 추출 
        unique_image_frames = extract_unique_subtitle_frames(
            video_stream, 
            roi_rect = roi_rect,
            sample_fps = SAMPLE_FPS,
            hash_threshold=HASH_THRESHOLD
        )

        # 4-4. 비디오 프레임에서 텍스트 추출(OCR)
        print(f"✅ {len(unique_image_frames)}개의 프레임에서 OCR 텍스트 추출 중...")
        ocr_text_list = []

        for timestamp, frame_stream in unique_image_frames:
            text_from_frame = get_post_text(frame_stream)
            if text_from_frame:
                ocr_text_list.append(text_from_frame)
        
        # 추출된 모든 텍스트 하나의 문자열로 결합 (공백으로 구분)
        video_transcription = " ".join(ocr_text_list)
        print("✅ 비디오 텍스트 추출 완료")

        # 5. LLM으로 정보 가공
        result = get_response(caption, transcription, video_transcription)
        if not result:
            print("❌ LLM 응답을 받지 못했습니다.")
            return None
        
        return result

    except Exception as e:
        print(f"❌ 파이프라인 실행 중 예기치 않은 오류가 발생했습니다: {e}")
        return None

# 유투브 숏츠 처리 파이프라인 
def process_shorts(shorts_url: str):
    """
    유투브 숏츠 URL을 입력받아 모든 처리 파이프라인을 실행하고 최종 결과를 반환합니다.
    모든 단계에서 예외 처리를 수행하여 안정성을 확보합니다.

    Args:
        - shorts_url(str): 숏츠 URL
    
    Returns:
        - result(str): 숏츠의 장소 정보 정리본 문자열
    """

    try: 
        # 1. 비디오/캡션 가져오기
        video_stream, caption = get_youtube_content(shorts_url)
        if not video_stream:
            print("❌ 비디오 스트림을 가져오지 못했습니다.")
            return None
        
        # 2. 오디오 추출하기 
        audio_stream = get_audio(video_stream)
        if not audio_stream:
            print("❌ 오디오 스트림을 가져오지 못했습니다. ")
            return None
        
        # 3. 음성 텍스트 변환 (STT)
        transcription = get_transcription(audio_stream)

        # 4-1. ROI 좌표 추출
        video_width, video_height = get_video_dimensions(video_stream)
        if video_width is None: 
            print("❌ 비디오 크기를 분석하지 못했습니다. (ffprobe 오류)")
            return None
        
        # ----- 설정값은 workflow에서 결정합니다. -----
        ROI_Y_START_PERCENT = 0.60 # 하단 40% 시작 지점
        ROI_HEIGHT_PERCENT = 0.40 # 높이 40%
        SAMPLE_FPS = 2
        HASH_THRESHOLD = 5 
        # --------------------------------------------- 

        # 4-2. 관심 영역 설정 (roi_rect 계산)
        roi_rect = calculate_roi_coordinates(
            video_width,
            video_height,
            ROI_Y_START_PERCENT,
            ROI_HEIGHT_PERCENT
        )

        # 4-3. 비디오 프레임 추출
        unique_image_frames = extract_unique_subtitle_frames(
            video_stream,
            roi_rect = roi_rect,
            smaple_fps = SAMPLE_FPS,
            hash_threshol = HASH_THRESHOLD
        )

        # 4-4. 비디오 프레임에서 텍스트 추출 (ROI)
        print(f"✅ {len(unique_image_frames)}개의 프레임에서 OCR 텍스트 추출 중...")
        ocr_text_list = []

        for timestamp, frame_stream in unique_image_frames:
            text_from_frame = get_post_text(frame_stream)
            if text_from_frame:
                ocr_text_list.append(text_from_frame)
        
        # 추출된 모든 텍스트 하나의 문자열로 결합 (공백으로 구분)
        video_transcription = " ".join(ocr_text_list)
        print("✅ 비디오 텍스트 추출 완료")

        # 5. LLM으로 정보 가공
        result = get_response(caption, transcription, video_transcription)
        if not result:
            print("❌ LLM 응답을 받지 못했습니다.")
            return None
        
        return result

    except Exception as e:
        print(f"❌ 파이프라인 실행 중 예기치 않은 오류가 발생했습니다: {e}")
        return None


