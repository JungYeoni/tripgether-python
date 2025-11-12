"""src.modules.models.llm.py
인스타그램 게시물 캡션과 STT 변환된 스크립트를 기반으로 LLM을 이용해 내용을 정리합니다.
[수정] 비디오 OCR 텍스트도 입력으로 받습니다. 
"""
from google import genai
from src.core.config import settings


def get_response(
        caption: str, 
        transcription: str,
        video_transcription: str):
    """
    인스타그램 본문과 음성, 비디오 자막을 토대로 장소 정보를 LLM을 이용해 정리합니다.
    
    Args:
        - caption(str): 인스타그램 본문 문자열
        - transcription(str): 릴스 음성 데이터 문자열
        - video_transcription(str): 릴스 영상 자막 문자열
    
    Returns:
        - response(str): 장소 정보 정리본 문자열
    """
    client = genai.Client(api_key=settings.GOOGLE_API_KEY)

    prompt = f"""<Context>에 주어진 여행지 정보에서 위치(주소)를 추출하라.
    
    # Context
    설명: {caption}
    발표자의 말: {transcription}
    """

    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=prompt,
    )

    return(response.text)
