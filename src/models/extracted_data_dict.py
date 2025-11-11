"""src.models.extracted_data_dict
추출된 데이터 스키마
"""
from typing import TypedDict


class ExtractedDataDict(TypedDict):
    """
    추출된 데이터 스키마

    Snippet
    """
    videoStream: bytes
    captionText: str
    audioStream: bytes
    transcriptionText: str
    ocrText: str

