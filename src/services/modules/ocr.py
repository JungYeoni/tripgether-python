"""src.modules.models.ocr.py
인스타그램 게시물 이미지의 텍스트를 OCR을 통해 추출합니다.
"""
import time
import requests
import logging
from io import BytesIO
from typing import Union
from src.core.config import settings
from src.utils.common import validate_image_stream

logger = logging.getLogger(__name__)

# =============================================
# OCR 처리 함수 (Upstage OCR)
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
    logger.info(f"Upstage OCR 처리 완료: {ocr_text}")
    time.sleep(1)

    return ocr_text


# =============================================
# 메인 OCR 함수 (Upstage OCR)
# =============================================
def get_post_text(image_stream: Union[BytesIO, bytes]) -> str:
    """
    Upstage OCR로 이미지에서 텍스트 추출

    Args:
        image_stream: 이미지 스트림 (BytesIO 또는 bytes)

    Returns:
        str: 추출된 텍스트 (실패 시 빈 문자열)

    Note:
        OCR 실패 시 빈 문자열을 반환하며, 파이프라인은 계속 진행됩니다.
    """
    # 이미지 스트림 검증 및 변환
    is_valid, validated_stream = validate_image_stream(image_stream)
    if not is_valid or validated_stream is None:
        logger.warning("유효하지 않은 이미지 스트림입니다. OCR을 건너뜁니다.")
        return ""

    try:
        ocr_text = get_post_text_upstage(validated_stream)
        return ocr_text if ocr_text else ""

    except Exception as e:
        logger.warning(f"Upstage OCR 실패: {e}. OCR 없이 계속 진행합니다.")
        return ""
