from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = "sqlite:///./claims.db"
    llm_base_url: str = "http://localhost:11434/v1"
    llm_model: str = "llama3.1"
    llm_api_key: str = "not-needed-for-local"
    # Must be true in production (HTTPS). False locally because localhost is plain HTTP.
    cookie_secure: bool = False
    # "text" for reading in a terminal, "json" (one object per line) for a log collector.
    log_format: str = "text"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
