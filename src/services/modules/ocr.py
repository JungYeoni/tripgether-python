"""src.modules.models.ocr.py
인스타그램 게시물 이미지의 텍스트를 OCR을 통해 추출합니다.
"""
import requests
import json
import logging
from io import BytesIO
import easyocr
from src.core.config import settings

logger = logging.getLogger(__name__)

# =============================================
# OCR 처리 함수
# =============================================
def get_post_text_upstage(image_stream: BytesIO) -> str:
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


def get_post_text_easyocr(image_stream: BytesIO) -> str:
    """
    EasyOCR을 통해 인스타그램 게시물 이미지(프레임)에서 텍스트를 추출합니다.
    
    Args:
        - image_stream(BytesIO): 이미지 인메모리 바이너리 파일 (PNG 포맷)
    
    Returns:
        - full_text(str): 이미지의 텍스트 추출물, 두 방법 모두 실패 시 빈 문자열 ""을 반환합니다. 
    """
    easyocr_reader=  easyocr.Reader(['ko', 'en'], gpu=False) # NOTE: GPU 사용 안 함. (CPU)

    if easyocr_reader is None:
        logger.error("EasyOCR 실패: 리더기가 초기화되지 않았습니다.")
        return ""
    
    try:
        image_bytes = image_stream.read()

        # EasyOCR로 텍스트 인식 실행
        result = easyocr_reader.readtext(image_bytes)

        if not result:
            return "" # 텍스트를 찾지 못한 경우
        
        # 결과에서 텍스트 부분만 추출하여 하나의 문자열로 생성 
        # result = [([x, y], '텍스트', '신뢰도'), ... ]
        text_list = [text for (bbox, text, prob) in result]
        full_text = " ".join(text_list)

        logger.info("OCR 1 프레임 처리 완료 (EasyOCR)")
        return full_text

    except Exception as e:
        logger.exception("EasyOCR 처리 중 오류 발생")
        return "" 
    

# =============================================
# 메인 OCR 함수
# =============================================
def get_post_text(image_stream: BytesIO) -> str:
    """
    인스타그램 게시물 이미지(프레임)에서 텍스트를 추출합니다.
    Upstage OCR API를 우선 시도하고, 실패 시 EasyOCR로 대체합니다.
    
    Args:
        - image_stream(BytesIO): 이미지 인메모리 바이너리 파일 (PNG 포맷)
    """
    # 1) Upstage OCR API 시도
    try:
        ocr_text = get_post_text_upstage(image_stream)
        if ocr_text:
            return ocr_text
        else:
            logger.warning("Upstage OCR: 텍스트를 추출하지 못했습니다. EasyOCR로 대체합니다.")
    except Exception as e:
        logger.warning(f"Upstage OCR 실패: {e}. EasyOCR로 대체합니다.")

    # 2) EasyOCR 대체 시도
    try:
        # 스트림 포인터 리셋
        image_stream.seek(0)
        ocr_text = get_post_text_easyocr(image_stream)
        return ocr_text
    except Exception as e:
        logger.error(f"EasyOCR 실패: {e}. OCR 처리에 실패했습니다.")
        return ""
    