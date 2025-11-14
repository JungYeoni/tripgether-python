# ✈️Tripgether Reel Process Pipeline

<!-- 수정하지마세요 최신버전이 자동으로 동기화 됩니다 -->
<!-- 수정하지마세요 자동으로 동기화 됩니다 -->

<!-- 수정하지마세요 자동으로 동기화 됩니다 -->
## 최신 버전 : v0.1.31 (2025-11-14)

<!-- 수정하지마세요 최신버전이 자동으로 동기화 됩니다 -->

[전체 버전 기록 보기](CHANGELOG.md)
</br>

> 릴스 URL을 입력 받아 릴스에 나타난 장소 정보를 정리하여 제공합니다.

## Structure

```
.
├── README.md
├── pyproject.toml              # 의존성 및 버전 관리
├── 📂src
│   ├── 📂core                   # 핵심 설정
│   │   ├── config.py           # 환경변수 설정
│   │   ├── logging.py          # 로깅 설정
│   │   └── exceptions.py       # 커스텀 예외
│   ├── 📂apis                   # API 엔드포인트
│   │   └── place_router.py     # 장소 추출 API 라우터
│   ├── 📂models                 # 데이터 스키마
│   │   └── schemas.py          # Pydantic 모델
│   ├── 📂services               # 비즈니스 로직
│   │   ├── workflow.py         # 메인 워크플로우
│   │   ├── 📂models             # AI 모델
│   │   │   ├── llm.py          # LLM (Gemini)
│   │   │   ├── stt.py          # 음성 인식 (Whisper)
│   │   │   └── ocr.py          # 텍스트 인식 (EasyOCR)
│   │   └── 📂preprocess         # 전처리
│   │       ├── sns.py          # SNS 다운로드 (Instagram/YouTube)
│   │       ├── audio.py        # 오디오 추출
│   │       └── video.py        # 비디오 처리
│   ├── 📂utils                  # 유틸리티
│   │   └── common.py           # 공통 유틸리티 (API Key 검증 등)
│   └── 🚀main.py                # FastAPI 앱 진입점
└── uv.lock
```

### Pipeline

1. `main.py`가 FastAPI 앱을 실행하고 `/api/extract-places` 엔드포인트를 제공합니다.
2. 요청이 `apis/place_router.py`로 라우팅됩니다.
3. `utils/common.py`에서 API Key를 검증합니다.
4. `services/workflow.py`가 다음 순서로 파이프라인을 실행합니다:
   - SNS 컨텐츠 다운로드 (`sns.py`)
   - 오디오 추출 (`audio.py`)
   - 음성 텍스트 변환 (`stt.py`)
   - 비디오 OCR (`video.py` + `ocr.py`)
   - LLM 정보 요약 (`llm.py`)
5. 최종 결과가 JSON 형태로 반환됩니다.

### Error Handling & Logging

- **로깅**: Python 표준 `logging` 모듈 사용 (print 대신)
- **예외 처리**: `CustomError` 하나로 통일 (Spring의 CustomException 스타일)
- **로그 파일**: `logs/app.log`에 저장

### Features

현재 구현된 기능들은 다음과 같습니다.

- 인스타그램 릴스 다운로드
- 릴스 본문 캡션 추출
- 릴스에서 오디오만 추출
- STT 이용해 오디오 텍스트 변환
- LLM을 이용해 정리된 결과물 반환

\
구현해야 하는 기능들은 다음과 같습니다.

- 본문 X, 오디오 X, 영상에만 정보가 담긴 릴스 분석 기능

## Installation

이 프로젝트는 의존성 관리를 위해 uv를 사용합니다.\
uv는 이 링크에서 다운로드 할 수 있습니다. https://docs.astral.sh/uv/getting-started/installation/

```bash
git clone https://github.com/TEAM-Tripgether/tripgether-python.git
cd tripgether-python
```

## Quick Start

```bash
uv sync
uvicorn src.main:app --reload --port 8001
```

또는 Python으로 직접 실행:

```bash
python -m src.main
```

## Try it out

FastAPI를 사용하므로, http://127.0.0.1:8001/docs 에서 Swagger UI를 통해 테스트가 가능합니다.
