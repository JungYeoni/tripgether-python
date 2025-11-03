"""src.core.config.py
.env 파일에서 API키를 할당합니다.
"""
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    GOOGLE_API_KEY: str
    UPSTAGE_API_KEY: str
    AI_SERVER_API_KEY: str
    model_config = SettingsConfigDict(env_file=".env")
settings = Settings()
