from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    anthropic_api_key: str = ""
    anthropic_model: str = "claude-sonnet-4-20250514"
    anthropic_extraction_model: str = ""
    anthropic_ranking_model: str = ""
    anthropic_extraction_timeout_seconds: float = 60.0
    anthropic_ranking_timeout_seconds: float = 90.0
    anthropic_max_retries: int = 2
    ctgov_base_url: str = "https://clinicaltrials.gov/api/v2"
    ctg_min_results: int = 5
    cors_origins: list[str] = ["http://localhost:5173", "http://localhost:3000"]
    api_auth_enabled: bool = False
    api_keys: list[str] = []
    rate_limit_enabled: bool = False
    rate_limit_requests: int = 20
    rate_limit_window_seconds: int = 60

    class Config:
        env_file = ".env"


@lru_cache()
def get_settings() -> Settings:
    return Settings()
