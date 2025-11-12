"""src.modules.models.llm
콘텐츠의 텍스트 데이터를 기반으로 LLM을 통해 장소 정보를 구조적으로 추출합니다.
"""
import json
from google import genai
from src.core.config import settings
from src.models.extracted_data_dict import ExtractedDataDict
from src.models.extraction_state import ExtractionState


def get_llm_response(state: ExtractionState):
    client = genai.Client(api_key=settings.GOOGLE_API_KEY)
    
    prompt = f"""
    <Context>를 토대로 장소의 상호명과 주소, 요약을 추출하라.
    모든 출력은 JSON 형식이어야 한다.

    <Context>
    {state}
    </Context>

    """
    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=prompt,
        config={
            "response_mime_type": "application/json",
            "response_json_schema": ExtractedDataDict.model_json_schema(),
        },
    )

    result = ExtractedDataDict.model_validate_json(response.text)
    print(result)
