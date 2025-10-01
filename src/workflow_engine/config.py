from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import field_validator


class Settings(BaseSettings):
    APP_NAME: str = "WorkflowEngine"
    DEBUG_MODE: bool = False
    ANTHROPIC_API_KEY: str
    LOG_LEVEL: str = "INFO"
    GENERATE_CONVERSATION_MARKDOWN: bool = True
    AGENT_COMMAND_TIMEOUT_SECONDS: int = 3600
    JSON_LOG_PRETTY: bool = False

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @field_validator("AGENT_COMMAND_TIMEOUT_SECONDS")
    @classmethod
    def validate_timeout_positive(cls, v: int) -> int:
        """Validate that the timeout is a positive integer."""
        if v <= 0:
            raise ValueError("AGENT_COMMAND_TIMEOUT_SECONDS must be a positive integer")
        return v


# Create a settings instance that can be imported throughout the application
settings = Settings()
