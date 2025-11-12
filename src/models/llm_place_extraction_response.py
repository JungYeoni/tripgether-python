"""src.llm_models.place_extraction_request
LLM 전용 장소 정보 추출 응답 DTO
"""
from pydantic import BaseModel, Field
from typing import List, Dict

class LLMPlaceExtractionResponse(BaseModel):
    """
    LLM 전용 장소 추출 응답 DTO
    """
    model: str = Field(..., description="사용된 LLM 모델명")
    promptVersion: str = Field(..., description="프롬프트 버전")
    result: List[Dict[str, str]] = Field(..., description="장소 정보 추출 결과")

    class Config:
        json_schema_extra = {
            "example": {
                "model": "gemini-2.5-flash",
                "promptVersion": "v1.0",
                "result": [
                    {
                        "name": "명동 교자",
                        "address": "서울특별시 중구 명동길 29",
                        "description": "칼국수와 만두로 유명한 맛집으로, 점심시간에는 늘 줄이 길어요."
                    }
                ]
            }
        }