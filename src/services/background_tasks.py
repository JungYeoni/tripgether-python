"""src.services.background_tasks.py

"""
import asyncio
import logging
import httpx
from src.core.config import settings
from src.services.workflow import run_video_workflow
from src.models.place_extraction_request import PlaceExtractionRequest
from src.models import ExtractionState
from src.models.callback_request import AiCallbackRequest, CallbackContentInfo, CallbackPlace
from src.services.preprocess.sns import extract_instagram_metadata, extract_youtube_metadata

logger = logging.getLogger(__name__)


async def process_extraction_in_background(request: PlaceExtractionRequest):
  """
  백엔드로부터 받은 장소 추출 요청을 실제 파이프라인에서 처리하고
  완료되면 백엔드 /api/ai/callback 으로 결과를 전송합니다. 
  """
  try:

    # 1. ExtractionState 준비 
    state = ExtractionState(
      contentId=request.contentId,
      snsUrl=request.snsUrl,
      extractedData={}
    )

    # 2. 실제 파이프라인 실행
    logger.info(f"[Pipeline] 시작: {request.snsUrl}")
    result = run_video_workflow(state)
    logger.info(f"[Pipeline] 완료: 총 {len(result)} 개 장소 추출됨")

    # 3. 메타데이터 구성 
    platform = state['snsPlatform']
    caption_summary = state['extractedData'].get("captionText", "")

    if platform == "youtube": 
      meta = extract_youtube_metadata(state)
    else:
      meta = extract_instagram_metadata(state)

    # 4. ContentInfo 구성
    content_info = CallbackContentInfo(
      contentId=request.contentId,
      thumbnailUrl=meta.get('thumanailUrl'),
      platform=platform.upper(),
      title=meta.get('title'),
      summary=caption_summary
    )

    # 5. place 리스트 수정
    places = [
      CallbackContentInfo(
        name = p.get("name"),
        address = p.get("address"),
        description = p.get("description")
      )
      for p in result
    ]

    # 6. 최종 callback payload 생성
    callback_payload = AiCallbackRequest(
      resultStatus="SUCCESS",
      contentInfo=content_info,
      places=places
    ) 

    logger.info(f"[Callback] 전송 준비 완료 {settings.BACKEND_CALLBACK_URL}")

    # 7. 백엔드에 callback 요청 보내기 
    async with httpx.AsyncClient() as client:
      response = await client.post(
        settings.BACKEND_CALLBACK_URL,
        json=callback_payload.model_dump()
      )

      logger.info(f"[Callback] 응답 코드: {response.status_code}")
      logger.info(f"[Callback] 응답 본문: {response.text}")

      return True
    
  except Exception as e:
    logger.exception("[Background] 예외 발생")
    return False