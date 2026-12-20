from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "LocalAI Document Assistant"
    ollama_base_url: str = "http://localhost:11434"
    chat_model: str = "qwen3.5:9b"
    embedding_model: str = "nomic-embed-text"
    reranker_enabled: bool = False
    database_url: str

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )


settings = Settings()
