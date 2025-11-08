"""
src.modules.preprocess.youtube.py
유튜브 숏츠를 다운로드 합니다.
(Google API 및 yt-dlp 사용 버전)

유튜브 숏츠 내에서도 정보 유무 따져봐야 함.
"""

import os
import tempfile
import requests
from io import BytesIO
import yt_dlp
from src.core.config import settings
from urllib.parse import urlparse, parse_qs


"""
url 예시
https://youtube.com/shorts/KVIplqVteKE?si=Ld1KTdciGQSZeQJ0
"""

def extract_video_id(url: str):
    """
    유튜브 URL로부터 video_id를 추출합니다.
    /shorts/, /watch?v=, youtu.be 세 가지 패턴을 모두 지원합니다.
    """
    parsed = urlparse(url)
    if "shorts" in parsed.path:
        return parsed.path.split("/shorts/")[1].split("?")[0]
    elif "watch" in parsed.path:
        return parse_qs(parsed.query).get("v", [None])[0]
    elif parsed.netloc in ["youtu.be"]:
        return parsed.path.strip("/")
    else:
        raise ValueError("유효한 유튜브 URL이 아닙니다.")


def get_shorts_video(url: str):
    """
    주어진 Youtube Shorts URL로부터 동영상을 다운로드합니다.
    1. YouTube Data API v3를 사용하여 메타데이터(snippet) 가져오기
    2. yt-dlp로 비디오를 임시 파일에 다운로드 후 BytesIO로 로드

    Args:
        url (str): 유튜브 URL (shorts / watch / youtu.be 형태)

    Returns:
        video_stream (BytesIO): 숏츠 영상 (메모리 내 mp4)
        caption_txt (str): 제목 + 설명 텍스트
    """
    print(f"🎬 Youtube 숏츠 처리 시작: {url}")

    try:
        # 1️⃣ video_id 추출
        video_id = extract_video_id(url)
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
