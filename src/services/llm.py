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


def get_response(
    captionText: str,
    transcriptionText: str = "",
    ocrText: str = ""
) -> dict:
    """
    콘텐츠의 텍스트 데이터를 기반으로 LLM을 통해 장소 정보를 구조적으로 추출하는 기능을 제공합니다.

    입력 데이터는 다음과 같습니다:
        1. captionText (게시물 본문 텍스트)
        2. transcriptionText (음성 → 텍스트 변환 결과)
        3. ocrText (비디오 또는 이미지 OCR 결과)
    
    Args:
        - captionText (str): 게시물 본문 텍스트
        - transcriptionText (str, optional): 음성(STT) 텍스트
        - ocrText (str, optional): 이미지/비디오 OCR 텍스트

    Returns:
        - dict: {
            "result": [{
                "name": str,
                "address": str,
                "description": str
            }]
        }
    """

    client = genai.Client(api_key=settings.GOOGLE_API_KEY)

    # =============================================
    # json 구조화 프롬프트 
    # =============================================

    transcription_text = transcriptionText or "정보 없음"
    ocr_text = ocrText or "정보 없음"

    # 1. 기본 컨텍스트 정의
    context_block = """
<Context>
다음은 SNS(Instagram, Youtube Shorts 등)의 게시물 데이터입니다.
게시물에는 장소명, 도로명 주소, 분위기, 후기 등이 포함될 수 있습니다.
</Context>
"""

    # 2. 입력 데이터 섹션
    input_block = f"""
# 입력 데이터
[게시물 캡션]
{captionText}

[음성(STT)]
{transcription_text}

[OCR 텍스트]
{ocr_text}
"""

    # 3. 출력 형식 명시
    output_format_block = """
# 출력 형식 (반드시 아래 JSON 형식만 출력)
{
  "result": [{
    "name": "상호명 또는 장소명",
    "address": "도로명 주소 또는 '정보 부족'",
    "description": "인스타그램 게시물 문체를 반영한 자연스러운 장소 설명"
  }]
}
"""

    # 4. 작업 지시문 
    instruction_block = """
# 지시사항
1. 'name'은 상호명 또는 장소명을 추출하라.
2. 'address'는 도로명 주소로 작성하라. 없으면 '정보 부족'으로 표기하라.
3. 'description'은 인스타그램 게시물의 감성, 문체, 분위기를 반영해
   자연스럽고 따뜻한 후기톤으로 1~2문장으로 작성하라.
4. 문어체 대신 일상적인 표현을 사용하고, 감탄사나 광고성 표현은 피하라.
5. 반드시 JSON 형식만 출력하고 여분의 설명은 포함하지 마라.
"""

    # 5. 프롬프트 조합
    prompt = "\n".join([
        context_block,
        input_block,
        output_format_block,
        instruction_block
    ])

    # ----------------------------------------------------
    # 모델 호출
    # ----------------------------------------------------
    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=prompt,
    )

    # ----------------------------------------------------
    # JSON 파싱 (스키마 호환)
    # ----------------------------------------------------
    try:
        result_data = json.loads(response.text)
        if "result" not in result_data:
            result_data = {"result": [result_data]}
    except Exception:
        result_data = {
            "result": [{
                "name": "",
                "address": "",
                "description": response.text.strip()
            }]
        }

    return result_data
