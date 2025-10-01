"""
Comprehensive unit tests for the CursorCliAgent.

This module tests the Cursor CLI agent implementation including:
- Agent initialization and configuration
- Command building and execution
- Error handling and timeout management
- Health checks and availability detection
- Output parsing and processing
"""

import asyncio
import os
import shutil
import tempfile
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, MagicMock, Mock, patch

import pytest

from workflow_engine.domain.exceptions import AgentExecutionError, IterationTimeoutError
from workflow_engine.domain.models import Step
from workflow_engine.infrastructure.agents.cursor_cli_agent import CursorCliAgent


class TestCursorCliAgent:
    """Test the CursorCliAgent class."""

    @pytest.fixture
    def agent(self):
        """Create a CursorCliAgent instance for testing."""
        with patch.object(CursorCliAgent, '_validate_cursor_installation'):
            agent = CursorCliAgent()
            agent._cursor_path = "/usr/local/bin/cursor"  # Mock path
            return agent

    @pytest.fixture
    def step(self):
        """Create a test Step object."""
        return Step(
            id="test-step-1",
            name="Test analysis step",
            prompt="Analyze this code and provide suggestions",
            model="claude-3-sonnet-20240229",
            timeout=300,
            agent="cursor_cli"
        )

    @pytest.fixture
    def context(self):
        """Create a test context dictionary."""
        return {
            "execution_id": "exec-123",
            "workflow_name": "test-workflow",
            "previous_output": "some previous result"
        }

    @pytest.fixture
    def test_files(self):
        """Create temporary test files."""
        with tempfile.TemporaryDirectory() as temp_dir:
            test_file = Path(temp_dir) / "test.py"
            test_file.write_text("print('Hello, World!')")
            yield [test_file]

    def test_agent_initialization(self):
        """Test agent initialization and path detection."""
        with patch('shutil.which') as mock_which:
            mock_which.return_value = "/usr/bin/cursor"
            agent = CursorCliAgent()
            assert agent._cursor_path == "/usr/bin/cursor"

    def test_agent_initialization_no_cursor_found(self):
        """Test agent initialization when Cursor CLI is not found."""
        with patch('shutil.which') as mock_which, \
             patch('os.path.isfile') as mock_isfile:
            mock_which.return_value = None
            mock_isfile.return_value = False
            agent = CursorCliAgent()
            assert agent._cursor_path is None

    def test_agent_initialization_common_paths(self):
        """Test agent initialization with common installation paths."""
        with patch('shutil.which') as mock_which, \
             patch('os.path.isfile') as mock_isfile, \
             patch('os.access') as mock_access:
            mock_which.return_value = None
            mock_isfile.side_effect = lambda path: path == "/Applications/Cursor.app/Contents/Resources/app/bin/cursor"
            mock_access.return_value = True

            agent = CursorCliAgent()
            assert agent._cursor_path == "/Applications/Cursor.app/Contents/Resources/app/bin/cursor"

    def test_is_available_true(self, agent):
        """Test is_available returns True when Cursor CLI is available."""
        with patch('os.path.isfile') as mock_isfile, \
             patch('os.access') as mock_access:
            mock_isfile.return_value = True
            mock_access.return_value = True
            assert agent.is_available() is True

    def test_is_available_false_no_path(self, agent):
        """Test is_available returns False when no Cursor path is set."""
        agent._cursor_path = None
        assert agent.is_available() is False

    def test_is_available_false_file_not_exists(self, agent):
        """Test is_available returns False when file doesn't exist."""
        with patch('os.path.isfile') as mock_isfile:
            mock_isfile.return_value = False
            assert agent.is_available() is False

    def test_is_available_false_not_executable(self, agent):
        """Test is_available returns False when file is not executable."""
        with patch('os.path.isfile') as mock_isfile, \
             patch('os.access') as mock_access:
            mock_isfile.return_value = True
            mock_access.return_value = False
            assert agent.is_available() is False

    def test_get_agent_info(self, agent):
        """Test get_agent_info returns correct information."""
        with patch.object(agent, 'is_available', return_value=True):
            info = agent.get_agent_info()
            assert info["agent_type"] == "cursor_cli"
            assert info["cursor_path"] == "/usr/local/bin/cursor"
            assert info["available"] is True
            assert info["version"] == "1.0.0"

    @pytest.mark.asyncio
    async def test_health_check_success(self, agent):
        """Test health check succeeds when Cursor CLI responds correctly."""
        with patch.object(agent, 'is_available', return_value=True), \
             patch('asyncio.create_subprocess_exec') as mock_subprocess:

            mock_process = AsyncMock()
            mock_process.communicate.return_value = (b"cursor version 1.0.0", b"")
            mock_process.returncode = 0
            mock_subprocess.return_value = mock_process

            result = await agent.health_check()
            assert result is True

    @pytest.mark.asyncio
    async def test_health_check_failure_not_available(self, agent):
        """Test health check fails when agent is not available."""
        with patch.object(agent, 'is_available', return_value=False):
            result = await agent.health_check()
            assert result is False

    @pytest.mark.asyncio
    async def test_health_check_failure_command_error(self, agent):
        """Test health check fails when command execution fails."""
        with patch.object(agent, 'is_available', return_value=True), \
             patch('asyncio.create_subprocess_exec') as mock_subprocess:

            mock_process = AsyncMock()
            mock_process.communicate.return_value = (b"", b"command not found")
            mock_process.returncode = 1
            mock_subprocess.return_value = mock_process

            result = await agent.health_check()
            assert result is False

    @pytest.mark.asyncio
    async def test_health_check_exception(self, agent):
        """Test health check handles exceptions gracefully."""
        with patch.object(agent, 'is_available', return_value=True), \
             patch('asyncio.create_subprocess_exec', side_effect=Exception("Connection error")):

            result = await agent.health_check()
            assert result is False

    def test_build_cursor_command_basic(self, agent, step):
        """Test building basic Cursor CLI command."""
        command = agent._build_cursor_command(step, "test prompt", [])

        expected = [
            "/usr/local/bin/cursor",
            "--print",
            "--model", "claude-3-sonnet-20240229",
            "agent", "test prompt"
        ]
        assert command == expected

    def test_build_cursor_command_with_files(self, agent, step, test_files):
        """Test building Cursor CLI command with files."""
        command = agent._build_cursor_command(step, "test prompt", test_files)

        assert "/usr/local/bin/cursor" in command
        assert "--print" in command
        assert "agent" in command
        assert "test prompt" in command
        # Note: Current implementation doesn't handle files directly in command

    def test_build_cursor_command_auto_model(self, agent):
        """Test building command when model is auto (should include --model)."""
        step = Step(
            id="test-step-auto-model",
            name="Test step with auto model",
            prompt="Test prompt",
            model="auto",  # This should add --model flag since it's not "default"
            agent="cursor_cli"
        )
        command = agent._build_cursor_command(step, "test prompt", [])

        assert "--model" in command  # auto is a valid model value
        assert "auto" in command
        assert "test prompt" in command
        assert "agent" in command

    def test_build_cursor_command_default_model(self, agent):
        """Test building command when model is 'default'."""
        step = Step(
            id="test-step-default-model",
            name="Test step with default model",
            prompt="Test prompt",
            model="default",
            agent="cursor_cli"
        )
        command = agent._build_cursor_command(step, "test prompt", [])

        assert "--model" not in command  # default model should not add --model flag
        assert "agent" in command

    def test_build_cursor_command_no_timeout(self, agent):
        """Test building command when no timeout is specified."""
        step = Step(
            id="test-step-no-timeout",
            name="Test step without timeout",
            prompt="Test prompt",
            model="claude-3-sonnet",
            agent="cursor_cli",
            timeout=None  # No timeout specified
        )
        command = agent._build_cursor_command(step, "test prompt", [])

        # Timeout is handled at execution level, not in command
        assert "agent" in command
        assert "test prompt" in command

    @pytest.mark.asyncio
    async def test_execute_step_success(self, agent, step, context, test_files):
        """Test successful step execution."""
        with patch.object(agent, 'is_available', return_value=True), \
             patch.object(agent, '_execute_cursor_command') as mock_execute, \
             patch.object(agent.output_validator, 'validate_and_sanitize') as mock_validator:

            mock_execute.return_value = {
                "success": True,
                "output": "Analysis complete",
                "error": None
            }
            mock_validator.return_value = "Analysis complete"

            result = await agent.execute_step(step, context, test_files)

            assert result["success"] is True
            assert result["output"] == "Analysis complete"
            assert result["error"] is None
            assert result["metadata"]["agent_type"] == "cursor_cli"
            assert "execution_time" in result["metadata"]

    @pytest.mark.asyncio
    async def test_execute_step_agent_not_available(self, agent, step, context):
        """Test step execution when agent is not available."""
        with patch.object(agent, 'is_available', return_value=False):

            with pytest.raises(AgentExecutionError) as exc_info:
                await agent.execute_step(step, context)

            assert "not found or not properly configured" in str(exc_info.value)
            assert exc_info.value.agent_type == "cursor_cli"
            assert exc_info.value.step_id == step.id

    @pytest.mark.asyncio
    async def test_execute_step_empty_prompt(self, agent, context):
        """Test step execution with empty prompt."""
        # Create a step with reusable_prompt to avoid validation error,
        # then we'll test the agent's validation logic
        step = Step(
            id="test-step-empty",
            name="Test step with empty prompt",
            reusable_prompt="   ",  # Whitespace-only prompt
            model="test-model",
            agent="cursor_cli"
        )

        with patch.object(agent, 'is_available', return_value=True):
            with pytest.raises(AgentExecutionError) as exc_info:
                await agent.execute_step(step, context)

            assert "empty or invalid" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_execute_step_whitespace_prompt(self, agent, context):
        """Test step execution with whitespace-only prompt."""
        step = Step(
            id="test-step-whitespace",
            name="Test step with whitespace prompt",
            reusable_prompt="   \n\t   ",  # Whitespace-only prompt
            model="test-model",
            agent="cursor_cli"
        )

        with patch.object(agent, 'is_available', return_value=True):
            with pytest.raises(AgentExecutionError) as exc_info:
                await agent.execute_step(step, context)

            assert "empty or invalid" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_execute_step_timeout_error(self, agent, step, context):
        """Test step execution handles timeout errors properly."""
        from workflow_engine.domain.exceptions import ExecutionErrorContext

        error_context = ExecutionErrorContext(
            execution_id=context.get('execution_id', 'test'),
            workflow_name=context.get('workflow_name', 'test'),
            step_id=step.id
        )

        with patch.object(agent, 'is_available', return_value=True), \
             patch.object(agent, '_execute_cursor_command', side_effect=IterationTimeoutError(
                 message="Timeout",
                 context=error_context,
                 iteration_number=1,
                 elapsed_seconds=300.0,
                 timeout_seconds=300
             )):

            with pytest.raises(IterationTimeoutError):
                await agent.execute_step(step, context)

    @pytest.mark.asyncio
    async def test_execute_step_unexpected_error(self, agent, step, context):
        """Test step execution handles unexpected errors properly."""
        with patch.object(agent, 'is_available', return_value=True), \
             patch.object(agent, '_execute_cursor_command', side_effect=ValueError("Unexpected error")):

            with pytest.raises(AgentExecutionError) as exc_info:
                await agent.execute_step(step, context)

            assert "Unexpected error in Cursor CLI execution" in str(exc_info.value)
            assert exc_info.value.error_context["error_type"] == "ValueError"

    @pytest.mark.asyncio
    async def test_execute_cursor_command_success(self, agent):
        """Test successful Cursor CLI command execution."""
        command = ["cursor", "--print", "agent", "test"]

        with patch('asyncio.create_subprocess_exec') as mock_subprocess:
            mock_process = AsyncMock()
            # Simulate streaming JSON output with final result
            streaming_output = '{"type": "progress", "message": "Processing..."}\n{"type": "result", "result": "success"}'
            mock_process.communicate.return_value = (streaming_output.encode(), b"")
            mock_process.returncode = 0
            mock_subprocess.return_value = mock_process

            result = await agent._execute_cursor_command(command, 300)

            assert result["success"] is True
            assert result["output"] == "success"
            assert result["error"] is None

    @pytest.mark.asyncio
    async def test_execute_cursor_command_failure(self, agent):
        """Test Cursor CLI command execution failure."""
        command = ["cursor", "--print", "agent", "test"]

        with patch('asyncio.create_subprocess_exec') as mock_subprocess:
            mock_process = AsyncMock()
            mock_process.communicate.return_value = (b"", b"Command failed")
            mock_process.returncode = 1
            mock_subprocess.return_value = mock_process

            with pytest.raises(AgentExecutionError) as exc_info:
                await agent._execute_cursor_command(command, 300)

            assert "Command failed" in str(exc_info.value)
            assert exc_info.value.agent_details["return_code"] == 1

    @pytest.mark.asyncio
    async def test_execute_cursor_command_timeout(self, agent):
        """Test Cursor CLI command execution timeout."""
        command = ["cursor", "--print", "agent", "test"]

        with patch('asyncio.create_subprocess_exec') as mock_subprocess:
            mock_process = AsyncMock()
            mock_process.communicate.side_effect = asyncio.TimeoutError()
            mock_process.kill = MagicMock()
            mock_process.wait = AsyncMock()
            mock_subprocess.return_value = mock_process

            with pytest.raises(IterationTimeoutError) as exc_info:
                await agent._execute_cursor_command(command, 300)

            assert "timed out after 300 seconds" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_execute_cursor_command_file_not_found(self, agent):
        """Test Cursor CLI command execution when executable not found."""
        command = ["cursor", "--print", "agent", "test"]

        with patch('asyncio.create_subprocess_exec', side_effect=FileNotFoundError()):
            with pytest.raises(AgentExecutionError) as exc_info:
                await agent._execute_cursor_command(command, 300)

            assert "executable not found" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_execute_cursor_command_unexpected_error(self, agent):
        """Test Cursor CLI command execution with unexpected error."""
        command = ["cursor", "--print", "agent", "test"]

        with patch('asyncio.create_subprocess_exec', side_effect=OSError("Permission denied")):
            with pytest.raises(AgentExecutionError) as exc_info:
                await agent._execute_cursor_command(command, 300)

            assert "Failed to execute Cursor CLI command" in str(exc_info.value)

    def test_parse_output_json_code_block(self, agent):
        """Test parsing output with JSON code block."""
        output = '''Here's the result:
```json
{"status": "success", "data": [1, 2, 3]}
```
End of output.'''

        result = agent._parse_output(output)
        assert result == {"status": "success", "data": [1, 2, 3]}

    def test_parse_output_yaml_code_block(self, agent):
        """Test parsing output with YAML code block."""
        output = '''Here's the result:
```yaml
status: success
data:
  - item1
  - item2
```
End of output.'''

        result = agent._parse_output(output)
        assert result == {"status": "success", "data": ["item1", "item2"]}

    def test_parse_output_json_whole(self, agent):
        """Test parsing output as complete JSON."""
        output = '{"status": "complete", "value": 42}'

        result = agent._parse_output(output)
        assert result == {"status": "complete", "value": 42}

    def test_parse_output_yaml_whole(self, agent):
        """Test parsing output as complete YAML - now returns original text."""
        output = '''status: complete
value: 42
items:
  - first
  - second'''

        result = agent._parse_output(output)
        # The agent no longer parses standalone YAML, returns original
        assert result == output

    def test_parse_output_code_blocks(self, agent):
        """Test parsing output with code blocks."""
        output = '''Here's the code:
```python
def hello():
    print("Hello, World!")
```

And here's more:
```bash
echo "Done"
```'''

        result = agent._parse_output(output)
        expected = 'def hello():\n    print("Hello, World!")\necho "Done"'
        assert result == expected

    def test_parse_output_streaming_json_result(self, agent):
        """Test parsing streaming JSON output with result type."""
        output = '''{"type": "progress", "message": "Processing..."}
{"type": "result", "result": "This is the final result"}
{"type": "metadata", "data": "extra info"}'''

        result = agent._parse_output(output)
        assert result == "This is the final result"

    def test_parse_output_streaming_json_no_result(self, agent):
        """Test parsing streaming JSON output without result type."""
        output = '''{"type": "progress", "message": "Processing..."}
{"type": "metadata", "data": "extra info"}'''

        result = agent._parse_output(output)
        assert result == output.strip()

    def test_parse_output_plain_text(self, agent):
        """Test parsing plain text output."""
        output = "This is just plain text output with no special formatting."

        result = agent._parse_output(output)
        assert result == output

    def test_parse_output_invalid_json_code_block(self, agent):
        """Test parsing output with invalid JSON code block falls back gracefully."""
        output = '''Here's the result:
```json
{invalid json}
```
End of output.'''

        with patch.object(agent.logger, 'warning') as mock_warning:
            result = agent._parse_output(output)
            mock_warning.assert_called_once()
            assert result == output.strip()

    def test_parse_output_invalid_yaml_code_block(self, agent):
        """Test parsing output with invalid YAML code block falls back gracefully."""
        output = '''Here's the result:
```yaml
invalid: yaml: content:
  - item1
    - nested
```
End of output.'''

        with patch.object(agent.logger, 'warning') as mock_warning:
            result = agent._parse_output(output)
            mock_warning.assert_called_once()
            assert result == output.strip()

    def test_parse_output_yaml_string_avoidance(self, agent):
        """Test that simple strings aren't parsed as YAML objects."""
        output = "This is just a simple string"

        result = agent._parse_output(output)
        assert result == output

    def test_parse_output_empty_string(self, agent):
        """Test parsing empty output."""
        output = ""

        result = agent._parse_output(output)
        assert result == ""

    def test_parse_output_whitespace_only(self, agent):
        """Test parsing whitespace-only output."""
        output = "   \n\t   "

        result = agent._parse_output(output)
        assert result == ""


class TestCursorCliAgentIntegration:
    """Integration tests for CursorCliAgent."""

    @pytest.fixture
    def agent_with_real_validation(self):
        """Create agent with real validation (for integration tests)."""
        return CursorCliAgent()

    @pytest.mark.asyncio
    async def test_real_cursor_availability(self, agent_with_real_validation):
        """Test real Cursor CLI availability (when installed)."""
        # This test will pass/fail based on actual system configuration
        is_available = agent_with_real_validation.is_available()

        # The test should not fail regardless of Cursor installation status
        assert isinstance(is_available, bool)

        if is_available:
            # If Cursor is available, health check should work
            health_result = await agent_with_real_validation.health_check()
            assert isinstance(health_result, bool)

    def test_agent_info_real(self, agent_with_real_validation):
        """Test getting agent info with real validation."""
        info = agent_with_real_validation.get_agent_info()

        assert info["agent_type"] == "cursor_cli"
        assert "cursor_path" in info
        assert "available" in info
        assert "version" in info
        assert isinstance(info["available"], bool)


class TestCursorCliAgentErrorScenarios:
    """Test error scenarios and edge cases."""

    @pytest.fixture
    def agent(self):
        """Create a CursorCliAgent instance for testing."""
        with patch.object(CursorCliAgent, '_validate_cursor_installation'):
            agent = CursorCliAgent()
            agent._cursor_path = "/usr/local/bin/cursor"
            return agent

    @pytest.fixture
    def step(self):
        """Create a test Step object."""
        return Step(
            id="error-test-step",
            name="Error test step",
            prompt="Test prompt",
            model="test-model",
            timeout=60,
            agent="cursor_cli"
        )

    @pytest.mark.asyncio
    async def test_process_killed_during_execution(self, agent, step):
        """Test behavior when process is killed during execution."""
        context = {"execution_id": "test"}

        with patch.object(agent, 'is_available', return_value=True), \
             patch('asyncio.create_subprocess_exec') as mock_subprocess:

            mock_process = AsyncMock()
            mock_process.communicate.side_effect = asyncio.TimeoutError()
            mock_process.kill = MagicMock()
            mock_process.wait = AsyncMock()
            mock_subprocess.return_value = mock_process

            with pytest.raises(IterationTimeoutError):
                await agent.execute_step(step, context)

            # Verify process was killed
            mock_process.kill.assert_called_once()
            mock_process.wait.assert_called_once()

    @pytest.mark.asyncio
    async def test_large_output_handling(self, agent):
        """Test handling of large output from Cursor CLI."""
        command = ["cursor", "chat", "--prompt", "test"]
        large_output = "x" * 1000000  # 1MB of output

        with patch('asyncio.create_subprocess_exec') as mock_subprocess:
            mock_process = AsyncMock()
            mock_process.communicate.return_value = (large_output.encode(), b"")
            mock_process.returncode = 0
            mock_subprocess.return_value = mock_process

            result = await agent._execute_cursor_command(command, 300)

            assert result["success"] is True
            assert len(str(result["output"])) == len(large_output)

    @pytest.mark.asyncio
    async def test_unicode_output_handling(self, agent):
        """Test handling of Unicode characters in output."""
        command = ["cursor", "chat", "--prompt", "test"]
        unicode_output = "Unicode test: 你好世界 🚀 αβγ"

        with patch('asyncio.create_subprocess_exec') as mock_subprocess:
            mock_process = AsyncMock()
            mock_process.communicate.return_value = (unicode_output.encode('utf-8'), b"")
            mock_process.returncode = 0
            mock_subprocess.return_value = mock_process

            result = await agent._execute_cursor_command(command, 300)

            assert result["success"] is True
            assert result["output"] == unicode_output

    def test_path_expansion_edge_cases(self):
        """Test edge cases in path expansion during initialization."""
        with patch('shutil.which', return_value=None), \
             patch('os.path.isfile') as mock_isfile, \
             patch('os.access') as mock_access, \
             patch('os.path.expanduser') as mock_expanduser:

            # Mock expanduser to test tilde expansion
            mock_expanduser.side_effect = lambda path: path.replace("~", "/home/user")
            mock_isfile.return_value = False
            mock_access.return_value = True

            agent = CursorCliAgent()
            assert agent._cursor_path is None