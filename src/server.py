from fastapi import FastAPI
from src.workflow import process_reel

app = FastAPI(
    title="Tripgether Reels Processor",
    description="트립게더의 릴스 데이터 추출 파이프라인입니다."
)

@app.post("/process")
def processor(url: str):
    """
    릴스 처리 요청을 받아 동기적으로 파이프라인을 실행합니다.
    """
    result = process_reel(url)

    if result is None:
        return {"status": "error", "message": "릴스 처리에 실패했습니다."}
    
    return {"status": "success", "data": result}