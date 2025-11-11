import time
from fastapi import FastAPI, Request, HTTPException, Header, Depends
from src.modules.workflow import process_url, process_pic
from tripgether.src.core.schemas import PlaceExtractionRequest, PlaceExtractionResponse
from src.core.config import settings

app = FastAPI(
    title="Tripgether Reels Processor",
    description="트립게더의 릴스 데이터 추출 파이프라인입니다."
)

@app.middleware("http")
async def add_process_time_header(request: Request, call_next):
    start_time = time.time()
    response = await call_next(request)
    process_time = time.time() - start_time
    
    # 응답 헤더에 처리 시간 추가
    response.headers["X-Process-Time"] = str(f"{process_time:.4f}")
    
    # 콘솔에 출력
    print(f"⏱️ 요청 처리 시간: {process_time:.4f}초")
    
    return response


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
        raise HTTPException(
            status_code=401,
            detail="Unauthorized: Invalid API Key"
        )
    return x_api_key


# [임시] status_code = 202 -> 200 ok로 변경 
@app.post("/api/extract-places", response_model=PlaceExtractionResponse, status_code=200)
def extract_places(
    request: PlaceExtractionRequest,
    api_key: str = Depends(verify_api_key)
):
    """
    백엔드로부터 장소 추출 요청을 받아 처리합니다.

    Args:
        request(PlaceExtractionRequest): 장소 추출 요청 데이터 (contentId, snsUrl)
        api_key(str): 검증된 API Key

    Returns:
        PlaceExtractionResponse: 처리 상태 응답 (202 Accepted)

    Raises:
        HTTPException:
            - 401: API Key 불일치
            - 422: 릴스 처리 실패
            - 500: 서버 내부 오류
    """
    try:
        # 릴스 처리 파이프라인 실행
        result = process_url(request.snsUrl)

        if result is None:
            raise HTTPException(
                status_code=422,
                detail="릴스 처리에 실패했습니다."
            )

        # 202 Accepted 응답 반환
        return PlaceExtractionResponse(
            contentId=request.contentId,
            status="ACCEPTED",
            result = result
        )

    except HTTPException:
        raise  # HTTPException은 그대로 전달
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"서버 내부 오류가 발생했습니다: {str(e)}"
        )
        
#이미지 url        
@app.post("/api/extract-places-pic", response_model=PlaceExtractionResponse, status_code=202)
def extract_places(
    request: PlaceExtractionRequest,
    api_key: str = Depends(verify_api_key)
):
    """
    백엔드로부터 장소 추출 요청을 받아 처리합니다.

    Args:
        request(PlaceExtractionRequest): 장소 추출 요청 데이터 (contentId, snsUrl)
        api_key(str): 검증된 API Key

    Returns:
        PlaceExtractionResponse: 처리 상태 응답 (202 Accepted)

    Raises:
        HTTPException:
            - 401: API Key 불일치
            - 422: 릴스 처리 실패
            - 500: 서버 내부 오류
    """
    try:
        # 릴스 처리 파이프라인 실행
        result = process_pic(request.snsUrl)

        if result is None:
            raise HTTPException(
                status_code=422,
                detail="릴스 처리에 실패했습니다."
            )

        # 202 Accepted 응답 반환
        return PlaceExtractionResponse(
            contentId=request.contentId,
            status="ACCEPTED"
        )

    except HTTPException:
        raise  # HTTPException은 그대로 전달
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"서버 내부 오류가 발생했습니다: {str(e)}"
        )