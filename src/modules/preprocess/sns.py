"""src.modules.preprocess.sns.py
- 인스타그램 릴스 게시물을 다운로드 합니다.
    (ScrapFly API 사용 버전)
- 유튜브 숏츠를 다운로드 합니다.
    (Google API 및 yt-dlp 사용 버전)
"""
import os
import json
import requests
import tempfile
import subprocess
from io import BytesIO
from pathlib import Path
from urllib.parse import urlparse, parse_qs, quote
import yt_dlp
from yt_dlp import YoutubeDL
from scrapfly import ScrapflyClient, ScrapeConfig
from src.core.config import settings
import logging

logger = logging.getLogger(__name__)


# =============================================
# Scrapfly 클라이언트 초기화
# =============================================
def scrapfly_client_init():
    """
    ScrapFly 클라이언트를 초기화합니다.
    """
    try:
        client = ScrapflyClient(key=settings.SCRAPFLY_KEY, max_concurrency=5)
        return client
    
    except AttributeError:
        print("❌ 오류: settings에 SCRAPFLY_KEY가 정의되지 않았습니다.")
        print("'.env' 파일 또는 'src/core/config.py'를 확인하세요.")
        client = None


# =============================================
# URL 파싱
# =============================================
def extract_youtube_id(url: str):
    """
    유튜브 URL로부터 video_id를 추출합니다.
    /shorts/, /watch?v=, youtu.be 세 가지 패턴을 모두 지원합니다.
    """
    parsed = urlparse(url)

    # /shorts/ 패턴
    if "shorts" in parsed.path:
        return parsed.path.split("/shorts/")[1].split("?")[0]
    # /watch/ 패턴
    elif "watch" in parsed.path:
        return parse_qs(parsed.query).get("v", [None])[0]
    elif parsed.netloc in ["youtu.be"]:
        return parsed.path.strip("/")
    else:
        raise ValueError("유효한 유튜브 URL이 아닙니다. (/shorts/, /watch/ 형식을 지원합니다)")

def extract_instagram_id(url: str):
    """
    인스타그램 URL로부터 shortcode(ID)를 추출합니다.
    /reel/, /reels/, /p/ 세 가지 패턴을 모두 지원합니다.
    """
    parsed = urlparse(url)
    
    # /reel/ 패턴
    if "/reel/" in parsed.path:
        return parsed.path.split("/reel/")[1].split("/")[0].split("?")[0]
    # /reels/ 패턴
    elif "/reels/" in parsed.path:
        return parsed.path.split("/reels/")[1].split("/")[0].split("?")[0]
    # /p/ 패턴 (게시물/캐러셀)
    elif "/p/" in parsed.path:
        return parsed.path.split("/p/")[1].split("/")[0].split("?")[0]
    else:
        raise ValueError("유효한 인스타그램 URL이 아닙니다. (/reel/, /reels/, /p/ 형식을 지원합니다)")


# =============================================
# SNS 컨텐츠 다운로드
# =============================================
def get_instagram_content(url: str):
    """
    주어진 Instagram Reels URL로부터 동영상을 다운로드합니다.
    ScrapFly를 사용하여 인스타그램의 차단을 우회합니다.

    Args:
        - url(str): 릴스 URL (릴스 /reel/ 또는 일반 /p/ 모두 가능)

    Returns:
        - video_stream(BytesIO): 릴스 영상 인메모리 바이너리 파일
        - caption_txt(str): 릴스 본문 캡션 문자열
    """
    client = scrapfly_client_init()

    if not client:
        print("❌ ScrapFly 클라이언트가 초기화되지 않아 작업을 중단합니다.")
        return None, ""

    print(f"ScrapFly로 릴스 처리 시작: {url}")

    try:
        shortcode = extract_instagram_id(url)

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
    
##이미지 전용 다운로드 함수 추가

def get_instagram_image_content(url: str):
    """
    Instagram 이미지(/p/) 게시물에서 '단일' 이미지를 BytesIO로 반환.
    - 캐러셀은 ?img_index=K(1-based) 지원, 없으면 첫 장(1)
    - ScrapFly GraphQL로 display_url/sidecar를 추출
    Returns: (image_stream: BytesIO | None, caption_txt: str)
    """
    from urllib.parse import urlparse, parse_qs
    client = scrapfly_client_init()
    if not client:
        print("❌ ScrapFly 클라이언트 초기화 실패")
        return None, ""

    def _get_img_index(u: str) -> int:
        q = parse_qs(urlparse(u).query)
        if "img_index" in q and q["img_index"]:
            try:
                return max(1, int(q["img_index"][0]))  # 1-based
            except ValueError:
                return 1
        return 1

    print(f"📷 ScrapFly로 이미지 처리 시작: {url}")
    try:
        shortcode = extract_instagram_id(url)
        variables = {
            "shortcode": shortcode,
            "fetch_tagged_user_count": None,
            "hoisted_comment_id": None,
            "hoisted_reply_id": None,
        }
        body = f"variables={quote(json.dumps(variables, separators=(',', ':')))}&doc_id={settings.INSTAGRAM_POST_DOC_ID}"

        result = client.scrape(ScrapeConfig(
            url="https://www.instagram.com/graphql/query",
            method="POST",
            body=body,
            headers={
                "content-type": "application/x-www-form-urlencoded",
                "x-ig-app-id": settings.INSTAGRAM_APP_ID,
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            },
            asp=True,
            country="US"
        ))

        data = json.loads(result.content)
        media = data.get("data", {}).get("xdt_shortcode_media")
        if not media:
            print("❌ 오류: GraphQL 응답에 media 없음")
            return None, ""

        # 캡션
        caption = ""
        edges = media.get("edge_media_to_caption", {}).get("edges") or []
        if edges:
            caption = edges[0]["node"].get("text", "")

        # 비디오는 제외
        if media.get("is_video"):
            print(f"⚠️ [{shortcode}] 비디오 포스트입니다. 영상 처리 루트를 사용하세요.")
            return None, caption

        # 이미지 URL 수집
        image_urls = []
        sidecar = media.get("edge_sidecar_to_children", {})
        if sidecar and sidecar.get("edges"):
            for e in sidecar["edges"]:
                node = e.get("node", {})
                u = node.get("display_url") or node.get("thumbnail_src")
                if u: image_urls.append(u)
        else:
            u = media.get("display_url") or media.get("thumbnail_src")
            if u: image_urls.append(u)

        if not image_urls:
            print(f"❌ [{shortcode}] 이미지 URL을 찾지 못했습니다.")
            return None, caption

        # 캐러셀 인덱스 선택 (1-based → 0-based)
        idx1 = _get_img_index(url)
        i = max(0, min(len(image_urls) - 1, idx1 - 1))
        pick = image_urls[i]

        # 반드시 UA를 포함해서 요청
        r = requests.get(pick, timeout=15, headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Referer": "https://www.instagram.com/",
        })
        r.raise_for_status()
        stream = BytesIO(r.content)
        stream.seek(0)

        print(f"[{shortcode}] ✅ 이미지 다운로드 성공 (idx={i+1}/{len(image_urls)})")
        return stream, caption

    except Exception as e:
        print(f"❌ 예기치 않은 오류: {e}")
        return None, ""


# def get_instagram_image_content(url: str):
#     """
#     Instagram 이미지(/p/) 게시물에서 원본 이미지를 다운로드합니다.
#     ScrapFly를 사용하여 GraphQL 응답으로부터 이미지 URL을 추출합니다.

#     Args:
#         - url(str): 이미지 게시물 URL (/p/)

#     Returns:
#         - image_stream (BytesIO or list[BytesIO]): 이미지 파일(들)
#         - caption_txt (str): 게시물 본문 텍스트
#     """
#     client = scrapfly_client_init()
#     if not client:
#         print("❌ ScrapFly 클라이언트 초기화 실패")
#         return None, ""

#     print(f"📷 ScrapFly로 이미지 처리 시작: {url}")

#     try:
#         shortcode = extract_instagram_id(url)

#         variables = {
#             'shortcode': shortcode,
#             'fetch_tagged_user_count': None,
#             'hoisted_comment_id': None,
#             'hoisted_reply_id': None
#         }

#         body = f"variables={quote(json.dumps(variables, separators=(',', ':')))}&doc_id={settings.INSTAGRAM_POST_DOC_ID}"

#         result = client.scrape(ScrapeConfig(
#             url="https://www.instagram.com/graphql/query",
#             method="POST",
#             body=body,
#             headers={
#                 "content-type": "application/x-www-form-urlencoded",
#                 "x-ig-app-id": settings.INSTAGRAM_APP_ID,
#                 "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
#             },
#             asp=True,
#             country="US",
#             timeout=15.0
#         ))

#         data = json.loads(result.content)
#         if "data" not in data or "xdt_shortcode_media" not in data["data"]:
#             print("❌ 오류: GraphQL 응답에 이미지 데이터가 없습니다.")
#             return None, ""

#         media_data = data["data"]["xdt_shortcode_media"]

#         # 본문 캡션
#         caption_txt = ""
#         edges = media_data.get("edge_media_to_caption", {}).get("edges", [])
#         if edges:
#             caption_txt = edges[0]["node"].get("text", "")

#         # 비디오면 제외
#         if media_data.get("is_video"):
#             print(f"⚠️ [{shortcode}] 이 게시물은 비디오입니다. 영상 처리 함수로 보내야 합니다.")
#             return None, caption_txt

#         # 단일 이미지 또는 캐러셀 처리
#         image_urls = []
#         sidecar = media_data.get("edge_sidecar_to_children", {})
#         if sidecar and sidecar.get("edges"):
#             for edge in sidecar["edges"]:
#                 node = edge.get("node", {})
#                 url_candidate = node.get("display_url") or node.get("thumbnail_src")
#                 if url_candidate:
#                     image_urls.append(url_candidate)
#         else:
#             # 단일 이미지
#             url_candidate = media_data.get("display_url") or media_data.get("thumbnail_src")
#             if url_candidate:
#                 image_urls.append(url_candidate)

#         if not image_urls:
#             print(f"❌ [{shortcode}] 이미지 URL을 찾지 못했습니다.")
#             return None, caption_txt

#         print(f"[{shortcode}] {len(image_urls)}개의 이미지 URL 확보 완료.")

#         # 이미지 다운로드
#         streams = []
#         for i, img_url in enumerate(image_urls, start=1):
#             r = requests.get(img_url, timeout=15)
#             r.raise_for_status()
#             streams.append(BytesIO(r.content))
#             print(f"[{shortcode}] ✅ {i}/{len(image_urls)} 이미지 다운로드 완료")

#         # 단일 이미지면 BytesIO 하나만 반환
#         return (streams[0] if len(streams) == 1 else streams), caption_txt

#     except Exception as e:
#         print(f"❌ 예기치 않은 오류: {e}")
#         return None, ""



# def get_instagram_content_alt(url: str):
#     """
#     gallery-dl을 사용하여 Instagram Reels를 BytesIO로 다운로드
    
#     Args:
#         url: 릴스 URL (/reel/ 또는 /p/ 형식)
    
#     Returns:
#         (video_stream: BytesIO, caption_txt: str)
#     """
#     shortcode = extract_instagram_id(url)
    
#     # 임시 디렉토리에서 다운로드
#     with tempfile.TemporaryDirectory() as tmpdir:
#         try:
#             logger.info(f"[{shortcode}] 1/2 - gallery-dl 다운로드 시작...")
            
#             # gallery-dl 실행
#             subprocess.run(
#                 [
#                     "gallery-dl",
#                     "--destination", tmpdir,
#                     "--write-info-json",  # 메타데이터 저장
#                     url
#                 ],
#                 capture_output=True,
#                 text=True,
#                 check=True,
#                 timeout=30
#             )
            
#             logger.info(f"[{shortcode}] 1/2 - 메타데이터 확보 완료.")
            
#             # 다운로드된 영상 파일 찾기
#             logger.info(f"[{shortcode}] 2/2 - 비디오 메모리 로드 중...")
            
#             video_files = list(Path(tmpdir).rglob("*.mp4"))
#             if not video_files:
#                 logger.error(f"[{shortcode}] 비디오 파일을 찾을 수 없습니다.")
#                 return None, ""
            
#             # 첫 번째 비디오를 BytesIO로 읽기
#             video_path = video_files[0]
#             with open(video_path, "rb") as f:
#                 video_stream = BytesIO(f.read())
            
#             logger.info(f"[{shortcode}] 2/2 - 다운로드 완료 (메모리).")
            
#             # 캡션 추출
#             caption_txt = ""
#             json_files = list(Path(tmpdir).rglob("*.info.json"))
#             if json_files:
#                 try:
#                     with open(json_files[0]) as f:
#                         metadata = json.load(f)
#                         caption_txt = metadata.get("caption", "")
#                         if not caption_txt and "description" in metadata:
#                             caption_txt = metadata["description"]
#                 except Exception as e:
#                     logger.warning(f"메타데이터 읽기 실패: {e}")
            
#             return video_stream, caption_txt
            
#         except subprocess.CalledProcessError as e:
#             logger.error(f"❌ gallery-dl 오류: {e.stderr}")
#             return None, ""
#         except FileNotFoundError:
#             logger.error("❌ gallery-dl이 설치되지 않았습니다. 'pip install gallery-dl' 실행")
#             return None, ""
#         except Exception as e:
#             logger.error(f"❌ 예기치 않은 오류: {e}")
#             return None, ""

def get_instagram_content_alt(url: str):
    """
    gallery-dl을 사용하여 Instagram 컨텐츠를 BytesIO로 다운로드
    - 릴스(/reel, /reels) 및 IGTV(/tv): mp4 비디오 반환
    - 이미지(/p): 단일 이미지 또는 캐러셀의 특정 이미지를 BytesIO로 반환
      (여러 장인 경우 ?img_index=K 쿼리를 존중; 없으면 첫 장)

    Args:
        url: 인스타그램 URL (/reel|/reels|/tv|/p)

    Returns:
        (stream: BytesIO, caption_txt: str)
    """
    from urllib.parse import urlparse, parse_qs

    def _get_img_index(u: str) -> int | None:
        q = parse_qs(urlparse(u).query)
        if "img_index" in q and q["img_index"]:
            try:
                # 인스타 UI는 보통 1-based로 보이므로 최소 1로 보정
                return max(1, int(q["img_index"][0]))
            except ValueError:
                return None
        return None

    shortcode = extract_instagram_id(url)

    with tempfile.TemporaryDirectory() as tmpdir:
        try:
            logger.info(f"[{shortcode}] 1/2 - gallery-dl 다운로드 시작...")

            proc = subprocess.run(
                [
                    "gallery-dl",
                    "--destination", tmpdir,
                    "--write-info-json",  # 메타데이터 저장
                    url
                ],
                capture_output=True,
                text=True,
                check=True,
                timeout=60  # 네트워크 상황 대비 약간 여유
            )

            logger.info(f"[{shortcode}] 1/2 - 메타데이터/파일 확보 완료.")
            logger.info(f"[{shortcode}] 2/2 - 비디오/이미지 메모리 로드 중...")

            caption_txt = ""
            json_files = sorted(Path(tmpdir).rglob("*.info.json"))
            if json_files:
                try:
                    with open(json_files[0], "r", encoding="utf-8") as f:
                        metadata = json.load(f)
                        caption_txt = metadata.get("caption") or metadata.get("description") or ""
                except Exception as e:
                    logger.warning(f"[{shortcode}] 메타데이터 읽기 실패: {e}")

            # 1) 비디오 우선 탐색 (릴스/IGTV)
            video_files = sorted(Path(tmpdir).rglob("*.mp4"))
            if video_files:
                video_path = video_files[0]
                with open(video_path, "rb") as f:
                    stream = BytesIO(f.read())
                logger.info(f"[{shortcode}] ✅ 비디오 다운로드 완료 (메모리).")
                return stream, caption_txt

            # 2) 비디오가 없다면 이미지 탐색 (/p/)
            image_files = []
            for pattern in ("*.jpg", "*.jpeg", "*.png", "*.webp"):
                image_files.extend(Path(tmpdir).rglob(pattern))
            image_files = sorted(image_files)

            if not image_files:
                logger.error(f"[{shortcode}] 비디오/이미지 파일을 찾을 수 없습니다.")
                if proc.stderr:
                    logger.error(f"[gallery-dl stderr]\n{proc.stderr}")
                return None, caption_txt

            # 캐러셀 index 처리 (URL의 img_index는 1-based 가정)
            idx_1_based = _get_img_index(url)
            if idx_1_based is not None:
                i = idx_1_based - 1
                if i < 0 or i >= len(image_files):
                    logger.warning(f"[{shortcode}] img_index={idx_1_based} 범위 초과 → 첫 장으로 대체")
                    i = 0
            else:
                i = 0

            with open(image_files[i], "rb") as f:
                stream = BytesIO(f.read())

            logger.info(f"[{shortcode}] ✅ 이미지 다운로드 완료 (메모리).")
            return stream, caption_txt

        except subprocess.CalledProcessError as e:
            logger.error(f"❌ gallery-dl 오류: {e.stderr}")
            return None, ""
        except FileNotFoundError:
            logger.error("❌ gallery-dl이 설치되지 않았습니다. 'pip install gallery-dl' 실행")
            return None, ""
        except Exception as e:
            logger.error(f"❌ 예기치 않은 오류: {e}")
            return None, ""

        

# def get_instagram_content_ytdlp(url: str) -> tuple[BytesIO | None, str]:
#     """
#     yt-dlp를 사용하여 Instagram Reels를 BytesIO로 다운로드
    
#     Args:
#         url: 릴스 URL (/reel/ 또는 /p/ 형식)
    
#     Returns:
#         (video_stream: BytesIO, caption_txt: str)
#     """
#     shortcode = extract_instagram_id(url)
    
#     caption_txt = ""
    
#     try:
#         logger.info(f"[{shortcode}] 1/2 - yt-dlp 메타데이터 요청 중...")
        
#         # 임시 저장을 위한 메모리 버퍼
#         video_buffer = BytesIO()
        
#         ydl_opts = {
#             'format': 'best[ext=mp4]',  # 최고 품질 mp4
#             'quiet': False,
#             'no_warnings': False,
#             'socket_timeout': 30,
#         }
        
#         with YoutubeDL(ydl_opts) as ydl:
#             logger.info(f"[{shortcode}] 1/2 - 메타데이터 확보 중...")
            
#             # 정보만 먼저 추출
#             info = ydl.extract_info(url, download=False)
            
#             caption_txt = info.get('description', '')
#             logger.info(f"[{shortcode}] 1/2 - 메타데이터 확보 완료.")
            
#             logger.info(f"[{shortcode}] 2/2 - 비디오 다운로드 중...")
            
#             # 실제 다운로드 (메모리 버퍼에)
#             # yt-dlp는 직접 메모리에 다운로드하지 않으므로 requests 사용
#             import requests
            
#             # 비디오 URL 추출
#             video_url = None
#             if 'url' in info:
#                 video_url = info['url']
#             elif 'formats' in info and len(info['formats']) > 0:
#                 video_url = info['formats'][-1]['url']
            
#             if not video_url:
#                 logger.error(f"[{shortcode}] 비디오 URL을 찾을 수 없습니다.")
#                 return None, caption_txt
            
#             # 비디오 다운로드
#             response = requests.get(video_url, timeout=30)
#             response.raise_for_status()
            
#             video_buffer.write(response.content)
#             video_buffer.seek(0)
            
#             logger.info(f"[{shortcode}] 2/2 - 다운로드 완료 (메모리).")
            
#             return video_buffer, caption_txt
        
#     except Exception as e:
#         logger.error(f"❌ yt-dlp 오류: {e}")
#         return None, ""

def get_instagram_content_ytdlp(url: str) -> tuple[BytesIO | None, str]:
    """
    yt-dlp를 사용하여 Instagram 컨텐츠를 BytesIO로 다운로드
    - 릴스(/reel, /reels), IGTV(/tv): mp4 비디오 반환
    - 포스트(/p): 단일 이미지 또는 캐러셀의 특정 이미지를 BytesIO로 반환
      (여러 장이면 ?img_index=K를 존중; 없으면 첫 장)
    Returns: (stream: BytesIO | None, caption_txt: str)
    """
    from urllib.parse import urlparse, parse_qs

    def _media_type(u: str) -> str:
        path = urlparse(u).path.lower()
        if "/reel/" in path or "/reels/" in path:
            return "reel"
        if "/tv/" in path:
            return "tv"
        if "/p/" in path:
            return "post"
        return "other"

    def _get_img_index(u: str) -> int | None:
        q = parse_qs(urlparse(u).query)
        if "img_index" in q and q["img_index"]:
            try:
                return max(1, int(q["img_index"][0]))  # 1-based 가정
            except ValueError:
                return None
        return None

    def _bytes_from_url(u: str, timeout: int = 30) -> BytesIO | None:
        try:
            import requests
            r = requests.get(u, timeout=timeout)
            r.raise_for_status()
            b = BytesIO(r.content)
            b.seek(0)
            return b
        except Exception as e:
            logger.error(f"이미지/비디오 다운로드 실패: {e}")
            return None

    def _pick_image_from_info(info: dict, idx1: int | None) -> str | None:
        """
        info 또는 playlist entries에서 이미지 URL 선택
        - 캐러셀: entries[idx1-1] 우선
        - 단일: thumbnails 중 가장 큰 것 선택 (url 또는 'url' 필드)
        """
        # 캐러셀(playlist 형태)
        if info.get("_type") == "playlist" and "entries" in info and info["entries"]:
            entries = info["entries"]
            i = 0
            if idx1 is not None:
                i = max(0, min(len(entries) - 1, idx1 - 1))
            entry = entries[i] or {}
            # 1) entry에 직접 고화질 이미지 URL이 있으면
            if "url" in entry and entry.get("ext") in {"jpg", "jpeg", "png", "webp"}:
                return entry["url"]
            # 2) thumbnails 중 가장 큰 것
            thumbs = entry.get("thumbnails") or []
            if thumbs:
                # yt-dlp는 'width'/'height'가 큰 썸네일이 보통 원본에 가까움
                thumbs_sorted = sorted(
                    thumbs,
                    key=lambda t: (t.get("width", 0), t.get("height", 0), t.get("preference", 0)),
                    reverse=True,
                )
                if thumbs_sorted and "url" in thumbs_sorted[0]:
                    return thumbs_sorted[0]["url"]
            # 3) fallback: entry의 webpage_url (마지막 수단, 보통 불가)
            return None

        # 단일 포스트
        # 1) info.url이 이미지면 바로
        if "url" in info and info.get("ext") in {"jpg", "jpeg", "png", "webp"}:
            return info["url"]
        # 2) thumbnails 중 가장 큰 것
        thumbs = info.get("thumbnails") or []
        if thumbs:
            thumbs_sorted = sorted(
                thumbs,
                key=lambda t: (t.get("width", 0), t.get("height", 0), t.get("preference", 0)),
                reverse=True,
            )
            if thumbs_sorted and "url" in thumbs_sorted[0]:
                return thumbs_sorted[0]["url"]
        return None

    shortcode = extract_instagram_id(url)
    caption_txt = ""

    try:
        mt = _media_type(url)
        logger.info(f"[{shortcode}] 1/2 - yt-dlp 메타데이터 요청 중... (type={mt})")

        ydl_opts = {
            # 비디오는 mp4, 이미지는 info만 추출한 뒤 직접 다운로드
            "format": "best[ext=mp4]/best",
            "quiet": False,
            "no_warnings": False,
            "socket_timeout": 30,
        }

        with YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
            caption_txt = info.get("description", "") or info.get("title", "") or ""

            # ===== 1) 릴스/IGTV: 비디오 처리 =====
            if mt in {"reel", "tv"}:
                logger.info(f"[{shortcode}] 2/2 - 비디오 URL 선택 중...")
                video_url = None
                # 직접 url (best) 우선
                if "url" in info and info.get("ext") == "mp4":
                    video_url = info["url"]
                # formats 중 마지막(대개 최고 품질) 사용
                if not video_url and "formats" in info and info["formats"]:
                    # mp4 선호
                    mp4s = [f for f in info["formats"] if f.get("ext") == "mp4" and f.get("url")]
                    if mp4s:
                        video_url = mp4s[-1]["url"]
                    else:
                        video_url = info["formats"][-1].get("url")

                if not video_url:
                    logger.error(f"[{shortcode}] 비디오 URL을 찾을 수 없습니다.")
                    return None, caption_txt

                stream = _bytes_from_url(video_url)
                if not stream:
                    return None, caption_txt

                logger.info(f"[{shortcode}] ✅ 비디오 다운로드 완료 (메모리).")
                return stream, caption_txt

            # ===== 2) 포스트(/p): 이미지 처리 =====
            if mt == "post":
                idx1 = _get_img_index(url)  # 1-based
                logger.info(f"[{shortcode}] 2/2 - 이미지 URL 선택 중... (img_index={idx1})")

                img_url = _pick_image_from_info(info, idx1)
                if not img_url:
                    logger.error(f"[{shortcode}] 이미지 URL을 찾을 수 없습니다.")
                    return None, caption_txt

                stream = _bytes_from_url(img_url)
                if not stream:
                    return None, caption_txt

                logger.info(f"[{shortcode}] ✅ 이미지 다운로드 완료 (메모리).")
                return stream, caption_txt

            # ===== 3) 그 외: 미지원 =====
            logger.error(f"[{shortcode}] 미지원 Instagram URL 형식입니다.")
            return None, caption_txt

    except Exception as e:
        logger.error(f"❌ yt-dlp 오류: {e}")
        return None, ""



def get_youtube_content(url: str):
    """
    주어진 Youtube Shorts URL로부터 동영상을 다운로드합니다.
    1. YouTube Data API v3를 사용하여 메타데이터(snippet) 가져오기
    2. yt-dlp로 비디오를 임시 파일에 다운로드 후 BytesIO로 로드

    url 예시
    https://youtube.com/shorts/KVIplqVteKE?si=Ld1KTdciGQSZeQJ0

    Args:
        url (str): 유튜브 URL (shorts / watch / youtu.be 형태)

    Returns:
        video_stream (BytesIO): 숏츠 영상 (메모리 내 mp4)
        caption_txt (str): 제목 + 설명 텍스트
    """
    print(f"🎬 Youtube 숏츠 처리 시작: {url}")

    try:
        # 1️⃣ video_id 추출
        video_id = extract_youtube_id(url)
        print(f"[{video_id}] 1/2 - Youtube API 메타데이터 요청 중...")

        metadata_url = "https://www.googleapis.com/youtube/v3/videos"
        params = {
            "part": "snippet",
            "id": video_id,
            "key": settings.YOUTUBE_API_KEY
        }
        caption_txt = ""

        # 2️⃣ Google API 요청
        r = requests.get(metadata_url, params=params, timeout=10)
        r.raise_for_status()
        data = r.json()

        if not data.get("items"):
            print(f"⚠️ 경고: [{video_id}] Youtube API에서 비디오 정보를 찾을 수 없습니다.")
        else:
            snippet = data["items"][0]["snippet"]
            title = snippet.get("title", "")
            description = snippet.get("description", "")
            caption_txt = f"{title}\n\n{description}".strip()
            print(f"[{video_id}] 1/2 - 메타데이터 확보 완료.")

        # 3️⃣ yt-dlp 다운로드 (임시파일 사용)
        print(f"[{video_id}] 2/2 - yt-dlp 다운로드 중...")

        temp_path = tempfile.mktemp(suffix=".mp4")

        ydl_opts = {
            "format": "best[ext=mp4]/best",
            "outtmpl": temp_path,
            "quiet": True,
            "noprogress": True,
            "no_warnings": True,
            "postprocessor_args": ["-loglevel", "panic"],
        }

        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([url])

        # 4️⃣ 파일 읽기 → 메모리 로드
        with open(temp_path, "rb") as f:
            video_bytes = f.read()

        try:
            os.remove(temp_path)
        except OSError:
            pass

        if not video_bytes:
            print(f"❌ 오류: yt-dlp가 [{video_id}] 영상을 다운로드하지 못했습니다. (0 bytes)")
            return None, caption_txt

        video_stream = BytesIO(video_bytes)
        print(f"[{video_id}] ✅ 다운로드 완료 ({len(video_bytes)} bytes)")

        return video_stream, caption_txt

    except yt_dlp.utils.DownloadError as e:
        print(f"❌ yt-dlp 다운로드 오류: {e}")
        return None, ""
    except requests.exceptions.RequestException as e:
        print(f"❌ Youtube API 요청 오류: {e}")
        return None, ""
    except Exception as e:
        print(f"❌ 예기치 못한 오류: {e}")
        return None, ""
