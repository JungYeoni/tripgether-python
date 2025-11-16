"""src.modules.models.llm
콘텐츠의 텍스트 데이터를 기반으로 LLM을 통해 장소 정보를 구조적으로 추출합니다.
"""
import json
from google import genai
from src.core.config import settings
from src.models.extracted_data_dict import ExtractedDataDict
from src.models.extraction_state import ExtractionState
from src.models.llm_extraction_dict import PlaceExtractionDict, PlaceExtractionDictList

# def get_llm_response(context: str):
#     client = genai.Client(api_key=settings.GOOGLE_API_KEY)
    
#     prompt = f"""
#     <Context>를 토대로 장소의 상호명과 주소, 요약을 추출하라.
#     모든 출력은 JSON 형식이어야 한다.

#     <Context>
#     {context}
#     </Context>

#     - name(str): 장소의 상호명
#     - address(str): 장소의 주소
#     - description(str): 장소에 대한 간단한 설명
#     """
#     response = client.models.generate_content(
#         model="gemini-2.5-flash",
#         contents=prompt,
#         config={
#             "response_mime_type": "application/json",
#             "response_json_schema": PlaceExtractionDictList.model_json_schema(),
#         },
#     )
#     print("LLM 응답 수신 완료")

#     result = PlaceExtractionDictList.model_validate_json(response.text)
#     print(result)
#     return result

"""
workflow.py에 맞게 수정
"""
def build_context(caption: str, transcription: str, ocr_text: str) -> str:
    return f"""
[Caption]
{caption}

[Speech-To-Text]
{transcription}

[Video-OCR]
{ocr_text}
""".strip()

def get_llm_response(caption: str, transcription: str, ocr_text: str):
    """
    caption, transcription, OCR 세 가지 입력을 받아
    PlaceExtractionDictList JSON 구조로 반환합니다.
    """
    client = genai.Client(api_key=settings.GOOGLE_API_KEY)

    # 1. 하나의 문맥으로 합치기
    context = build_context(caption, transcription, ocr_text)

    # 2. LM 프롬프트 생성
    prompt = f"""
다음 <Context>를 분석하여 장소의 상호명, 주소, 설명을 JSON 형식으로 추출하시오.

<Context>
{context}
</Context>

출력 스키마는 다음과 같다:
- name(str): 장소 이름
- address(str): 장소 주소
- description(str): 장소 설명

반드시 JSON 형식으로 출력하라.
    """

    # 3. Gemini에 JSON Schema 명시
    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=prompt,
        config={
            "response_mime_type": "application/json",
            "response_json_schema": PlaceExtractionDictList.model_json_schema(),
        },
    )

    print("LLM 응답 수신 완료")

    # 4. JSON → Pydantic 모델로 검증
    result = PlaceExtractionDictList.model_validate_json(response.text)
    print(result)

    return result