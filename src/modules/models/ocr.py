"""src.modules.models.ocr.py
인스타그램 게시물 이미지의 텍스트를 OCR을 통해 추출합니다.
"""
import requests
from io import BytesIO
from src.core.config import settings


def get_post_text(image_stream: BytesIO) -> str:
    """
    인스타그램 게시물 이미지의 텍스트를 OCR을 통해 추출합니다.
    
    Args:
        - image_stream(BytesIO): 이미지 인메모리 바이너리 파일
    
    Returns:
        - full_text(str): 이미지의 텍스트 추출물
    """
    url = "https://api.upstage.ai/v1/document-digitization"
    headers = {
        "Authorization": f"Bearer {settings.UPSTAGE_API_KEY}"
    }
    
    files = {
        "document": ("instagram.jpg", image_stream, "image/jpeg")
    }
    data = {"model": "ocr"}
    
    response = requests.post(url, headers=headers, files=files, data=data)
    print("ocr 처리 완료")
    print(response.json()['text'])

    return(response.json()['text'])
 