"""src.models.place_extraction_response
장소 추출 응답 DTO
"""
from pydantic import BaseModel, Field
from uuid import UUID
from typing import Optional, List
from src.models.llm_extraction_dict import PlaceExtractionDict, PlaceExtractionDictList


class PlaceExtractionResponse(BaseModel):
    """
    장소 추출 응답 DTO
    백엔드로 반환하는 응답 데이터 구조
    """
    contentId: UUID = Field(..., description="Content UUID")
    status: str = Field(default="ACCEPTED", description="처리 상태")
    result: PlaceExtractionDictList = Field(..., description="장소 추출 결과 리스트")
    class Config:
        json_schema_extra = {
            "example": {
                "contentId": "550e8400-e29b-41d4-a716-446655440000",
                "status": "ACCEPTED",
                "result": [{"name": "명동 교자", "address": "서울특별시 중구 명동길 29", "description": "칼국수와 만두로 유명한 맛집"}]
            }
        }

