"""src.modules.models.ocr.py
인스타그램 게시물 이미지의 텍스트를 OCR을 통해 추출합니다.
"""
import requests
import json
from io import BytesIO
from src.core.config import settings


def get_post_text(image_stream: BytesIO) -> str:
    """
    인스타그램 게시물 이미지의 텍스트를 OCR을 통해 추출합니다.
    
    Args:
        - image_stream(BytesIO): 이미지 인메모리 바이너리 파일 (PNG 포맷)
    
    Returns:
        - full_text(str): 이미지의 텍스트 추출물, 실패 시 빈 문자열 ""을 반환합니다. 
    """
    url = "https://api.upstage.ai/v1/document-digitization"
    headers = {
        "Authorization": f"Bearer {settings.UPSTAGE_API_KEY}"
    }
    
    # 파일 이름과 타입 image/png로 변경
    files = {
        "document": ("instagram.png", image_stream, "image/png")
    }
    data = {"model": "ocr"}

    try: 
        response = requests.post(
            url,
            headers=headers,
            files=files,
            data = data
        )
        
        # 200 OK 가 아닌 응답이 오면 오류 발생 시킴
        response.raise_for_status()

        response_data = response.json()

        if 'text' not in response_data:
            print(f"❌ OCR API 오류: 응답에 'text' 키가 없습니다.  응답: {response_data}")
            return ""
        
        print("✅ OCR 1 프레임 처리 완료")
        return response_data['text']
    
    # 모든 상황에서 예외 처리 코드 작성 
    except requests.exceptions.HTTPError as e:
        # 4xx, 5xx 에러 (API KEY가 잘못되었거나/ 서버가 다운된 경우)
        print(f"❌ OCR API 오류 (HTTP Status) {e.response.status_code}): {e.response.text}")
        return ""
    except requests.exceptions.RequestException as e:
        # 네트워크 연결 오류
        print(f"❌ OCR API 오류 (Network Error): {e}")
        return ""
    except json.JSONDecodeError as e:
        # API가 json이 아닌 응답을 보낸 경우
        print(f"❌ OCR API 오류: json 응답을 파싱할 수 없습니다. ")
        return ""
    except Exception as e:
        # 그 외 예상치 못한 오류 
        print(f"❌ OCR 모듈에서 알 수 없는 오류 발생: {e}")
        return ""
