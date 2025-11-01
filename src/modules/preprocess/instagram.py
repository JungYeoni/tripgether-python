"""src.modules.instagram.py
인스타그램 릴스 게시물을 다운로드 합니다.
"""
import instaloader
import os
from io import BytesIO
import requests

def get_reel_video(url: str):
    """
    주어진 Instagram Reels URL로부터 동영상을 다운로드합니다.

    Args:
        - url(str): 릴스 URL

    Returns:
        - video_stream(BytesIO): 릴스 영상 인메모리 바이너리 파일
        - caption_txt(str): 릴스 본문 캡션 문자열
    """

    L = instaloader.Instaloader()

    try:
        if "/reel/" not in url:
            raise ValueError("유효한 Instagram Reel URL이 아닙니다. URL은 '/reel/'을 포함해야 합니다.")
        
        shortcode = url.split("/reel/")[1].split("/")[0]
        post = instaloader.Post.from_shortcode(L.context, shortcode)

        if post.caption:
            caption_txt = post.caption
        else:
            caption_txt = ""
            print("(이 릴스에는 본문 텍스트가 없습니다.)")

        # if not post.video_url:
        #     print("❌ 오류: 비디오 URL을 찾을 수 없습니다.")
        #     return None, caption_txt
        
        # TODO: 비디오 검증 고도화
        if post.is_video():
            print("This post is video")
            print(post.video_url)
            response = requests.get(post.video_url)

        # response = requests.get(post.video_url)
        response.raise_for_status()

        video_stream = BytesIO(response.content)
        print("✅ 다운로드 완료 (메모리).")

        return(video_stream, caption_txt)

    except instaloader.exceptions.InstaloaderException as e:
        print(f"❌ 오류가 발생했습니다: {e}")
        print("비공개 계정이거나 삭제된 릴스일 수 있습니다. 로그인이 필요할 수 있습니다.")
    except Exception as e:
        print(f"❌ 예기치 않은 오류가 발생했습니다: {e}")