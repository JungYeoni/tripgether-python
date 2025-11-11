"""src.modules.schemas.py
API 요청/응답에 사용되는 Pydantic 스키마 정의
"""
from pydantic import BaseModel, Field
from typing import TypedDict
from uuid import UUID
from typing import Optional  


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
    


class PlaceExtractionRequest(BaseModel):
    """
    장소 추출 요청 DTO
    백엔드로부터 받는 요청 데이터 구조
    """
    contentId: UUID = Field(..., description="Content UUID")
    snsUrl: str = Field(..., description="SNS URL (Instagram Reels)")

    class Config:
        json_schema_extra = {
            "example": {
                "contentId": "550e8400-e29b-41d4-a716-446655440000",
                "snsUrl": "https://www.instagram.com/p/ABC123/"
            }
        }


class PlaceExtractionResponse(BaseModel):
    """
    장소 추출 응답 DTO
    백엔드로 반환하는 응답 데이터 구조
    """
    contentId: UUID = Field(..., description="Content UUID")
    status: str = Field(default="ACCEPTED", description="처리 상태")

    # [임시] 추가
    result: Optional[str] = None 
    class Config:
        json_schema_extra = {
            "example": {
                "contentId": "550e8400-e29b-41d4-a716-446655440000",
                "status": "ACCEPTED",
                "result": "📍위치: 제주시 애월읍... \n💬장소 요약: ... \n✅태그: ..."
            }
        }
