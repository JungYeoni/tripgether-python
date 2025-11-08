import os
import tempfile
import requests
from io import BytesIO
import yt_dlp
from dotenv import load_dotenv
from urllib.parse import urlparse, parse_qs


def extract_video_id(url: str):
    parsed = urlparse(url)
    if "shorts" in parsed.path:
        return parsed.path.split("/shorts/")[1].split("?")[0]
    elif "watch" in parsed.path:
        return parse_qs(parsed.query).get("v", [None])[0]
    elif parsed.netloc in ["youtu.be"]:
        return parsed.path.strip("/")
    else:
        raise ValueError("유효한 유튜브 URL이 아닙니다.")


def get_short_video_standalone(url: str, api_key: str):
    print(f"🎬 Youtube 영상 처리 시작: {url}")
    try:
        video_id = extract_video_id(url)
        print(f"[{video_id}] 1/2 - 메타데이터 요청 중...")

        metadata_url = "https://www.googleapis.com/youtube/v3/videos"
        params = {"part": "snippet", "id": video_id, "key": api_key}
        caption_txt = ""

        r = requests.get(metadata_url, params=params, timeout=10)
        r.raise_for_status()
        data = r.json()

        if not data.get("items"):
            print("⚠️ Youtube API에서 비디오 정보를 찾을 수 없습니다.")
        else:
            snippet = data["items"][0]["snippet"]
            title = snippet.get("title", "")
            description = snippet.get("description", "")
            caption_txt = f"{title}\n\n{description}".strip()
            print(f"[{video_id}] 1/2 - 메타데이터 확보 완료.")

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

        with open(temp_path, "rb") as f:
            video_bytes = f.read()

        try:
            os.remove(temp_path)
        except OSError:
            pass

        print(f"[{video_id}] ✅ 다운로드 완료 ({len(video_bytes)} bytes)")
        return BytesIO(video_bytes), caption_txt

    except Exception as e:
        print(f"❌ 예기치 못한 오류 발생: {e}")
        return None, ""


if __name__ == "__main__":
    # ✅ .env 파일에서 API 키 로드
    load_dotenv()
    YOUTUBE_API_KEY = os.getenv("YOUTUBE_API_KEY")

    if not YOUTUBE_API_KEY:
        print("❌ .env 파일에 YOUTUBE_API_KEY가 정의되지 않았습니다.")
        print("예: .env 파일에 다음과 같이 작성해야 합니다.")
        print("YOUTUBE_API_KEY=AIzaSy***************")
        exit()

    # ✅ 테스트할 숏츠 URL
    TEST_URL = "https://www.youtube.com/shorts/KVIplqVteKE"

    # ✅ 실행
    video_stream, caption_txt = get_short_video_standalone(TEST_URL, YOUTUBE_API_KEY)

    print("\n--- 🏁 테스트 종료 ---")
    if video_stream:
        print("--- ✅ 최종 결과: 성공 ---")
        print(f"비디오 스트림 크기: {len(video_stream.getvalue())} bytes")
        print("\n--- 캡션 (제목 + 설명) ---")
        print(caption_txt)
    else:
        print("--- ❌ 최종 결과: 실패 ---")
