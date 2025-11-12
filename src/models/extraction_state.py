"""src.models.extraction_state
장소 추출 플로우 스키마
"""
from typing import TypedDict
from src.models.extracted_data_dict import ExtractedDataDict
from src.models.place_extraction_dict import PlaceExtractionDict


class ExtractionState(TypedDict):
    """
    장소 추출 플로우 스키마

    Snippet
    {
        "extractionId": "place-uuid-1",
        "sourceUrl": "https://www.instagram.com/reel/ABC123/",
        "siteDomain": "instagram",
        "fileType": "video",
        "extractedData": {
            "videoStream": b'...',
            "captionText": "여행 중 만난 맛집!",
            "audioStream": b'...',
            "transcriptionText": "안녕하세요 여러분...",
            "ocrText": "특별 할인 행사 중!"
        },
        "result": [{
            "id": "place-uuid-1",
            "name": "명동 교자",
            "address": "서울특별시 중구 명동길 29",
            "description": "칼국수와 만두로 유명한 맛집",
            "latitude": 37.5635,
            "longitude": 126.9850
        }]
    }
    """
    extractionId: str
    sourceUrl: str
    siteDomain: str
    fileType: str
    extractedData: ExtractedDataDict
    result: list[PlaceExtractionDict]

