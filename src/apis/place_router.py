"""src.apis.place_router
장소 추출 API 라우터 (Spring의 PlaceController와 유사한 역할)
"""
import asyncio
import logging
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
import requests

from src.models import PlaceExtractionRequest, PlaceExtractionResponse, ExtractionState
from src.services.workflow import run_image_workflow, run_video_workflow
from src.services.modules.llm import get_llm_response
# from src.services.workflow import demo_process  # FIXME: 임시로 데모 워크플로우 사용
from src.utils.common import verify_api_key
from src.core.exceptions import CustomError
from src.core.config import settings
from src.services.background_tasks import process_extraction_in_background

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api", tags=["places"])

@router.post("/extract-places", status_code=200)
async def extract_places(
    request: PlaceExtractionRequest,
    api_key: str = Depends(verify_api_key)
):
    """
    장소 추출 요청 엔드포인트: 백엔드로부터 SNS 콘텐츠 URL과 contentId를 전달받아 요청을 접수합니다.
    
    Args: request(PlaceExtractionRequest): 
        - contentId(UUID): 콘텐츠 식별자 
        - snsUrl(str): SNS 원본 URL 
        background_tasks(BackgroundTasks): 장소 추출 파이프라인을 비동기로 실행하는 FastAPI Background Task 객체 
        
    Returns: 
        dict: { "received": true, "message": "Processing started" } 
    
    Raises: 없음 
        — 항상 200 OK 를 즉시 반환합니다. (에러는 백그라운드 파이프라인 내부에서 처리 및 로깅됩니다.)
    """

    logger.info(
        f"extract-places 요청 수신: contentId={request.contentId}, url={request.snsUrl}"
    )

    # 1. 비동기 백그라운드 처리 시작
    asyncio.create_task(
        process_extraction_in_background(request)
    )

    # 2. 즉시 응답 반환
    return {
        "received": True,
        "message": "Processing started"
    }
