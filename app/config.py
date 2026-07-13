"""
Application configuration loaded from environment variables.

WHY: Tách config ra khỏi code để dễ thay đổi giữa dev/staging/prod
mà không cần sửa code. Tech lead hay hỏi: "Làm sao deploy cùng code
lên nhiều môi trường khác nhau?" → Trả lời: dùng env vars + pydantic-settings.
"""

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    app_name: str = "AI Operations Automation Platform"
    debug: bool = True
    host: str = "0.0.0.0"
    port: int = 8000

    # LLM config — mock mode by default (no API key needed)
    llm_mode: str = "mock"  # "mock" or "openai"
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"

    # Database
    database_url: str = "sqlite:///./audit.db"

    # Webhook config
    webhook_url: str = ""
    webhook_secret: str = ""

    # Circuit breaker
    circuit_breaker_threshold: int = 3
    circuit_breaker_timeout: int = 30

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


settings = Settings()
