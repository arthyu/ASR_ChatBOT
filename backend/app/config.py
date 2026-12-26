from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BASE_DIR / ".env", extra="ignore")

    database_url: str
    jwt_secret: str
    access_token_minutes: int = 720
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    ollama_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "llama3.2:3b"

    whisper_model: str = "base"
    whisper_device: str = "cpu"
    whisper_compute_type: str = "int8"

    voices_dir: str = "voices"

    # Short-term memory: how many recent messages are sent to the model.
    context_messages: int = 20
    max_audio_bytes: int = 15 * 1024 * 1024
    max_message_chars: int = 8000

    @field_validator("jwt_secret")
    @classmethod
    def strong_secret(cls, value: str) -> str:
        if len(value) < 32:
            raise ValueError("JWT_SECRET must be at least 32 characters; see .env.example")
        return value

    @property
    def voices_path(self) -> Path:
        return BASE_DIR / self.voices_dir


settings = Settings()
