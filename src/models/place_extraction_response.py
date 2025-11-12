"""src.models.place_extraction_response
장소 추출 응답 DTO
"""
from pydantic import BaseModel, Field
from uuid import UUID
from typing import Optional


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
                "result": "위치: 제주시 애월읍... \n장소 요약: ... \n태그: ..."
            }
        }

