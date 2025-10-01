"""
Unit tests for ClaudeCliAgent implementation.

This module tests the ClaudeCliAgent following the same patterns as the existing
GeminiCliAgent tests, ensuring comprehensive coverage of the CLI interaction patterns.
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch, mock_open
import os
import asyncio
from pathlib import Path
from unittest import mock

from workflow_engine.domain.models.step import Step, AgentType, OutputType, StepOutput
from workflow_engine.domain.exceptions import AgentExecutionError, IterationTimeoutError
from workflow_engine.infrastructure.agents.claude_cli_agent import (
    ClaudeCliAgent,
    DEFAULT_TIMEOUT_SECONDS,
    MAX_FILE_SIZE_BYTES,
    CLAUDE_ERROR_PATTERNS,
    CLAUDE_CLI_PATHS
)
from workflow_engine.config import settings
from workflow_engine.infrastructure.agents.base_agent import BaseAgent


@pytest.fixture
def mock_step():
    """Create a mock Step for testing."""
    return Step(
        id="test_step",
        name="Test Step",
        prompt="Test prompt for Claude",
        agent=AgentType.CLAUDE_CLI,
        model="claude-3-sonnet"
    )


@pytest.fixture
def mock_step_with_files():
    """Create a mock Step that expects file outputs."""
    return Step(
        id="test_step_files",
        name="Test Step with Files",
        prompt="Test prompt for Claude with file outputs",
        agent=AgentType.CLAUDE_CLI,
        model="claude-3-sonnet",
        outputs=[
            StepOutput.file_pattern("output.txt", required=True),
            StepOutput.file_pattern("result.md", required=True)
        ]
    )


@pytest.fixture
def mock_context():
    """Create a mock execution context."""
    return {
        "execution_id": "test-exec-123",
        "workflow_name": "test-workflow",
        "output_directory": "/tmp/test-output"
    }


@pytest.fixture
def mock_files():
    """Create mock file paths for testing."""
    return [
        Path("/tmp/input1.txt"),
        Path("/tmp/input2.md")
    ]


class MockProcess:
    """Mock subprocess process for testing CLI interactions."""

    def __init__(self, stdout_data=b"", stderr_data=b"", returncode=0):
        self.stdout_data = stdout_data
        self.stderr_data = stderr_data
        self.returncode = returncode
        self.killed = False

    async def communicate(self):
        """Mock the communicate method."""
        return self.stdout_data, self.stderr_data

    async def wait(self):
        """Mock the wait method."""
        return self.returncode

    def kill(self):
        """Mock the kill method."""
        self.killed = True


class TestClaudeCliAgent:
    """Test cases for ClaudeCliAgent."""

    def test_claude_cli_agent_inherits_from_base_agent(self):
        """Ensure ClaudeCliAgent correctly inherits from BaseAgent."""
        with patch('shutil.which', return_value='/usr/local/bin/claude'), \
             patch('os.path.isfile', return_value=True), \
             patch('os.access', return_value=True):
            agent = ClaudeCliAgent()
            assert isinstance(agent, BaseAgent)

    def test_initialization_with_claude_in_path(self):
        """Test successful initialization when Claude CLI is in PATH."""
        with patch('shutil.which', return_value='/usr/local/bin/claude'), \
             patch('os.path.isfile', return_value=True), \
             patch('os.access', return_value=True):
            agent = ClaudeCliAgent()
            assert agent._claude_path == '/usr/local/bin/claude'
            assert agent.is_available() is True

    def test_initialization_with_claude_in_common_path(self):
        """Test initialization when Claude CLI is in a common installation path."""
        with patch('shutil.which', return_value=None), \
             patch('os.path.isfile') as mock_isfile, \
             patch('os.access') as mock_access:

            # Mock that the first common path exists and is executable
            def isfile_side_effect(path):
                return path == CLAUDE_CLI_PATHS[0]

            def access_side_effect(path, mode):
                return path == CLAUDE_CLI_PATHS[0] and mode == os.X_OK

            mock_isfile.side_effect = isfile_side_effect
            mock_access.side_effect = access_side_effect

            agent = ClaudeCliAgent()
            assert agent._claude_path == CLAUDE_CLI_PATHS[0]
            assert agent.is_available() is True

    def test_initialization_when_claude_not_found(self):
        """Test initialization when Claude CLI is not found anywhere."""
        with patch('shutil.which', return_value=None), \
             patch('os.path.isfile', return_value=False), \
             patch('os.access', return_value=False):

            agent = ClaudeCliAgent()
            assert agent._claude_path is None
            assert agent.is_available() is False

    @pytest.mark.asyncio
    async def test_execute_step_success(self, mock_step, mock_context):
        """Test successful execution of a step."""
        with patch('shutil.which', return_value='/usr/local/bin/claude'), \
             patch('os.path.isfile', return_value=True), \
             patch('os.access', return_value=True):
            agent = ClaudeCliAgent()

            mock_process = MockProcess(
                stdout_data=b"This is Claude's response to your prompt.",
                returncode=0
            )

            with patch('asyncio.create_subprocess_exec', new=AsyncMock(return_value=mock_process)):
                result = await agent.execute_step(mock_step, mock_context)

                assert result["success"] is True
                assert "Claude's response" in str(result["output"])
                assert result["error"] is None
                assert result["metadata"]["agent_type"] == "claude_cli"
                assert result["metadata"]["model"] == mock_step.model

    @pytest.mark.asyncio
    async def test_execute_step_with_files(self, mock_step, mock_context, mock_files):
        """Test execution with file inputs."""
        with patch('shutil.which', return_value='/usr/local/bin/claude'), \
             patch('os.path.isfile', return_value=True), \
             patch('os.access', return_value=True):
            agent = ClaudeCliAgent()

            # Mock file content
            file_content = "This is test file content"

            mock_process = MockProcess(
                stdout_data=b"Claude processed the files successfully.",
                returncode=0
            )

            with patch('asyncio.create_subprocess_exec', new=AsyncMock(return_value=mock_process)), \
                 patch('pathlib.Path.exists', return_value=True), \
                 patch('pathlib.Path.is_file', return_value=True), \
                 patch('pathlib.Path.stat') as mock_stat, \
                 patch('builtins.open', mock_open(read_data=file_content)):

                # Mock file size to be under the limit
                mock_stat.return_value.st_size = 1024

                result = await agent.execute_step(mock_step, mock_context, mock_files)

                assert result["success"] is True
                assert "processed the files" in str(result["output"])

    @pytest.mark.asyncio
    async def test_execute_step_file_too_large(self, mock_step, mock_context, mock_files):
        """Test execution when input file is too large."""
        with patch('shutil.which', return_value='/usr/local/bin/claude'), \
             patch('os.path.isfile', return_value=True), \
             patch('os.access', return_value=True):
            agent = ClaudeCliAgent()

            mock_process = MockProcess(
                stdout_data=b"Claude response without large file.",
                returncode=0
            )

            with patch('asyncio.create_subprocess_exec', new=AsyncMock(return_value=mock_process)), \
                 patch('pathlib.Path.exists', return_value=True), \
                 patch('pathlib.Path.is_file', return_value=True), \
                 patch('pathlib.Path.stat') as mock_stat:

                # Mock file size to be over the limit
                mock_stat.return_value.st_size = MAX_FILE_SIZE_BYTES + 1

                result = await agent.execute_step(mock_step, mock_context, mock_files)

                assert result["success"] is True
                # File should be skipped due to size

    @pytest.mark.asyncio
    async def test_execute_step_cli_not_available(self, mock_step, mock_context):
        """Test execution when Claude CLI is not available."""
        with patch('shutil.which', return_value=None), \
             patch('os.path.isfile', return_value=False):

            agent = ClaudeCliAgent()

            with pytest.raises(AgentExecutionError) as exc_info:
                await agent.execute_step(mock_step, mock_context)

            assert "Claude CLI not found" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_execute_step_empty_prompt(self, mock_context):
        """Test execution with empty prompt."""
        empty_step = Step(
            id="empty_step",
            name="Empty Step",
            prompt="   ",  # Whitespace-only prompt
            agent=AgentType.CLAUDE_CLI,
            model="claude-3-sonnet"
        )

        with patch('shutil.which', return_value='/usr/local/bin/claude'), \
             patch('os.path.isfile', return_value=True), \
             patch('os.access', return_value=True):
            agent = ClaudeCliAgent()

            with pytest.raises(AgentExecutionError) as exc_info:
                await agent.execute_step(empty_step, mock_context)

            assert "empty or invalid" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_execute_step_timeout(self, mock_step, mock_context):
        """Test execution timeout handling."""
        with patch('shutil.which', return_value='/usr/local/bin/claude'), \
             patch('os.path.isfile', return_value=True), \
             patch('os.access', return_value=True):
            agent = ClaudeCliAgent()

            # Create a process that will timeout
            mock_process = MockProcess()

            async def mock_communicate():
                await asyncio.sleep(2)  # Longer than timeout
                return b"", b""

            mock_process.communicate = mock_communicate

            with patch('asyncio.create_subprocess_exec', new=AsyncMock(return_value=mock_process)), \
                 patch('asyncio.wait_for', side_effect=asyncio.TimeoutError):

                with pytest.raises(IterationTimeoutError):
                    await agent.execute_step(mock_step, mock_context)

    @pytest.mark.asyncio
    async def test_execute_step_api_error_in_stdout(self, mock_step, mock_context):
        """Test handling of API errors returned in stdout."""
        with patch('shutil.which', return_value='/usr/local/bin/claude'), \
             patch('os.path.isfile', return_value=True), \
             patch('os.access', return_value=True):
            agent = ClaudeCliAgent()

            # Mock Claude CLI returning an error in stdout
            mock_process = MockProcess(
                stdout_data=b"Error: insufficient credits to complete request",
                returncode=0  # Claude CLI might return 0 even with API errors
            )

            with patch('asyncio.create_subprocess_exec', new=AsyncMock(return_value=mock_process)):
                with pytest.raises(AgentExecutionError) as exc_info:
                    await agent.execute_step(mock_step, mock_context)

                assert "insufficient credits" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_execute_step_authentication_error(self, mock_step, mock_context):
        """Test handling of authentication errors."""
        with patch('shutil.which', return_value='/usr/local/bin/claude'), \
             patch('os.path.isfile', return_value=True), \
             patch('os.access', return_value=True):
            agent = ClaudeCliAgent()

            mock_process = MockProcess(
                stderr_data=b"Authentication failed: login required",
                returncode=1
            )

            with patch('asyncio.create_subprocess_exec', new=AsyncMock(return_value=mock_process)):
                with pytest.raises(AgentExecutionError) as exc_info:
                    await agent.execute_step(mock_step, mock_context)

                assert "Authentication failed" in str(exc_info.value)

    def test_build_claude_command_basic(self, mock_step):
        """Test building basic Claude CLI command."""
        with patch('shutil.which', return_value='/usr/local/bin/claude'), \
             patch('os.path.isfile', return_value=True), \
             patch('os.access', return_value=True):
            agent = ClaudeCliAgent()

            command = agent._build_claude_command(mock_step, "Test prompt", [])

            expected = [
                '/usr/local/bin/claude',
                '-p',
                '--model', 'claude-3-sonnet',
                'Test prompt'
            ]
            assert command == expected

    def test_build_claude_command_with_files(self, mock_step, mock_files):
        """Test building Claude CLI command with file inputs."""
        with patch('shutil.which', return_value='/usr/local/bin/claude'), \
             patch('os.path.isfile', return_value=True), \
             patch('os.access', return_value=True):
            agent = ClaudeCliAgent()

            file_content = "Test file content"

            with patch('pathlib.Path.exists', return_value=True), \
                 patch('pathlib.Path.is_file', return_value=True), \
                 patch('pathlib.Path.stat') as mock_stat, \
                 patch('builtins.open', mock_open(read_data=file_content)):

                mock_stat.return_value.st_size = 1024

                command = agent._build_claude_command(mock_step, "Test prompt", mock_files)

                assert command[0] == '/usr/local/bin/claude'
                assert '-p' in command
                assert '--model' in command
                assert 'claude-3-sonnet' in command
                # Check that file content is included in the enhanced prompt
                assert "Test file content" in command[-1]
                assert "--- input1.txt ---" in command[-1]

    def test_build_claude_command_empty_prompt_raises(self, mock_step):
        """Test that empty prompt raises ValueError."""
        with patch('shutil.which', return_value='/usr/local/bin/claude'), \
             patch('os.path.isfile', return_value=True), \
             patch('os.access', return_value=True):
            agent = ClaudeCliAgent()

            with pytest.raises(ValueError, match="Prompt cannot be empty"):
                agent._build_claude_command(mock_step, "", [])

    def test_build_claude_command_no_claude_path_raises(self, mock_step):
        """Test that missing Claude path raises ValueError."""
        with patch('shutil.which', return_value=None), \
             patch('os.path.isfile', return_value=False):

            agent = ClaudeCliAgent()

            with pytest.raises(ValueError, match="Claude CLI path not available"):
                agent._build_claude_command(mock_step, "Test prompt", [])

    def test_parse_claude_response_success(self):
        """Test parsing successful Claude response."""
        with patch('shutil.which', return_value='/usr/local/bin/claude'), \
             patch('os.path.isfile', return_value=True), \
             patch('os.access', return_value=True):
            agent = ClaudeCliAgent()

            result = agent._parse_claude_response(
                "This is a successful response",
                "",
                0
            )

            assert result["success"] is True
            assert result["output"] == "This is a successful response"

    def test_parse_claude_response_api_error(self):
        """Test parsing response with API error."""
        with patch('shutil.which', return_value='/usr/local/bin/claude'), \
             patch('os.path.isfile', return_value=True), \
             patch('os.access', return_value=True):
            agent = ClaudeCliAgent()

            result = agent._parse_claude_response(
                "Error: rate limit exceeded",
                "",
                0
            )

            assert result["success"] is False
            assert "rate limit exceeded" in result["error"]
            assert result["error_type"] == "rate_limit"

    def test_parse_claude_response_empty_output(self):
        """Test parsing response with empty output."""
        with patch('shutil.which', return_value='/usr/local/bin/claude'), \
             patch('os.path.isfile', return_value=True), \
             patch('os.access', return_value=True):
            agent = ClaudeCliAgent()

            result = agent._parse_claude_response("", "", 0)

            assert result["success"] is False
            assert "empty output" in result["error"]

    def test_classify_error_type(self):
        """Test error type classification."""
        with patch('shutil.which', return_value='/usr/local/bin/claude'), \
             patch('os.path.isfile', return_value=True), \
             patch('os.access', return_value=True):
            agent = ClaudeCliAgent()

            assert agent._classify_error_type("credit balance is too low") == "insufficient_credits"
            assert agent._classify_error_type("rate limit exceeded") == "rate_limit"
            assert agent._classify_error_type("unauthorized access") == "authentication"
            assert agent._classify_error_type("quota exceeded") == "quota_exceeded"
            assert agent._classify_error_type("session expired") == "session_expired"
            assert agent._classify_error_type("unknown error") == "api_error"

    @pytest.mark.asyncio
    async def test_health_check_success(self):
        """Test successful health check."""
        with patch('shutil.which', return_value='/usr/local/bin/claude'), \
             patch('os.path.isfile', return_value=True), \
             patch('os.access', return_value=True):
            agent = ClaudeCliAgent()

            mock_process = MockProcess(
                stdout_data=b"Usage: claude [options] [command] [prompt]\n\nClaude Code - help text",
                returncode=0
            )

            with patch('asyncio.create_subprocess_exec', new=AsyncMock(return_value=mock_process)):
                result = await agent.health_check()
                assert result is True

    @pytest.mark.asyncio
    async def test_health_check_authentication_issue(self):
        """Test health check with authentication issue."""
        with patch('shutil.which', return_value='/usr/local/bin/claude'), \
             patch('os.path.isfile', return_value=True), \
             patch('os.access', return_value=True):
            agent = ClaudeCliAgent()

            mock_process = MockProcess(
                stdout_data=b"Error: not authenticated",
                returncode=0
            )

            with patch('asyncio.create_subprocess_exec', new=AsyncMock(return_value=mock_process)):
                result = await agent.health_check()
                assert result is False

    @pytest.mark.asyncio
    async def test_health_check_not_available(self):
        """Test health check when agent is not available."""
        with patch('shutil.which', return_value=None), \
             patch('os.path.isfile', return_value=False):

            agent = ClaudeCliAgent()
            result = await agent.health_check()
            assert result is False

    def test_get_agent_info(self):
        """Test getting agent information."""
        with patch('shutil.which', return_value='/usr/local/bin/claude'), \
             patch('os.path.isfile', return_value=True), \
             patch('os.access', return_value=True):

            agent = ClaudeCliAgent()

            info = agent.get_agent_info()

            assert info["agent_type"] == "claude_cli"
            assert info["claude_path"] == "/usr/local/bin/claude"
            assert info["available"] is True
            assert info["authentication"] == "claude_code_subscription"
            assert "version" in info

    def test_constants_defined(self):
        """Test that all required constants are properly defined."""
        assert DEFAULT_TIMEOUT_SECONDS == 300
        assert MAX_FILE_SIZE_BYTES == 10 * 1024 * 1024
        assert isinstance(CLAUDE_ERROR_PATTERNS, list)
        assert len(CLAUDE_ERROR_PATTERNS) > 0
        assert isinstance(CLAUDE_CLI_PATHS, list)
        assert len(CLAUDE_CLI_PATHS) > 0

    def test_prepare_subscription_environment(self):
        """Test that subscription environment preparation removes API keys."""
        with patch('shutil.which', return_value='/usr/local/bin/claude'), \
             patch('os.path.isfile', return_value=True), \
             patch('os.access', return_value=True):
            agent = ClaudeCliAgent()

            # Mock environment with API key
            mock_env = {
                'ANTHROPIC_API_KEY': 'test-key',
                'ANTHROPIC_API_URL': 'https://api.anthropic.com',
                'OTHER_VAR': 'keep-this'
            }

            with patch('os.environ.copy', return_value=mock_env):
                result_env = agent._prepare_subscription_environment()

                # API keys should be removed for subscription authentication
                assert 'ANTHROPIC_API_KEY' not in result_env
                assert 'ANTHROPIC_API_URL' not in result_env
                # Other variables should be preserved
                assert result_env['OTHER_VAR'] == 'keep-this'

    @pytest.mark.asyncio
    async def test_execute_step_with_file_outputs_validation(self, mock_step_with_files, mock_context):
        """Test execution with file output validation."""
        with patch('shutil.which', return_value='/usr/local/bin/claude'), \
             patch('os.path.isfile', return_value=True), \
             patch('os.access', return_value=True):
            agent = ClaudeCliAgent()

            mock_process = MockProcess(
                stdout_data=b"Files created successfully",
                returncode=0
            )

            # Mock file validation
            mock_validation_result = MagicMock()
            mock_validation_result.is_valid = True
            mock_validation_result.has_errors = False
            mock_validation_result.has_warnings = False
            mock_validation_result.model_dump.return_value = {"valid": True}

            with patch('asyncio.create_subprocess_exec', new=AsyncMock(return_value=mock_process)), \
                 patch.object(agent, '_validate_file_outputs', return_value=mock_validation_result):

                result = await agent.execute_step(mock_step_with_files, mock_context)

                assert result["success"] is True
                assert result["metadata"]["file_validation_result"] is not None


class TestClaudeCliAgentConfigurableTimeout:
    """Test cases for configurable timeout functionality in ClaudeCliAgent."""

    @pytest.mark.asyncio
    async def test_execute_step_uses_settings_timeout_as_default(self, mock_step, mock_context):
        """Test that execute_step uses settings.AGENT_COMMAND_TIMEOUT_SECONDS as default timeout."""
        with patch('shutil.which', return_value='/usr/local/bin/claude'), \
             patch('os.path.isfile', return_value=True), \
             patch('os.access', return_value=True):
            agent = ClaudeCliAgent()

            # Mock the settings to have a custom timeout
            with patch.object(settings, 'AGENT_COMMAND_TIMEOUT_SECONDS', 900):
                mock_process = MockProcess(
                    stdout_data=b"Claude response",
                    returncode=0
                )

                with patch('asyncio.create_subprocess_exec', new=AsyncMock(return_value=mock_process)) as mock_exec, \
                     patch('asyncio.wait_for', return_value=(b"output", b"")) as mock_wait_for:

                    await agent.execute_step(mock_step, mock_context)

                    # Verify wait_for was called with the configured timeout (900) not the old default (300)
                    mock_wait_for.assert_called_once()
                    args, kwargs = mock_wait_for.call_args
                    assert kwargs['timeout'] == 900

    @pytest.mark.asyncio
    async def test_execute_step_step_timeout_overrides_settings(self, mock_context):
        """Test that step.timeout overrides the settings default."""
        # Create step with specific timeout
        step_with_timeout = Step(
            id="test_step_timeout",
            name="Test Step with Timeout",
            prompt="Test prompt",
            agent=AgentType.CLAUDE_CLI,
            model="claude-3-sonnet",
            timeout=450  # Custom timeout that should override settings
        )

        with patch('shutil.which', return_value='/usr/local/bin/claude'), \
             patch('os.path.isfile', return_value=True), \
             patch('os.access', return_value=True):
            agent = ClaudeCliAgent()

            # Mock the settings to have a different timeout
            with patch.object(settings, 'AGENT_COMMAND_TIMEOUT_SECONDS', 900):
                mock_process = MockProcess(
                    stdout_data=b"Claude response",
                    returncode=0
                )

                with patch('asyncio.create_subprocess_exec', new=AsyncMock(return_value=mock_process)) as mock_exec, \
                     patch('asyncio.wait_for', return_value=(b"output", b"")) as mock_wait_for:

                    await agent.execute_step(step_with_timeout, mock_context)

                    # Verify wait_for was called with step timeout (450) not settings timeout (900)
                    mock_wait_for.assert_called_once()
                    args, kwargs = mock_wait_for.call_args
                    assert kwargs['timeout'] == 450

    @pytest.mark.asyncio
    async def test_execute_step_no_step_timeout_uses_settings(self, mock_context):
        """Test that when step.timeout is default (300), settings timeout is used."""
        # Create step without explicit timeout (will get default 300)
        step_without_timeout = Step(
            id="test_step_no_timeout",
            name="Test Step without Timeout",
            prompt="Test prompt",
            agent=AgentType.CLAUDE_CLI,
            model="claude-3-sonnet"
            # timeout not specified, will default to 300
        )

        with patch('shutil.which', return_value='/usr/local/bin/claude'), \
             patch('os.path.isfile', return_value=True), \
             patch('os.access', return_value=True):
            agent = ClaudeCliAgent()

            # Mock the settings to have a custom timeout
            with patch.object(settings, 'AGENT_COMMAND_TIMEOUT_SECONDS', 750):
                mock_process = MockProcess(
                    stdout_data=b"Claude response",
                    returncode=0
                )

                with patch('asyncio.create_subprocess_exec', new=AsyncMock(return_value=mock_process)) as mock_exec, \
                     patch('asyncio.wait_for', return_value=(b"output", b"")) as mock_wait_for:

                    await agent.execute_step(step_without_timeout, mock_context)

                    # Verify wait_for was called with settings timeout (750)
                    mock_wait_for.assert_called_once()
                    args, kwargs = mock_wait_for.call_args
                    assert kwargs['timeout'] == 750

    def test_constants_still_exist_for_backward_compatibility(self):
        """Test that DEFAULT_TIMEOUT_SECONDS constant still exists for backward compatibility."""
        # This should fail when we implement the new timeout logic
        assert DEFAULT_TIMEOUT_SECONDS == 300  # This will fail once we change the implementation

    @pytest.mark.asyncio
    async def test_enhanced_logging_integration(self, mock_step, mock_context):
        """Test Claude CLI agent integration with enhanced logging service."""
        from workflow_engine.domain.services.enhanced_logging_service import EnhancedLoggingService

        with patch('shutil.which', return_value='/usr/local/bin/claude'), \
             patch('os.path.isfile', return_value=True), \
             patch('os.access', return_value=True):

            # Create enhanced logging service mock
            mock_enhanced_logging = MagicMock(spec=EnhancedLoggingService)

            # Create agent with enhanced logging service
            agent = ClaudeCliAgent(enhanced_logging_service=mock_enhanced_logging)

            mock_process = MockProcess(
                stdout_data=b"Claude response for testing",
                returncode=0
            )

            with patch('asyncio.create_subprocess_exec', new=AsyncMock(return_value=mock_process)):
                result = await agent.execute_step(mock_step, mock_context)

                # Verify enhanced logging service was called for command construction
                mock_enhanced_logging.log_command_construction.assert_called_once()

                # Verify command construction call parameters
                call_args = mock_enhanced_logging.log_command_construction.call_args
                assert call_args[1]['execution_id'] == 'test-exec-123'
                assert call_args[1]['step_id'] == 'test_step'
                assert 'command_details' in call_args[1]

                # Verify command details contain required fields
                command_details = call_args[1]['command_details']
                assert 'agent_type' in command_details
                assert 'command' in command_details
                assert 'timeout_seconds' in command_details
                assert 'environment_parameters' in command_details

                # Verify agent pre-execution logging was called
                mock_enhanced_logging.log_agent_pre_execution.assert_called_once_with(
                    mock_step, mock_context
                )

                # Verify result was successful
                assert result['success'] is True

    @pytest.mark.asyncio
    async def test_enhanced_logging_output_truncation(self, mock_step, mock_context):
        """Test that agent output is properly truncated when using enhanced logging."""
        from workflow_engine.domain.services.enhanced_logging_service import EnhancedLoggingService

        with patch('shutil.which', return_value='/usr/local/bin/claude'), \
             patch('os.path.isfile', return_value=True), \
             patch('os.access', return_value=True):

            # Create enhanced logging service mock
            mock_enhanced_logging = MagicMock(spec=EnhancedLoggingService)
            mock_enhanced_logging._truncate_output_if_needed.return_value = "a" * 500 + " (truncated)"

            # Create agent with enhanced logging service
            agent = ClaudeCliAgent(enhanced_logging_service=mock_enhanced_logging)

            # Create very long output to test truncation
            long_output = "a" * 1000  # 1000 characters
            mock_process = MockProcess(
                stdout_data=long_output.encode(),
                returncode=0
            )

            with patch('asyncio.create_subprocess_exec', new=AsyncMock(return_value=mock_process)):
                result = await agent.execute_step(mock_step, mock_context)

                # Verify truncation method was called
                mock_enhanced_logging._truncate_output_if_needed.assert_called()

                # Verify command construction logging was called
                mock_enhanced_logging.log_command_construction.assert_called_once()

                # Verify result was successful
                assert result['success'] is True

    @pytest.mark.asyncio
    async def test_enhanced_logging_error_handling(self, mock_step, mock_context):
        """Test enhanced logging integration during error scenarios."""
        from workflow_engine.domain.services.enhanced_logging_service import EnhancedLoggingService

        with patch('shutil.which', return_value='/usr/local/bin/claude'), \
             patch('os.path.isfile', return_value=True), \
             patch('os.access', return_value=True):

            # Create enhanced logging service mock
            mock_enhanced_logging = MagicMock(spec=EnhancedLoggingService)

            # Create agent with enhanced logging service
            agent = ClaudeCliAgent(enhanced_logging_service=mock_enhanced_logging)

            # Mock a failed command execution
            mock_process = MockProcess(
                stdout_data=b"credit balance is too low",
                stderr_data=b"Authentication failed",
                returncode=1
            )

            with patch('asyncio.create_subprocess_exec', new=AsyncMock(return_value=mock_process)):
                with pytest.raises(AgentExecutionError):
                    await agent.execute_step(mock_step, mock_context)

                # Verify command construction was still logged even for failed commands
                mock_enhanced_logging.log_command_construction.assert_called_once()

                # Verify pre-execution logging was called
                mock_enhanced_logging.log_agent_pre_execution.assert_called_once()