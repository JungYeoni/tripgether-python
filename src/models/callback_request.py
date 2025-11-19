"""src.models.callback_request.py
AI -> 백엔드 요청 DTO
"""

from pydantic import BaseModel, Field
from typing import List, Literal
from uuid import UUID
from src.models.content_info import ContentInfo
from src.models.place_extraction_dict import PlaceExtractionDict

class AiCallbackRequest(BaseModel):
    resultStatus: Literal["SUCCESS", "ERROR"] = Field(..., description="처리 결과 상태")
    contentInfo: ContentInfo = Field(..., description="콘텐츠 정보")
    places: List[PlaceExtractionDict] = Field(default_factory=list, description="장소 정보 리스트")