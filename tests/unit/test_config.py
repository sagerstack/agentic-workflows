import pytest
from pydantic_settings import BaseSettings, SettingsConfigDict
from workflow_engine.config import Settings, settings
from pathlib import Path
import os


# Define a simple settings class for testing
class MockSettings(BaseSettings):
    APP_NAME: str = "WorkflowEngine"
    DEBUG_MODE: bool = False
    API_KEY: str
    LOG_LEVEL: str = "INFO"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


class TestConfig:
    def test_settings_load_from_environment_variables(self, monkeypatch):
        """
        Tests that settings are correctly loaded from environment variables.
        """
        monkeypatch.setenv("APP_NAME", "TestApp")
        monkeypatch.setenv("DEBUG_MODE", "True")
        monkeypatch.setenv("API_KEY", "env_api_key")
        monkeypatch.setenv("LOG_LEVEL", "DEBUG")

        settings = MockSettings()

        assert settings.APP_NAME == "TestApp"
        assert settings.DEBUG_MODE is True
        assert settings.API_KEY == "env_api_key"
        assert settings.LOG_LEVEL == "DEBUG"

    def test_settings_load_from_env_file(self, tmp_path, monkeypatch):
        """
        Tests that settings are correctly loaded from a .env file.
        """
        # Create a dummy .env file
        env_file_content = """
APP_NAME=FileApp
DEBUG_MODE=False
API_KEY=file_api_key
LOG_LEVEL=WARNING
        """
        env_file = tmp_path / ".env"
        env_file.write_text(env_file_content)

        # Ensure environment variables don't interfere
        monkeypatch.delenv("APP_NAME", raising=False)
        monkeypatch.delenv("DEBUG_MODE", raising=False)
        monkeypatch.delenv("API_KEY", raising=False)
        monkeypatch.delenv("LOG_LEVEL", raising=False)

        # Load settings from the dummy .env file
        settings = MockSettings(_env_file=str(env_file))

        assert settings.APP_NAME == "FileApp"
        assert settings.DEBUG_MODE is False
        assert settings.API_KEY == "file_api_key"
        assert settings.LOG_LEVEL == "WARNING"

    def test_settings_default_values(self, monkeypatch):
        """
        Tests that default values are used when variables are not set.
        """
        monkeypatch.delenv("APP_NAME", raising=False)
        monkeypatch.delenv("DEBUG_MODE", raising=False)
        monkeypatch.delenv(
            "API_KEY", raising=False
        )  # API_KEY is required, so this will fail if not set elsewhere
        monkeypatch.delenv("LOG_LEVEL", raising=False)

        # For this test, we need to ensure API_KEY is provided, e.g., from a global test .env or mock
        # For now, we'll set a dummy API_KEY to allow default testing
        monkeypatch.setenv("API_KEY", "dummy_key_for_default_test")

        settings = MockSettings()

        assert settings.APP_NAME == "WorkflowEngine"
        assert settings.DEBUG_MODE is False
        assert settings.LOG_LEVEL == "INFO"
        assert settings.API_KEY == "dummy_key_for_default_test"

    def test_settings_priority_env_over_file(self, tmp_path, monkeypatch):
        """
        Tests that environment variables take precedence over .env file values.
        """
        # Create a dummy .env file
        env_file_content = """
APP_NAME=FileApp
API_KEY=file_api_key
        """
        env_file = tmp_path / ".env"
        env_file.write_text(env_file_content)

        monkeypatch.setenv("APP_NAME", "EnvApp")
        monkeypatch.setenv("API_KEY", "env_api_key_priority")

        settings = MockSettings(_env_file=str(env_file))

        assert settings.APP_NAME == "EnvApp"
        assert settings.API_KEY == "env_api_key_priority"

    def test_settings_missing_required_field_raises_error(self, monkeypatch):
        """
        Tests that missing required fields raise a ValidationError.
        """
        monkeypatch.delenv("API_KEY", raising=False)
        monkeypatch.delenv("APP_NAME", raising=False)
        monkeypatch.delenv("DEBUG_MODE", raising=False)
        monkeypatch.delenv("LOG_LEVEL", raising=False)

        with pytest.raises(
            ValueError
        ):  # Pydantic ValidationError is a subclass of ValueError
            MockSettings()


class TestAgentTimeoutConfiguration:
    """Test suite for the new AGENT_COMMAND_TIMEOUT_SECONDS configuration."""

    def test_agent_command_timeout_default_value(self, monkeypatch):
        """Test that AGENT_COMMAND_TIMEOUT_SECONDS has default value of 1800 seconds (30 minutes)."""
        # Clear the environment variable to test default
        monkeypatch.delenv("AGENT_COMMAND_TIMEOUT_SECONDS", raising=False)

        # Ensure other required variables are set
        monkeypatch.setenv("ANTHROPIC_API_KEY", "test_key")

        test_settings = Settings()
        assert test_settings.AGENT_COMMAND_TIMEOUT_SECONDS == 1800

    def test_agent_command_timeout_environment_override(self, monkeypatch):
        """Test that AGENT_COMMAND_TIMEOUT_SECONDS can be overridden via environment variable."""
        monkeypatch.setenv("AGENT_COMMAND_TIMEOUT_SECONDS", "900")
        monkeypatch.setenv("ANTHROPIC_API_KEY", "test_key")

        test_settings = Settings()
        assert test_settings.AGENT_COMMAND_TIMEOUT_SECONDS == 900

    def test_agent_command_timeout_type_validation(self, monkeypatch):
        """Test that AGENT_COMMAND_TIMEOUT_SECONDS validates integer type."""
        monkeypatch.setenv("AGENT_COMMAND_TIMEOUT_SECONDS", "invalid_number")
        monkeypatch.setenv("ANTHROPIC_API_KEY", "test_key")

        with pytest.raises(ValueError):
            Settings()

    def test_agent_command_timeout_positive_validation(self, monkeypatch):
        """Test that AGENT_COMMAND_TIMEOUT_SECONDS must be positive."""
        monkeypatch.setenv("AGENT_COMMAND_TIMEOUT_SECONDS", "-100")
        monkeypatch.setenv("ANTHROPIC_API_KEY", "test_key")

        with pytest.raises(ValueError):
            Settings()

    def test_settings_instance_has_agent_timeout(self):
        """Test that the global settings instance has the agent timeout configuration."""
        # This should fail initially since we haven't implemented it yet
        assert hasattr(settings, "AGENT_COMMAND_TIMEOUT_SECONDS")
        assert isinstance(settings.AGENT_COMMAND_TIMEOUT_SECONDS, int)
        assert settings.AGENT_COMMAND_TIMEOUT_SECONDS > 0
