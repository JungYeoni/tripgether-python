"""src.modules.models.ocr.py
인스타그램 게시물 이미지의 텍스트를 OCR을 통해 추출합니다.
"""
import requests
import json
import logging
from io import BytesIO
from typing import Union, Optional
import easyocr
from src.core.config import settings
from src.utils.common import validate_image_stream

logger = logging.getLogger(__name__)

# =============================================
# EasyOCR Reader 싱글톤 (모듈 레벨 캐싱)
# =============================================
_easyocr_reader: Optional[easyocr.Reader] = None
_easyocr_init_attempted = False  # 초기화 실패 시 재시도 방지


def get_easyocr_reader() -> Optional[easyocr.Reader]:
    """
    EasyOCR Reader를 싱글톤으로 반환 (Lazy Initialization)

    Returns:
        Optional[easyocr.Reader]: 초기화된 Reader 인스턴스 또는 None
    """
    global _easyocr_reader, _easyocr_init_attempted

    # 이미 초기화된 경우 재사용
    if _easyocr_reader is not None:
        return _easyocr_reader

    # 이전에 초기화 실패한 경우 재시도 안 함
    if _easyocr_init_attempted:
        logger.warning("EasyOCR Reader 초기화를 이전에 실패했습니다. 재시도하지 않습니다.")
        return None

    try:
        logger.info("EasyOCR Reader 초기화 시작... (처음 실행 시 모델 다운로드로 시간이 소요됩니다)")
        _easyocr_reader = easyocr.Reader(['ko', 'en'], gpu=False)
        logger.info("EasyOCR Reader 초기화 완료")
        return _easyocr_reader
    except Exception as e:
        logger.error(f"EasyOCR Reader 초기화 실패: {e}")
        _easyocr_init_attempted = True
        return None


# =============================================
# OCR 처리 함수
# =============================================
def get_post_text_upstage(image_stream: BytesIO) -> str:
    """
    Upstage OCR API로 이미지에서 텍스트 추출

    Args:
        image_stream: 이미지 스트림

    Returns:
        str: 추출된 텍스트

    Raises:
        Exception: API 호출 실패 또는 응답 형식 오류
    """
    url = "https://api.upstage.ai/v1/document-digitization"
    headers = {
        "Authorization": f"Bearer {settings.UPSTAGE_API_KEY}"
    }

    files = {
        "document": ("instagram.jpg", image_stream, "image/jpeg")
    }
    data = {"model": "ocr"}

    response = requests.post(url, headers=headers, files=files, data=data, timeout=30)
    response.raise_for_status()  # HTTP 에러 발생 시 예외 발생

    response_data = response.json()

    # 응답 검증
    if 'text' not in response_data:
        raise KeyError("Upstage OCR 응답에 'text' 키가 없습니다")

    ocr_text = response_data['text']
    logger.info("Upstage OCR 처리 완료")

    return ocr_text


def get_post_text_easyocr(image_stream: BytesIO) -> str:
    """
    EasyOCR로 이미지에서 텍스트 추출 (싱글톤 패턴)

    Args:
        image_stream: 이미지 스트림

    Returns:
        str: 추출된 텍스트 (실패 시 빈 문자열)
    """
    # 싱글톤 Reader 가져오기
    easyocr_reader = get_easyocr_reader()

    if easyocr_reader is None:
        logger.warning("EasyOCR Reader를 사용할 수 없습니다. OCR 처리를 건너뜁니다.")
        return ""

    try:
        image_bytes = image_stream.read()

        result = easyocr_reader.readtext(image_bytes)

        if not result:
            logger.debug("EasyOCR: 이미지에서 텍스트를 찾지 못했습니다")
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
    