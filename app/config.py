from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    OLLAMA_HOST: str
    DETECTION_MODEL: str
    EXTRACTION_MODEL: str
    HOST: str
    PORT: int
    DEBUG: bool

    class Config:
        env_file = ".env"


settings = Settings()