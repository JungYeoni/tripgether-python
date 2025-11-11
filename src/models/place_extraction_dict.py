"""src.models.place_extraction_dict
장소 추출 데이터 스키마
"""
from typing import TypedDict


class PlaceExtractionDict(TypedDict):
    """
    장소 추출 데이터 스키마

    Snippet
    {
      "id": "place-uuid-1",
      "name": "명동 교자",
      "address": "서울특별시 중구 명동길 29",
      "description": "칼국수와 만두로 유명한 맛집"
      "latitude": 37.5635,
      "longitude": 126.9850
    }
    """
    contentId: str
    name: str
    address: str
    description: str
    latitude: float
    longitude: float

