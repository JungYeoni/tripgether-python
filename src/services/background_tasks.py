"""src.services.background_tasks.py
비동기로 장소 추출 파이프라인을 실행하고 완료 결과를 백엔드에 callback으로 전달하는 모듈입니다.
"""

import asyncio
import logging
import httpx
from src.core.config import settings
from src.services.workflow import run_video_workflow
from src.services.preprocess.sns import extract_instagram_metadata, extract_youtube_metadata

from src.models.place_extraction_request import PlaceExtractionRequest
from src.models import ExtractionState
from src.models.callback_request import AiCallbackRequest
from src.models.content_info import ContentInfo 
from src.models.place_extraction_dict import PlaceExtractionDict

logging.getLogger("httpx").setLevel(logging.INFO)
logger = logging.getLogger(__name__)


async def process_extraction_in_background(request: PlaceExtractionRequest):
    """
    백엔드에서 전달받은 장소 추출 요청을 처리하고,
    완료되면 /api/ai/callback 으로 결과를 전송합니다.
    """

    try:
        # ExtractionState 준비
        state = ExtractionState(
            contentId=request.contentId,
            snsUrl=request.snsUrl,
            extractedData={}
        )

        logger.info(f"[Pipeline] 시작: {request.snsUrl}")

        # 파이프라인 실행
        result = await asyncio.to_thread(run_video_workflow, state)
        result_places = result.places

        logger.info(f"[Pipeline] 완료: 총 {len(result_places)}개 장소 추출됨")

        # 메타데이터 로드
        platform = state.get("snsPlatform")
        summary = state["extractedData"].get("captionText", "")

        if platform == "youtube":
            meta = await asyncio.to_thread(extract_youtube_metadata, state)
        else:
            meta = await asyncio.to_thread(extract_instagram_metadata, state)

        # ContentInfo 구성
        content_info = ContentInfo(
            contentId=request.contentId,
            platform=platform.upper(),
            title=meta.get("title"),
            summary=summary,
            thumbnailUrl=meta.get("thumbnailUrl"),
        )

        # Place 리스트 구성
        places = [
            PlaceExtractionDict(
                name=p.name,
                address=p.address,
                description=p.description
            )
            for p in result_places
        ]

        # Callback payload 구성
        callback_payload = AiCallbackRequest(
            resultStatus="SUCCESS",
            contentId=request.contentId,
            snsPlatform = platform.upper(),
            contentInfo=content_info,
            places=places
        )

        logger.info(f"[Callback] 전송 준비: {settings.BACKEND_CALLBACK_URL}")
        # logger.info(f"[Callback Request Headers] {headers}")


        # 백엔드 Callback 요청 보내기 
        # headers = {
        #     "X-API-Key": settings.BACKEND_API_KEY, 
        #     "Content-Type": "application/json"
        # }

        headers = {}

        # API Key 필요하면 추가
        if settings.BACKEND_API_KEY:
            headers["X-API-Key"] = settings.BACKEND_API_KEY

        # JWT 필요하면 추가
        if settings.BACKEND_JWT_TOKEN:
            headers["Authorization"] = f"Bearer {settings.BACKEND_JWT_TOKEN}"

        async with httpx.AsyncClient() as client:
            response = await client.post(
                settings.BACKEND_CALLBACK_URL,
                json=callback_payload.model_dump(mode="json"),
                headers=headers
            )

        logger.info(f"[Callback] 완료: {response.status_code}")
        logger.info(f"[Callback] 응답 본문: {response.text}") # 확인용 

        return True

    except Exception as e:
        logger.exception("[Background] 예외 발생")
        return False

