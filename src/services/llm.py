"""src.modules.models.llm
콘텐츠의 텍스트 데이터를 기반으로 LLM을 통해 장소 정보를 구조적으로 추출합니다.
"""

import logging
from pathlib import Path
from src.core.config import settings
from src.models import LLMPlaceExtractionRequest, LLMPlaceExtractionResponse

logger = logging.getLogger(__name__)

# =============================================
# 프롬프트 텍스트 파일 로드 유틸
# =============================================
def load_prompt_file(filename: str) -> str:

    prompt_dir = Path(__file__).resolve().parent.parent / "prompt"
    file_path = prompt_dir / filename
    if not file_path.exists():
        logger.error(f"[LLM] Prompt file not found: {file_path}")
        return ""
    try:
        return file_path.read_text(encoding="utf-8").strip()
    except Exception as e:
        logger.exception(f"[LLM] Failed to read {filename}: {e}")
        return ""
    
# =============================================
# 프롬프트 조합 로직
# =============================================

def build_prompt(caption_text: str) -> str:
    """
    3개의 프롬프트 블록(context, extract, output_format)을 결합해 최종 LLM 입력을 만듭니다.
    """
    context = load_prompt_file("prompt_context.txt")
    extract = load_prompt_file("prompt_extract_place.txt")
    output_format = load_prompt_file("prompt_output_format.txt")

    prompt = f"{context}\n\n{extract}\n\nUser Content:\n{caption_text}\n\n{output_format}"
    logger.info("[LLM] Prompt successfully built.")
    return prompt

# =============================================
# LLM 호출 함수 
# =============================================
