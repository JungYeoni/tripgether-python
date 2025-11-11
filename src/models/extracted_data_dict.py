"""src.models.extracted_data_dict
추출된 데이터 스키마
"""
from typing import TypedDict


class ExtractedDataDict(TypedDict, total=False):
    """
    추출된 데이터 스키마
    
    total=False로 설정하여 모든 필드를 선택적으로 만듭니다.
    파이프라인 진행에 따라 점진적으로 필드가 채워집니다.
    """
    videoStream: bytes
    captionText: str
    audioStream: bytes
    transcriptionText: str
    ocrText: str

