"""src.services.workflow
인스타그램 릴스 게시물 처리 파이프라인입니다.
"""
import logging
from urllib.parse import urlparse
from io import BytesIO

from src.services.preprocess.sns import(
    get_instagram_content,
    get_youtube_content,
    get_instagram_content_ytdlp,
    get_instagram_image_content,
    get_instagram_content_alt
)

from src.services.video_pipeline import run_video_pipeline 
from src.services.stt import get_transcription
from src.services.llm import get_llm_response
from src.services.ocr import extract_text_from_image
from src.services.preprocess.audio import get_audio

from src.services.preprocess.demo_download import extract_caption # NOTE: 데모용
from src.models import ExtractionState
from src.core.exceptions import CustomError

logger = logging.getLogger(__name__)

# =============================================
# SNS 플랫폼 별 라우팅 함수
# =============================================
def sns_router(state: ExtractionState):
    """
    URL을 분석하여 YouTube 또는 Instagram 비디오 ID를 추출합니다.
    
    Args:
        url: YouTube 또는 Instagram URL
        
    Raises:
        ValueError: 지원하지 않는 플랫폼이거나 유효하지 않은 URL인 경우
    """
    url = state.get('sourceUrl')
    parsed = urlparse(url)
    domain = parsed.netloc.lower()
    
    # YouTube 체크
    if 'youtube.com' in domain or 'youtu.be' in domain:
        logger.info("YouTube 플랫폼 감지")
        state.update({'siteDomain': 'youtube'})
        return get_youtube_content(state)

    # Instagram 체크
    elif 'instagram.com' in domain:
        logger.info("Instagram 플랫폼 감지")
        state.update({'siteDomain': 'instagram'})
        
        path = parsed.path.lower()

        # /p/ (이미지 게시물)일 때
        if "/p/" in path:
          # ScrapFly 이미지 우선
          stream, caption = get_instagram_image_content(state)
          if stream:
              return stream, caption
  
          # gallery-dl 폴백
          stream, caption = get_instagram_content_alt(state)
          if stream:
              return stream, caption
  
          # yt-dlp 마지막 폴백
          return get_instagram_content_ytdlp(state)

        # /reel/, /reels/, /tv/ (영상 게시물)
        elif "/reel/" in path or "/reels/" in path or "/tv/" in path:
            # yt-dlp → gallery-dl 순서
            stream, caption = get_instagram_content_ytdlp(state)
            if stream:
                return stream, caption
            return get_instagram_content_alt(state)

    # 그 외
    else:
        raise CustomError(f"지원하지 않는 플랫폼입니다: {domain}")

# =============================================
# 메인 처리 파이프라인 함수
# =============================================
def run_video_workflow(state: ExtractionState):
    """
    인스타그램 릴스 URL을 입력받아 모든 처리 파이프라인을 실행하고 최종 결과를 반환합니다.
    모든 단계에서 예외 처리를 수행하여 안정성을 확보합니다.

    Args:
        - url(str): 릴스 URL
    
    Returns:
        - result(str): 릴스의 장소 정보 정리본 문자열
    """
    try:
         # extractedData 초기화
        state["extractedData"] = {}

        # 1. 비디오/캡션 가져오기
        video_stream, caption = sns_router(state)
        if not video_stream:
            raise CustomError("비디오 스트림을 가져오지 못했습니다")
        
        state["extractedData"]["videoStream"] = video_stream
        state["extractedData"]["captionText"] = caption
        logger.info("비디오 및 캡션 스트림 획득 완료")

        # 2. 오디오 추출하기
        logger.info("오디오 추출 중...")
        audio_stream = get_audio(video_stream)
        if not audio_stream:
            raise CustomError("오디오 스트림을 추출하지 못했습니다")
        
        state["extractedData"]["audioStream"] = audio_stream
        logger.info("오디오 스트림 추출 완료")

        # 3. 음성 텍스트 변환 (STT)
        logger.info("STT 변환 중...")
        transcription = get_transcription(audio_stream)
        if not transcription:
            raise CustomError("음성 텍스트 변환에 실패했습니다")
        
        state["extractedData"]["transcriptionText"] = transcription
        logger.info("음성 텍스트 변환 완료")

        # 4. 영상 분석 단계
        logger.info("영상 기반 텍스트 추출 중...")
        video_transcription = run_video_pipeline(video_stream)
        state["extractedData"]["ocrText"] = video_transcription
        
        # 5. LLM으로 정보 가공 - 딕셔너리를 인자로 전달 
        text_sources = {
            "caption": caption,
            "stt": transcription,
            "ocr": video_transcription
        }

        result = get_llm_response(text_sources)
        # if not result:
        #     raise CustomError("LLM 응답을 받지 못했습니다")

        logger.info("장소 추출 파이프라인 완료")
        return result

    except CustomError:
        raise  # CustomError는 그대로 전달

    except Exception as e:
        logger.exception(f"파이프라인 실행 중 예기치 않은 오류 발생")
        raise CustomError(f"파이프라인 처리 실패: {str(e)}")


def run_image_workflow(state: ExtractionState):
    """
    인스타그램 '사진(포스트/캐러셀)' URL을 입력받아
    이미지 OCR 텍스트와 캡션을 LLM에 전달해 장소 정보를 생성합니다.
    """
    try:
        # 1) 이미지/캡션 가져오기
        image_stream, caption = sns_router(state)
        if not image_stream:
            raise CustomError("이미지 스트림을 가져오지 못했습니다")

        # 안전: 혹시 앞에서 읽혔을 수 있으니 스트림 포인터 리셋
        try:
            image_stream.seek(0)
        except Exception:
            pass

        # 2) 이미지 OCR
        image_text = extract_text_from_image(image_stream) or ""
        logger.info("이미지 텍스트 추출 완료")

        # 3) LLM 가공 
        text_sources = {
            "caption": caption,
            "ocr": image_text
            # "stt" 키는 아예 전달하지 않음. 
        }

        result = get_llm_response(text_sources)
        # if not result:
        #     raise CustomError("LLM 응답을 받지 못했습니다")

        logger.info("이미지 장소 추출 파이프라인 완료")
        return result

    except CustomError:
        raise  # CustomError는 그대로 전달

    except Exception as e:
        logger.exception(f"이미지 파이프라인 실행 중 예기치 않은 오류 발생")
        raise CustomError(f"이미지 처리 실패: {str(e)}")


# NOTE: 데모용 간소화 파이프라인
def demo_process(url: str):
    """
    데모용 간소화 파이프라인: 
    인스타그램 릴스 URL에서 비디오와 캡션을 가져와 
    캡션만 LLM에 전달해 장소 정보를 생성합니다.
    """
    try:
        caption = extract_caption(url)
        result = get_llm_response(caption)

        print(f"결과: {result}")
        if not result:
            raise CustomError("LLM 응답을 받지 못했습니다")

        logger.info("데모 장소 추출 파이프라인 완료")
        return result

    except CustomError:
        raise

    except Exception as e:
        logger.exception(f"데모 파이프라인 실행 중 예기치 않은 오류 발생")
        raise CustomError(f"데모 파이프라인 처리 실패: {str(e)}")