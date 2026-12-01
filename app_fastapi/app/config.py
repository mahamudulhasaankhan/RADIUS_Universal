from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "RADIUS Manager (FastAPI)"
    database_url: str = "sqlite:///./radius_fastapi.db"
    debug: bool = False


settings = Settings()