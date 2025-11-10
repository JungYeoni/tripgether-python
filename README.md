# ✈️Tripgether Reel Process Pipeline

<!-- 수정하지마세요 최신버전이 자동으로 동기화 됩니다 -->
<!-- 수정하지마세요 자동으로 동기화 됩니다 -->
## 최신 버전 : v0.1.16 (2025-11-10)
<!-- 수정하지마세요 최신버전이 자동으로 동기화 됩니다 -->

[전체 버전 기록 보기](CHANGELOG.md)
</br>









> 릴스 URL을 입력 받아 릴스에 나타난 장소 정보를 정리하여 제공합니다.

## Structure
```
.
├── README.md
├── pyproject.toml              # 의존성 및 버전 관리용 파일
├── 📂src
│   ├── 📂core
│   │   ├── __init__.py
│   │   └── 🔑config.py         # 환경변수 할당
│   ├── 📂modules
│   │   ├── __init__.py
│   │   ├── 🔊audio.py          # ffmpeg 오디오 분리
│   │   ├── 📸instagram.py      # 인스타그램 릴스 다운로드
│   │   ├── 🧠llm.py            # LLM 정보 요약 생성
│   │   └── 🗣️stt.py            # 음성 텍스트 변환
│   ├── 🌐server.py             # fastapi 서버
│   └── 🚀workflow.py           # 메인 워크플로우
└── uv.lock
```
### Pipeline
1. `server.py`가 실행되어 릴스 URL을 입력 받습니다.
2. URL이 `workflow.py`에 전달 됩니다.
3. `workflow.py`는 `instagram.py` > `audio.py` > `stt.py` > `llm.py` 순으로 모듈을 실행합니다.
4. 최종 결과물이 반환됩니다.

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
uvicorn src.server:app --reload --port 8001
```

## Try it out
FastAPI를 사용하므로, http://127.0.0.1:8001/docs 에서 Swagger UI를 통해 테스트가 가능합니다.
