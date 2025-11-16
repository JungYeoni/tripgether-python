"""src.services.workflow
인스타그램 릴스 게시물 처리 파이프라인입니다.
"""
import logging
from urllib.parse import urlparse

from src.services.preprocess.sns import(
    get_instagram_content,
    get_youtube_content,
    get_instagram_content_ytdlp,
    get_instagram_image_content,
    get_instagram_content_alt
)

from src.models import ExtractionState
from src.core.exceptions import CustomError

logger = logging.getLogger(__name__)


# =============================================
# Content Type 별 라우팅 함수
# =============================================
def type_router(state: ExtractionState):
    """
    Instagram의 Video, Image에 따른 분기
    """
    sns_platform = state.get('snsPlatform')
    content_type = state.get('contentType')

    try:
        if sns_platform == 'youtube':
            return get_youtube_content(state)

        elif sns_platform == 'instagram':
            if content_type == 'image':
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
            elif content_type == 'video':
                # yt-dlp → gallery-dl 순서
                stream, caption = get_instagram_content_ytdlp(state)
                if stream:
                    return stream, caption
                return get_instagram_content_alt(state)
        
        else:
            raise CustomError(f"지원하지 않는 타입입니다: {content_type}")
    except:
        raise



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
    # Load URL
    url = state.get('snsUrl')
    parsed = urlparse(url)
    domain = parsed.netloc.lower()
    
    # YouTube 체크
    if 'youtube.com' in domain or 'youtu.be' in domain:
        logger.info("YouTube 플랫폼 감지")
        state.update({'snsPlatform': 'youtube'})
        state.update({'contentType': 'video'})

    # Instagram 체크
    elif 'instagram.com' in domain:
        logger.info("Instagram 플랫폼 감지")
        state.update({'snsPlatform': 'instagram'})
        
        path = parsed.path.lower()

        # /p/ (이미지 게시물)일 때
        if "/p/" in path:
            state.update({'contentType': 'image'})
        # /reel/, /reels/, /tv/ (영상 게시물)
        elif "/reel/" in path or "/reels/" in path or "/tv/" in path:
            state.update({'contentId': 'video'})
    
    # 그 외
    else:
        raise CustomError(f"지원하지 않는 플랫폼입니다: {domain}")
    
    return type_router(state)