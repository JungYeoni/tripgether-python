"""src.modules.models.llm
콘텐츠의 텍스트 데이터를 기반으로 LLM을 통해 장소 정보를 구조적으로 추출합니다.
"""

import logging
from google import genai

from src.core.config import settings
from src.models.place_extraction_dict import PlaceExtractionDict, PlaceExtractionDictList

logger = logging.getLogger(__name__)


# =============================================
# LLM 호출 함수 
# =============================================
def get_llm_response(context: str):
    client = genai.Client(api_key=settings.GOOGLE_API_KEY)
    
    prompt = f"""
    <Context>를 토대로 장소의 상호명과 주소, 요약을 추출하라.
    모든 출력은 JSON 형식이어야 한다.

    <Context>
    {context}
    </Context>

    - name(str): 장소의 상호명
    - address(str): 장소의 주소
    - description(str): 장소에 대한 간단한 설명
    """
    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=prompt,
        config={
            "response_mime_type": "application/json",
            "response_json_schema": PlaceExtractionDictList.model_json_schema(),
        },
    )
    print("LLM 응답 수신 완료")

    result = PlaceExtractionDictList.model_validate_json(response.text)
    print(result)
    return result