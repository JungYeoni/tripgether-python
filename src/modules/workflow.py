"""src.workflow.py
인스타그램 릴스 게시물 처리 파이프라인입니다.
"""
from src.modules.preprocess.instagram import get_reel_video
from src.modules.preprocess.audio import get_reel_audio
from src.modules.models.stt import get_reel_transcription
from src.modules.models.llm import get_response


# TODO: 릴스/사진 게시물 파이프라인 각각 구현해야 함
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
        video_stream, caption = get_reel_video(reel_url)
        if not video_stream:
            print("❌ 비디오 스트림을 가져오지 못했습니다.")
            return None

        # 2. 오디오 추출하기
        audio_stream = get_reel_audio(video_stream)
        if not audio_stream:
            print("❌ 오디오 스트림을 추출하지 못했습니다.")
            return None

        # 3. 음성 텍스트 변환 (STT)
        transcription = get_reel_transcription(audio_stream)
            
        # 4. LLM으로 정보 가공
        result = get_response(caption, transcription)
        if not result:
            print("❌ LLM 응답을 받지 못했습니다.")
            return None

        return result

    except Exception as e:
        print(f"❌ 파이프라인 실행 중 예기치 않은 오류가 발생했습니다: {e}")
        return None



