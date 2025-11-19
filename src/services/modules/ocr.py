"""src.modules.models.ocr.py
인스타그램 게시물 이미지의 텍스트를 OCR을 통해 추출합니다.
"""
import requests
import json
import logging
from io import BytesIO
from typing import Union
import easyocr
from src.core.config import settings
from src.utils.common import validate_image_stream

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
    """EasyOCR로 이미지에서 텍스트 추출"""
    try:
        easyocr_reader = easyocr.Reader(['ko', 'en'], gpu=False)
    except Exception as e:
        logger.warning(f"EasyOCR 초기화 실패: {e}. OCR 처리를 건너뜁니다.")
        return ""

    if easyocr_reader is None:
        logger.error("EasyOCR 실패: 리더기가 초기화되지 않았습니다.")
        return ""
    
    try:
        image_bytes = image_stream.read()

        result = easyocr_reader.readtext(image_bytes)

        if not result:
            return ""
        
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
def get_post_text(image_stream: Union[BytesIO, bytes]) -> str:
    """
    Upstage OCR 우선 시도, 실패 시 EasyOCR 사용
    
    Args:
        image_stream: 이미지 스트림 (BytesIO 또는 bytes)
    
    Returns:
        str: 추출된 텍스트 (실패 시 빈 문자열)
    """
    # 이미지 스트림 검증 및 변환
    is_valid, validated_stream = validate_image_stream(image_stream)
    if not is_valid or validated_stream is None:
        logger.warning("유효하지 않은 이미지 스트림입니다. OCR을 건너뜁니다.")
        return ""

    try:
        ocr_text = get_post_text_upstage(validated_stream)
        if ocr_text:
            return ocr_text
        else:
            logger.warning("Upstage OCR: 텍스트를 추출하지 못했습니다. EasyOCR로 대체합니다.")
    except Exception as e:
        logger.warning(f"Upstage OCR 실패: {e}. EasyOCR로 대체합니다.")

    try:
        validated_stream.seek(0)  # 안전하게 seek 호출 (이미 BytesIO로 변환됨)
        ocr_text = get_post_text_easyocr(validated_stream)
        return ocr_text
    except Exception as e:
        logger.error(f"EasyOCR 실패: {e}. OCR 처리에 실패했습니다.")
        return ""
    