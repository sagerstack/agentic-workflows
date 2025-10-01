import pytest
from unittest.mock import AsyncMock, MagicMock, patch
import os
import asyncio
from pathlib import Path

from workflow_engine.domain.models.step import Step, AgentType
from workflow_engine.infrastructure.agents.gemini_cli_agent import GeminiCliAgent
from workflow_engine.infrastructure.agents.base_agent import BaseAgent

@pytest.fixture
def mock_step():
    return Step(
        id="test_step",
        name="Test Step",
        prompt="Test prompt",
        agent=AgentType.GEMINI_CLI,
        model="gemini-pro"
    )

@pytest.fixture
def mock_context():
    return {"some_key": "some_value"}

# Mock for subprocess.Process
class MockProcess:
    def __init__(self, stdout_data=b"", stderr_data=b"", returncode=0):
        self.stdout_data = stdout_data
        self.stderr_data = stderr_data
        self.returncode = returncode
        self.stdout = AsyncMock()
        self.stderr = AsyncMock()
        self.stdout.read = AsyncMock(return_value=self.stdout_data)
        self.stderr.read = AsyncMock(return_value=self.stderr_data)

    async def communicate(self):
        return self.stdout_data, self.stderr_data

    async def wait(self):
        return self.returncode


class TestGeminiCliAgent:
    def test_gemini_cli_agent_inherits_from_base_agent(self):
        """
        Ensures GeminiCliAgent correctly inherits from BaseAgent.
        """
        agent = GeminiCliAgent()
        assert isinstance(agent, BaseAgent)

    @pytest.mark.asyncio
    async def test_execute_step_success(self, mock_step, mock_context):
        """
        Tests successful execution of a step using GeminiCliAgent.
        """
        # Arrange
        mock_process = MockProcess(stdout_data=b"Gemini output", returncode=0)
        with patch('asyncio.create_subprocess_exec', new=AsyncMock(return_value=mock_process)) as mock_subprocess_exec:
            agent = GeminiCliAgent()
            
            # Act
            result = await agent.execute_step(mock_step, mock_context)
            
            # Assert
            # Note: Agent will use the actual path /usr/local/bin/gemini or 'gemini' depending on installation
            call_args = mock_subprocess_exec.call_args
            assert call_args[0][0] in ["/usr/local/bin/gemini", "gemini"]  # First arg is the command
            assert call_args[0][1] == "--model"
            assert call_args[0][2] == mock_step.model
            assert call_args[0][3] == mock_step.prompt
            assert call_args[1]["stdout"] == asyncio.subprocess.PIPE
            assert call_args[1]["stderr"] == asyncio.subprocess.PIPE
            assert result["success"] is True
            # The output validator returns a string, but we need to check if it's the right content
            assert "Gemini output" in str(result["output"])
            assert result["error"] is None

    @pytest.mark.asyncio
    async def test_execute_step_failure_non_zero_exit_code(self, mock_step, mock_context):
        """
        Tests execution failure of a step using GeminiCliAgent with non-zero exit code.
        """
        # Arrange
        mock_process = MockProcess(stderr_data=b"Gemini CLI error", returncode=1)
        with patch('asyncio.create_subprocess_exec', new=AsyncMock(return_value=mock_process)):
            agent = GeminiCliAgent()

            # Act & Assert
            with pytest.raises(Exception):  # Should raise AgentExecutionError
                await agent.execute_step(mock_step, mock_context)

    @pytest.mark.asyncio
    async def test_execute_step_api_error_with_zero_exit_code(self, mock_step, mock_context):
        """
        Tests execution failure when API returns error in stderr but exit code is 0.
        """
        # Arrange
        api_error = "Error when talking to Gemini API Full report available at: /tmp/error.json"
        mock_process = MockProcess(stderr_data=api_error.encode(), returncode=0)
        with patch('asyncio.create_subprocess_exec', new=AsyncMock(return_value=mock_process)):
            agent = GeminiCliAgent()

            # Act & Assert
            with pytest.raises(Exception):  # Should raise AgentExecutionError due to API error
                await agent.execute_step(mock_step, mock_context)

    @pytest.mark.asyncio
    async def test_execute_step_empty_output_with_zero_exit_code(self, mock_step, mock_context):
        """
        Tests execution failure when stdout is empty even with exit code 0.
        """
        # Arrange
        mock_process = MockProcess(stdout_data=b"", stderr_data=b"", returncode=0)
        with patch('asyncio.create_subprocess_exec', new=AsyncMock(return_value=mock_process)):
            agent = GeminiCliAgent()

            # Act & Assert
            with pytest.raises(Exception):  # Should raise AgentExecutionError due to empty output
                await agent.execute_step(mock_step, mock_context)

    @pytest.mark.asyncio
    async def test_execute_step_timeout(self, mock_step, mock_context):
        """
        Tests timeout handling during step execution.
        """
        # Arrange
        mock_process = AsyncMock()
        mock_process.communicate.side_effect = asyncio.TimeoutError
        mock_process.kill = AsyncMock()
        mock_process.wait = AsyncMock()
        with patch('asyncio.create_subprocess_exec', new=AsyncMock(return_value=mock_process)):
            agent = GeminiCliAgent()

            # Act & Assert
            with pytest.raises(Exception):  # Should raise IterationTimeoutError
                await agent.execute_step(mock_step, mock_context)

    @pytest.mark.asyncio
    async def test_build_gemini_command_with_files(self, mock_step, mock_context):
        """
        Tests command building with file references.
        """
        # Arrange
        agent = GeminiCliAgent()
        files = [Path("/path/to/file1.txt"), Path("/path/to/file2.py")]

        # Act
        command = agent._build_gemini_command(mock_step, "Test prompt", files)

        # Assert
        expected_prompt = "Test prompt\n\nReferenced files: @/path/to/file1.txt @/path/to/file2.py"
        # Note: Agent will use actual gemini path or just 'gemini'
        assert command[0] in ["/usr/local/bin/gemini", "gemini"]
        assert command[1:] == ["--model", mock_step.model, expected_prompt]

    @pytest.mark.asyncio
    async def test_build_gemini_command_without_model(self, mock_context):
        """
        Tests command building when default model is used.
        """
        # Arrange
        step_with_default_model = Step(
            id="test_step",
            name="Test Step",
            prompt="Test prompt",
            agent=AgentType.GEMINI_CLI,
            model="default"
        )
        agent = GeminiCliAgent()

        # Act
        command = agent._build_gemini_command(step_with_default_model, "Test prompt", [])

        # Assert
        # Note: Agent will use actual gemini path or just 'gemini'
        assert command[0] in ["/usr/local/bin/gemini", "gemini"]
        assert command[1:] == ["Test prompt"]  # No --model flag when using default

    def test_is_available_true(self):
        """
        Tests is_available when gemini executable is found.
        """
        with patch('shutil.which', return_value="/usr/local/bin/gemini"):
            agent = GeminiCliAgent()
            assert agent.is_available() is True

    def test_is_available_false(self):
        """
        Tests is_available when gemini executable is not found.
        """
        with patch('shutil.which', return_value=None), \
             patch('os.path.isfile', return_value=False), \
             patch('os.access', return_value=False):
            agent = GeminiCliAgent()
            assert agent.is_available() is False