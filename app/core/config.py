from pydantic_settings import SettingsConfigDict, BaseSettings
from typing import Optional


class Settings(BaseSettings):
    LOG_LEVEL: Optional[str] = "TDEBUG"

    model_config = SettingsConfigDict(case_sensitive=True)


settings = Settings()
