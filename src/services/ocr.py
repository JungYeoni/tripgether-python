"""src.modules.models.ocr.py
인스타그램 게시물 이미지의 텍스트를 OCR을 통해 추출합니다.
"""
import requests
import json
import logging
from io import BytesIO
import easyocr
# from src.core.config import settings

logger = logging.getLogger(__name__)

# -----------------------------------------------------
# EasyOCR 리더기 1회 초기화 (서버 시작 시)
# -----------------------------------------------------
try:
    logger.info("EasyOCR 리더기를 초기화 합니다...")
    # 한국어('ko') 와 영어('en') 모델을 메모리에 로드
    easyocr_reader=  easyocr.Reader(['ko', 'en'], gpu=False) # GPU 사용 안 함. (CPU)
    logger.info("Easy OCR 리더기 초기화 완료.")
except Exception as e:
    logger.exception("EasyOCR 리더기 초기화 실패")
# -----------------------------------------------------

def extract_text_from_image(image_stream: BytesIO) -> str:
    """
    EasyOCR을 통해 인스타그램 게시물 이미지(프레임)에서 텍스트를 추출합니다.
    
    Args:
        - image_stream(BytesIO): 이미지 인메모리 바이너리 파일 (PNG 포맷)
    
    Returns:
        - full_text(str): 이미지의 텍스트 추출물, 두 방법 모두 실패 시 빈 문자열 ""을 반환합니다. 
    """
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