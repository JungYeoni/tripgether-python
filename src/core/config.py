"""src.core.config.py
.env 파일에서 API키를 할당합니다.
"""
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    GOOGLE_API_KEY: str
    UPSTAGE_API_KEY:str
    SCRAPFLY_KEY: str
    AI_SERVER_API_KEY: str
    INSTAGRAM_POST_DOC_ID: str
    INSTAGRAM_APP_ID: str
    YOUTUBE_API_KEY: str # Youtube API 추가
    BACKEND_CALLBACK_URL: str # 추가 
    BACKEND_API_KEY: str # 추가 
    BACKEND_JWT_TOKEN: str # 추가 
    ENVIRONMENT: str = "dev"  # dev: 로컬, prod: 서버환경
    model_config = SettingsConfigDict(env_file=".env")
settings = Settings()
