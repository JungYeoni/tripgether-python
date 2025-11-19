"""src.api.robust_router.py 
실서비스용 인스타그램 릴스/이미지 전체 파이프라인 처리 라우터
"""
import logging
from fastapi import APIRouter, Depends, HTTPException
from src.models.place_extraction_response import PlaceExtractionResponse
from src.models.place_extraction_request import PlaceExtractionRequest
from src.models.extraction_state import ExtractionState
from src.models.content_info import ContentInfo
from src.models.place_extraction_dict import PlaceExtractionDict
from src.services.workflow import run_video_workflow
from src.services.preprocess.sns import extract_youtube_metadata, extract_instagram_metadata
from src.utils.common import verify_api_key
from src.core.exceptions import CustomError

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["robust"])


@router.post("/extract-places-robust", response_model=PlaceExtractionResponse, status_code=200)
def extract_places_robust(
    request: PlaceExtractionRequest,
    api_key: str = Depends(verify_api_key)
):
    """
    실서비스용: 백엔드로부터 장소 추출 요청을 받아 처리합니다.
    YouTube 및 Instagram (이미지/비디오) 콘텐츠를 지원합니다.

    Args:
        request(PlaceExtractionRequest): 장소 추출 요청 데이터 (contentId, snsUrl)
        api_key(str): 검증된 API Key

    Returns:
        PlaceExtractionResponse: 처리 결과 응답 (resultStatus, contentInfo, places 포함)

    Raises:
        HTTPException:
            - 401: API Key 불일치
    """
    logger.info(f"실서비스용 장소 추출 요청: contentId={request.contentId}, url={request.snsUrl}")

    # ExtractionState 초기화
    state: ExtractionState = {
        'contentId': str(request.contentId),
        'snsUrl': request.snsUrl,
        'snsPlatform': '',
        'contentType': '',
        'authorName': '',
        'authorHandle': '',
        'extractedData': {},
        'result': []
    }

    try:
        # 1. 워크플로우 실행 (이미지/비디오 모두 처리)
        # run_video_workflow 내부에서 sns_router를 호출하여 플랫폼/타입 자동 감지 및 콘텐츠 다운로드 수행
        result = run_video_workflow(state)
        logger.info(f"워크플로우 실행 완료: 플랫폼={state.get('snsPlatform')}, 타입={state.get('contentType')}")

        # 3. 메타데이터 추출
        sns_platform = state.get('snsPlatform', '').lower()
        metadata = {}
        
        if sns_platform == 'youtube':
            metadata = extract_youtube_metadata(state)
            platform = "YOUTUBE"
        elif sns_platform == 'instagram':
            metadata = extract_instagram_metadata(state)
            platform = "INSTAGRAM"
        else:
            logger.warning(f"지원하지 않는 플랫폼: {sns_platform}")
            metadata = {
                "title": f"Unknown Platform - {request.snsUrl}",
                "thumbnailUrl": None
            }
            platform = "INSTAGRAM"  # 기본값

        # 4. ContentInfo 생성
        content_info = ContentInfo(
            contentId=request.contentId,
            thumbnailUrl=metadata.get('thumbnailUrl'),
            platform=platform,
            title=metadata.get('title', ''),
            summary=None  # 향후 LLM 요약 기능 추가 시 사용
        )

        # 5. 장소 리스트 추출
        places = []
        if result and hasattr(result, 'places'):
            places = result.places
        elif isinstance(result, list):
            places = result
        elif result is None:
            places = []

        # 6. 성공 응답 반환
        return PlaceExtractionResponse(
            resultStatus="SUCCESS",
            contentInfo=content_info,
            places=places
        )

    except CustomError as ce:
        logger.error(f"장소 추출 실패: {ce.message}")
        # 에러 응답 반환 (HTTPException 대신)
        try:
            # 기본 메타데이터로 ContentInfo 생성
            sns_platform = state.get('snsPlatform', '').lower()
            platform = "YOUTUBE" if sns_platform == 'youtube' else "INSTAGRAM"
            
            content_info = ContentInfo(
                contentId=request.contentId,
                thumbnailUrl=None,
                platform=platform,
                title=f"Error - {request.snsUrl}",
                summary=None
            )
            
            return PlaceExtractionResponse(
                resultStatus="ERROR",
                contentInfo=content_info,
                places=[]
            )
        except Exception:
            # ContentInfo 생성도 실패한 경우 최소한의 응답
            content_info = ContentInfo(
                contentId=request.contentId,
                thumbnailUrl=None,
                platform="INSTAGRAM",
                title="Error",
                summary=None
            )
            return PlaceExtractionResponse(
                resultStatus="ERROR",
                contentInfo=content_info,
                places=[]
            )
    
    except Exception as e:
        logger.exception(f"장소 추출 중 서버 오류 발생: {str(e)}")
        # 에러 응답 반환
        try:
            content_info = ContentInfo(
                contentId=request.contentId,
                thumbnailUrl=None,
                platform="INSTAGRAM",
                title="Server Error",
                summary=None
            )
            return PlaceExtractionResponse(
                resultStatus="ERROR",
                contentInfo=content_info,
                places=[]
            )
        except Exception:
            # 최종 폴백: HTTPException (API 키 검증 실패 등)
            raise HTTPException(status_code=500, detail="서버 내부 오류가 발생했습니다")