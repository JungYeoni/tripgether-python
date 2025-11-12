"""src.models.llm_place_extraction_request
LLM 전용 장소 정보 추출 요청 DTO
"""
from typing import Optional
from pydantic import BaseModel, Field

class LLMPlaceExtractionRequest(BaseModel):
    """
    LLM 전용 장소 정보 추출 DTO
    (이미 추출된 captionText / transcriptionText / ocrText 기반)
    """
    captionText: str = Field(..., description="게시물 캡션 텍스트")
    transcriptionText: Optional[str] = Field(default="", description="음성(STT) 텍스트")
    ocrText: Optional[str] = Field(default="", description="비디오/이미지 OCR 텍스트")
    authorName: Optional[str] = Field(default="", description="게시자 이름 또는 채널명")
    authorHandle: Optional[str] = Field(default="", decimal_places="게시자 아이디 또는 핸들 (@username/ @channel)")

    class Config:
        json_schema_extra = {
            "example": {
                "captionText": "여행 중 들른 명동 교자, 줄이 길어도 기다릴 가치가 있었어요!",
                "transcriptionText": "명동 교자에서 칼국수랑 만두 먹었는데 진짜 맛있었어요.",
                "ocrText": "명동 교자 서울특별시 중구 명동길 29",
                "authorName": "Tripgether Official",
                "authorHandle": "@tripgether_official"
            }
        }