from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    OLLAMA_HOST: str = "http://localhost:11434"
    DETECTION_MODEL: str = "llama3"
    EXTRACTION_MODEL: str = "llama3"
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    DEBUG: bool = True

    class Config:
        env_file = ".env"
        extra = "ignore"


settings = Settings()
