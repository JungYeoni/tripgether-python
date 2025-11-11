"""src.utils.common
공통 유틸리티 함수 (Spring의 CommonUtil 스타일)
"""
import logging
from fastapi import Header, HTTPException
from src.core.config import settings

logger = logging.getLogger(__name__)


async def verify_api_key(x_api_key: str = Header(..., alias="X-API-Key")):
    """
    백엔드 요청의 API Key를 검증합니다.

    Args:
        x_api_key(str): Request Header의 X-API-Key 값

    Raises:
        HTTPException: API Key가 일치하지 않을 경우 401

    Returns:
        str: 검증된 API Key
    """
    if x_api_key != settings.AI_SERVER_API_KEY:
        logger.warning("유효하지 않은 API Key 시도")
        raise HTTPException(
            status_code=401,
            detail="Unauthorized: Invalid API Key"
        )
    return x_api_key


def validate_url_length(url: str, max_length: int = 2048) -> None:
    """
    URL 길이 검증

    Args:
        url: 검증할 URL
        max_length: 최대 길이 (기본 2048)

    Raises:
        CustomError: URL 길이 초과 시
    """
    from src.core.exceptions import CustomError

    if len(url) > max_length:
        raise CustomError(f"URL 길이가 {max_length}자를 초과했습니다")


def mask_sensitive_data(data: str, show_chars: int = 2) -> str:
    """
    민감 데이터 마스킹 (로그 출력 시 사용)

    Args:
        data: 마스킹할 문자열
        show_chars: 앞뒤로 보여줄 문자 수

    Returns:
        str: 마스킹된 문자열

    Examples:
        >>> mask_sensitive_data("my_secret_key_12345")
        'my***45'
    """
    if not data or len(data) <= show_chars * 2:
        return "****"

    return data[:show_chars] + "*" * (len(data) - show_chars * 2) + data[-show_chars:]
