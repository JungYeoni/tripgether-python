"""src.modules.preprocess.instagram.py
인스타그램 릴스 게시물을 다운로드 합니다.
(ScrapFly API 사용 버전)
"""
import json
import requests
from io import BytesIO
from urllib.parse import quote
from scrapfly import ScrapflyClient, ScrapeConfig
from src.core.config import settings


try:
    client = ScrapflyClient(key=settings.SCRAPFLY_KEY, max_concurrency=5)
except AttributeError:
    print("❌ 오류: settings에 SCRAPFLY_KEY가 정의되지 않았습니다.")
    print("'.env' 파일 또는 'src/core/config.py'를 확인하세요.")
    client = None


def get_reel_video(url: str):
    """
    주어진 Instagram Reels URL로부터 동영상을 다운로드합니다.
    ScrapFly를 사용하여 인스타그램의 차단을 우회합니다.

    Args:
        - url(str): 릴스 URL (릴스 /reel/ 또는 일반 /p/ 모두 가능)

    Returns:
        - video_stream(BytesIO): 릴스 영상 인메모리 바이너리 파일
        - caption_txt(str): 릴스 본문 캡션 문자열
    """
    if not client:
        print("❌ ScrapFly 클라이언트가 초기화되지 않아 작업을 중단합니다.")
        return None, ""

    print(f"ScrapFly로 릴스 처리 시작: {url}")

    try:
        # TODO: reels 및 reel 둘 다 가능하도록 유연한 슬라이싱
        if "/reel/" not in url and "/p/" not in url:
            raise ValueError("유효한 릴스(/reel/) 또는 게시물(/p/) URL이 아닙니다.")

        # /reel/을 /p/로 통일시켜서 shortcode를 쉽게 추출
        processed_url = url.replace("/reel/", "/p/")
        shortcode = processed_url.split("/p/")[1].split("/")[0]


        # GraphQL 요청에 필요한 변수 페이로드
        variables = {
            'shortcode': shortcode,
            'fetch_tagged_user_count': None,
            'hoisted_comment_id': None,
            'hoisted_reply_id': None
        }
        
        # 페이로드를 URL 인코딩 형식으로 변환
        body = f"variables={quote(json.dumps(variables, separators=(',', ':')))}&doc_id={settings.INSTAGRAM_POST_DOC_ID}"

        print(f"[{shortcode}] 1/2 - GraphQL API로 메타데이터 요청 중...")
        
        # ScrapFly API 요청 설정
        result = client.scrape(ScrapeConfig(
            url="https://www.instagram.com/graphql/query",
            method="POST",
            body=body,
            headers={
                "content-type": "application/x-www-form-urlencoded",
                "x-ig-app-id": settings.INSTAGRAM_APP_ID,
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            },
            asp=True,      # 봇 차단 우회 기능 활성화
            country="US",  # 미국 주거용 프록시 사용
            timeout=15.0   # 15초 타임아웃
        ))

        # 결과 파싱
        data = json.loads(result.content)
        
        if "data" not in data or "xdt_shortcode_media" not in data["data"]:
            print("❌ 오류: 릴스 데이터를 찾을 수 없습니다. (GraphQL 응답 오류)")
            print(f"ScrapFly 원본 응답: {result.content}")
            return None, ""
            
        media_data = data["data"]["xdt_shortcode_media"]

        caption_txt = ""
        if media_data.get("edge_media_to_caption", {}).get("edges"):
            caption_txt = media_data["edge_media_to_caption"]["edges"][0]["node"]["text"]
        else:
            print(f"[{shortcode}] (이 릴스에는 본문 텍스트가 없습니다.)")

        if not media_data.get("is_video") or not media_data.get("video_url"):
            print(f"❌ 오류: [{shortcode}] 비디오 URL을 찾을 수 없습니다.")
            return None, caption_txt
        
        video_url = media_data["video_url"]
        print(f"[{shortcode}] 1/2 - 메타데이터 확보 완료.")

        print(f"[{shortcode}] 2/2 - 비디오 다운로드 중...")
        response = requests.get(video_url)
        response.raise_for_status()

        video_stream = BytesIO(response.content)
        print(f"[{shortcode}] ✅ 다운로드 완료 (메모리).")

        return video_stream, caption_txt

    except Exception as e:
        print(f"❌ 예기치 않은 오류가 발생했습니다: {e}")
        return None, ""