"""src.apis.place_router
장소 추출 API 라우터 (Spring의 PlaceController와 유사한 역할)
"""
import logging

import len
from fastapi import APIRouter, Depends, HTTPException
from src.models import (
    PlaceExtractionRequest,
    PlaceExtractionResponse,
    ExtractionState,
    ContentInfo
)
from src.services.workflow import run_image_workflow, run_video_workflow
from src.services.modules.llm import get_llm_response
from src.services.workflow import demo_process  # FIXME: 임시로 데모 워크플로우 사용
from src.utils.common import verify_api_key
from src.core.exceptions import CustomError

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["places"])


@router.post("/extract-places", response_model=PlaceExtractionResponse, status_code=200)
def demo_extraction(
    request: PlaceExtractionRequest,
    api_key: str = Depends(verify_api_key)
):
    """
    데모용: 백엔드로부터 장소 추출 요청을 받아 처리합니다.

    Args:
        request(LLMPlaceExtractionRequest): 장소 추출 요청 데이터 (snsUrl)
        api_key(str): 검증된 API Key

    Returns:
        LLMPlaceExtractionResponse: 처리 상태 응답

    Raises:
        HTTPException:
            - 401: API Key 불일치
            - 422: 릴스 처리 실패
            - 500: 서버 내부 오류
    """
    logger.info(f"데모용 장소 추출 요청: url={request.snsUrl}")

    try:
        # 데모 파이프라인 실행
        result = demo_process(request.snsUrl)
        logger.info(f"데모용 장소 추출 성공")

        return PlaceExtractionResponse(
            resultStatus="SUCCESS",
            contentInfo=ContentInfo(
                contentId=request.contentId,
                thumbnailUrl=None,
                platform="INSTAGRAM",
                title="",
                summary=None
            ),
            places=result.places
        )

    except CustomError as ce:
        logger.error(f"데모용 장소 추출 실패: {ce.message}")
        raise HTTPException(status_code=422, detail=ce.message)
    
    except Exception as e:
        logger.exception(f"데모용 장소 추출 중 서버 오류 발생: {str(e)}")
        raise HTTPException(status_code=500, detail="서버 내부 오류가 발생했습니다"
)
# def extract_places_video(
#     request: PlaceExtractionRequest,
#     api_key: str = Depends(verify_api_key)
# ):
#     """
#     백엔드로부터 비디오 장소 추출 요청을 받아 처리합니다.

#     Args:
#         request(PlaceExtractionRequest): 장소 추출 요청 데이터 (contentId, snsUrl)
#         api_key(str): 검증된 API Key

#     Returns:
#         PlaceExtractionResponse: 처리 상태 응답

#     Raises:
#         HTTPException:
#             - 401: API Key 불일치
#             - 422: 릴스 처리 실패
#             - 500: 서버 내부 오류
#     """
#     logger.info(f"비디오 장소 추출 요청: contentId={request.contentId}, url={request.snsUrl}")

#     try:
#         # ExtractionState 생성
#         state: ExtractionState = {
#             'extractionId': str(request.contentId),
#             'sourceUrl': request.snsUrl,
#             'siteDomain': '',
#             'fileType': '',
#             'extractedData': {},
#             'result': []
#         }
        
#         # 릴스 처리 파이프라인 실행
#         result = process_url(state)

#         if result is None:
#             raise CustomError("비디오 처리에 실패했습니다")

#         logger.info(f"비디오 장소 추출 완료: contentId={request.contentId}")
#         return PlaceExtractionResponse(
#             contentId=request.contentId,
#             status="ACCEPTED",
#             result=result
#         )

#     except CustomError as e:
#         logger.error(f"비디오 처리 실패: {e.message}", exc_info=True)
#         raise HTTPException(status_code=422, detail=e.message)

#     except HTTPException:
#         raise  # HTTPException은 그대로 전달

#     except Exception as e:
#         logger.exception(f"예상치 못한 오류: contentId={request.contentId}")
#         raise HTTPException(
#             status_code=500,
#             detail=f"서버 내부 오류가 발생했습니다: {str(e)}"
#         )


@router.post("/extract-places-pic", response_model=PlaceExtractionResponse, status_code=202)
def extract_places_image(
    request: PlaceExtractionRequest,
    api_key: str = Depends(verify_api_key)
):
    """
    백엔드로부터 이미지 장소 추출 요청을 받아 처리합니다.

    Args:
        request(PlaceExtractionRequest): 장소 추출 요청 데이터 (contentId, snsUrl)
        api_key(str): 검증된 API Key

    Returns:
        PlaceExtractionResponse: 처리 상태 응답 (202 Accepted)

    Raises:
        HTTPException:
            - 401: API Key 불일치
            - 422: 이미지 처리 실패
            - 500: 서버 내부 오류
    """
    logger.info(f"이미지 장소 추출 요청: contentId={request.contentId}, url={request.snsUrl}")

    try:
        # ExtractionState 생성
        state: ExtractionState = {
            'extractionId': str(request.contentId),
            'sourceUrl': request.snsUrl,
            'siteDomain': '',
            'fileType': '',
            'extractedData': {},
            'result': []
        }
        
        # 이미지 처리 파이프라인 실행
        result = process_pic(state)

        if result is None:
            raise CustomError("이미지 처리에 실패했습니다")

        logger.info(f"이미지 장소 추출 완료: contentId={request.contentId}")
        return PlaceExtractionResponse(
            contentId=request.contentId,
            status="ACCEPTED",
            result=result
        )

    except CustomError as e:
        logger.error(f"이미지 처리 실패: {e.message}", exc_info=True)
        raise HTTPException(status_code=422, detail=e.message)

    except HTTPException:
        raise  # HTTPException은 그대로 전달

    except Exception as e:
        logger.exception(f"예상치 못한 오류: contentId={request.contentId}")
        raise HTTPException(
            status_code=500,
            detail=f"서버 내부 오류가 발생했습니다: {str(e)}"
        )

# @router.post(
#     "/api/llm-place-extract",
#     response_model=LLMPlaceExtractionResponse,
#     status_code=200
# )
# def llm_place_extract(
#     request: LLMPlaceExtractionRequest,
#     api_key: str = Depends(verify_api_key)
# ):
#     """
#     SNS 콘텐츠의 captionText / transcriptionText / ocrText를 기반으로
#     LLM이 장소명, 도로명 주소, 설명을 구조적으로 추출합니다.
    
    
#     Args:
#         request (LLMPlaceExtractionRequest): LLM 입력 데이터 (captionText, transcriptionText, ocrText)
#         api_key (str): 검증된 API Key

#     Returns:
#         LLMPlaceExtractionResponse: LLM이 추출한 장소 정보 결과
#     """
#     logger.info(
#         f"LLM 장소 추출 요청 수신 | "
#         f"captionText 길이={len(request.captionText)}, "
#         f"transcriptionText 길이={len(request.transcriptionText)}, "
#         f"ocrText 길이={len(request.ocrText)}"
#     )

#     try:
#         # LLM 호출 
#         result = get_response(
#             captionText=request.caption,
#             transcriptionText=request.transcription,
#             ocrText=request.ocr_data
#         )

#         # 응답 스키마 구성
#         response = LLMPlaceExtractionResponse(
#             model="gemini-2.5-flash",
#             promptVersion="v1.0",
#             result=result["result"],
#         )

#         logger.info("LLM 기반 장소 정보 추출 완료")
#         return response

#     except Exception as e:
#         logger.exception("LLM 엔드포인트 처리 중 오류 발생", exc_info=True)
        
#         raise HTTPException(
#             status_code=500,
#             detail=f"LLM 엔드포인트 처리 중 오류 발생: {str(e)}"
#         )