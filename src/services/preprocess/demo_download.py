import json
import logging
import traceback
from urllib.parse import quote
from scrapfly import ScrapeConfig
from src.services.scraper import scrapfly_client_init, extract_instagram_id
from src.core.config import settings

logger = logging.getLogger(__name__)

def extract_caption_from_instagram(url: str) -> str:
    """
    Instagram URL로부터 ScrapFly를 사용해 캡션만 추출하는 함수
    (비디오 다운로드 없이 caption만 반환)
    """
    client = scrapfly_client_init()
    if not client:
        logger.error("ScrapFly 클라이언트 초기화 실패 — 요청 중단")
        return ""

    shortcode = extract_instagram_id(url)
    logger.info(f"[{shortcode}] ScrapFly로 GraphQL 캡션 요청 시작")

    try:
        # GraphQL 변수 구성
        variables = {
            "shortcode": shortcode,
            "fetch_tagged_user_count": None,
            "hoisted_comment_id": None,
            "hoisted_reply_id": None
        }

        # URL 인코딩된 페이로드 구성
        body = f"variables={quote(json.dumps(variables, separators=(',', ':')))}&doc_id={settings.INSTAGRAM_POST_DOC_ID}"

        # ScrapFly API 요청
        result = client.scrape(ScrapeConfig(
            url="https://www.instagram.com/graphql/query",
            method="POST",
            body=body,
            headers={
                "content-type": "application/x-www-form-urlencoded",
                "x-ig-app-id": settings.INSTAGRAM_APP_ID,
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/120.0.0.0 Safari/537.36"
                ),
            },
            asp=True,      # 인스타 차단 우회
            country="US",  # 미국 프록시
            timeout=15.0
        ))

        # 응답 데이터 검증
        if not result.content or not result.content.strip():
            logger.error(f"[{shortcode}] ScrapFly 응답이 비어 있습니다.")
            raise ValueError("ScrapFly로부터 빈 응답을 받았습니다.")

        # JSON 파싱
        try:
            data = json.loads(result.content)
        except Exception:
            logger.error(f"[{shortcode}] JSON 파싱 실패 — 응답 일부: {result.content[:300]}")
            raise ValueError("ScrapFly 응답이 JSON 형식이 아닙니다.")

        # media 데이터 추출
        media_data = (
            data.get("data", {}).get("xdt_shortcode_media")
            or data.get("data", {}).get("shortcode_media")
        )

        if not media_data:
            logger.error(f"[{shortcode}] GraphQL 응답에 media 데이터가 없습니다. 응답: {str(data)[:200]}")
            raise ValueError("GraphQL 응답에 media 데이터가 없습니다.")

        # 캡션 텍스트 추출
        caption = (
            media_data.get("edge_media_to_caption", {})
            .get("edges", [{}])[0]
            .get("node", {})
            .get("text", "")
        )

        if not caption:
            logger.warning(f"[{shortcode}] 본문 캡션이 존재하지 않습니다.")
        else:
            logger.info(f"[{shortcode}] 캡션 추출 완료 (앞 100자): {caption[:100]}")

        return caption

    except Exception as e:
        logger.exception(f"[{shortcode}] 캡션 추출 중 오류 발생: {e}")
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Instagram 캡션 추출 실패: {str(e)}")
