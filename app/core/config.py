"""Configuration settings for Fluid AI Autonomous Agent."""

import os
from typing import Optional
from dotenv import load_dotenv
from pydantic_settings import BaseSettings, SettingsConfigDict

# Load environment variables from .env file
load_dotenv(override=True)



class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env file."""

    APP_NAME: str = "Fluid AI Autonomous Agent"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = True
    HOST: str = "0.0.0.0"
    PORT: int = 8000

    # Gemini LLM Settings
    GEMINI_API_KEY: Optional[str] = None
    GEMINI_MODEL: str = "gemini-2.5-flash"

    # Document Generation Settings
    OUTPUT_DIR: str = "app/generated_docs"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

    def get_api_key(self) -> str:
        """Retrieve the Gemini API key, falling back to os.environ if needed."""
        key = self.GEMINI_API_KEY or os.environ.get("GEMINI_API_KEY", "")
        return key


settings = Settings()
