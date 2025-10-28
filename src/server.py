import time
from fastapi import FastAPI, Request, HTTPException
from src.modules.workflow import process_reel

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

@app.post("/process")
def processor(url: str):
    """
    릴스 처리 요청을 받아 동기적으로 파이프라인을 실행합니다.
    """
    try:
        result = process_reel(url)

        if result is None:
            raise HTTPException(
                status_code=422, 
                detail="릴스 처리에 실패했습니다."
            )
        
        return {"status": "success", "data": result}
    
    except HTTPException:
        raise  # HTTPException은 그대로 전달
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"서버 내부 오류가 발생했습니다: {str(e)}"
        )
