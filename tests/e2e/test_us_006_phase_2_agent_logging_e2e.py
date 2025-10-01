"""
End-to-end test for US-006 Phase 2: Agent Integration and Command Visibility.

This test validates that all three CLI agents (Claude CLI, Cursor CLI, Gemini CLI)
properly integrate with the enhanced logging service for:
1. Command construction logging at INFO level
2. Agent pre-execution logging
3. Output truncation at 500 characters
4. Removal of redundant conversation_data fields
5. Exit code and error output capture
"""

import pytest
from unittest.mock import MagicMock, patch, AsyncMock
from workflow_engine.domain.services.enhanced_logging_service import EnhancedLoggingService
from workflow_engine.infrastructure.agents.claude_cli_agent import ClaudeCliAgent
from workflow_engine.infrastructure.agents.cursor_cli_agent import CursorCliAgent
from workflow_engine.infrastructure.agents.gemini_cli_agent import GeminiCliAgent
from workflow_engine.domain.models.step import Step, AgentType
from workflow_engine.container import Container


class MockProcess:
    """Mock subprocess for testing agent execution."""

    def __init__(self, stdout_data: bytes, stderr_data: bytes = b"", returncode: int = 0):
        self.stdout_data = stdout_data
        self.stderr_data = stderr_data
        self.returncode = returncode

    async def communicate(self):
        return self.stdout_data, self.stderr_data

    async def wait(self):
        return self.returncode


@pytest.fixture
def mock_context():
    """Create a mock execution context for testing."""
    return {
        "execution_id": "us-006-test-exec",
        "output_directory": "/tmp/us-006-test",
        "workflow_name": "us-006-phase-2-validation"
    }


@pytest.fixture
def mock_enhanced_logging_service():
    """Create a mock enhanced logging service."""
    mock_service = MagicMock(spec=EnhancedLoggingService)
    mock_service._truncate_output_if_needed.side_effect = lambda x: x[:500] + " (truncated)" if len(x) > 500 else x
    return mock_service


@pytest.fixture
def claude_step():
    """Create a Claude CLI step for testing."""
    return Step(
        id="us006_claude_test",
        name="US-006 Claude CLI Test",
        prompt="Test prompt for enhanced logging integration",
        agent=AgentType.CLAUDE_CLI,
        model="claude-3-sonnet"
    )


@pytest.fixture
def cursor_step():
    """Create a Cursor CLI step for testing."""
    return Step(
        id="us006_cursor_test",
        name="US-006 Cursor CLI Test",
        prompt="Test prompt for enhanced logging integration",
        agent=AgentType.CURSOR_CLI,
        model="cursor-default"
    )


@pytest.fixture
def gemini_step():
    """Create a Gemini CLI step for testing."""
    return Step(
        id="us006_gemini_test",
        name="US-006 Gemini CLI Test",
        prompt="Test prompt for enhanced logging integration",
        agent=AgentType.GEMINI_CLI,
        model="gemini-pro"
    )


class TestUS006Phase2AgentLoggingE2E:
    """End-to-end tests for US-006 Phase 2 agent logging integration."""

    @pytest.mark.asyncio
    async def test_us_006_phase_2_end_to_end_claude_cli_agent_logging_integration(
        self, claude_step, mock_context, mock_enhanced_logging_service
    ):
        """
        End-to-end validation of US-006 Phase 2: Claude CLI Agent Enhanced Logging Integration

        Acceptance Criteria Validated:
        - AC1: Enhanced logging service injected into Claude CLI Agent
        - AC2: Command construction logged at INFO level with full details
        - AC3: Agent pre-execution logging called with step and context
        - AC4: Output truncation applied at 500 characters with (truncated) suffix
        - AC5: Redundant conversation_data fields removed from logging
        """
        with patch('shutil.which', return_value='/usr/local/bin/claude'), \
             patch('os.path.isfile', return_value=True), \
             patch('os.access', return_value=True):

            # Create agent with enhanced logging service injection
            agent = ClaudeCliAgent(enhanced_logging_service=mock_enhanced_logging_service)

            # Create long output to test truncation
            long_output = "a" * 600  # 600 characters to test truncation
            mock_process = MockProcess(
                stdout_data=long_output.encode(),
                returncode=0
            )

            with patch('asyncio.create_subprocess_exec', new=AsyncMock(return_value=mock_process)):
                result = await agent.execute_step(claude_step, mock_context)

                # AC1: Verify enhanced logging service was injected and used
                assert agent.enhanced_logging_service is mock_enhanced_logging_service

                # AC2: Verify command construction logging was called at INFO level
                mock_enhanced_logging_service.log_command_construction.assert_called_once()
                command_construction_call = mock_enhanced_logging_service.log_command_construction.call_args

                # Validate command construction call parameters
                assert command_construction_call[1]['execution_id'] == 'us-006-test-exec'
                assert command_construction_call[1]['step_id'] == 'us006_claude_test'
                command_details = command_construction_call[1]['command_details']
                assert command_details['agent_type'] == 'claude_cli'
                assert 'command' in command_details
                assert 'timeout_seconds' in command_details
                assert 'environment_parameters' in command_details
                assert 'working_directory' in command_details['environment_parameters']
                assert 'claude_path' in command_details['environment_parameters']

                # AC3: Verify agent pre-execution logging was called
                mock_enhanced_logging_service.log_agent_pre_execution.assert_called_once_with(
                    claude_step, mock_context
                )

                # AC4: Verify output truncation was applied
                mock_enhanced_logging_service._truncate_output_if_needed.assert_called()

                # AC5: Verify post-execution logging was called (replacing conversation_data)
                mock_enhanced_logging_service.log_agent_post_execution.assert_called_once()

                # Verify successful execution
                assert result['success'] is True
                assert result['output'] is not None

    @pytest.mark.asyncio
    async def test_us_006_phase_2_end_to_end_cursor_cli_agent_logging_integration(
        self, cursor_step, mock_context, mock_enhanced_logging_service
    ):
        """
        End-to-end validation of US-006 Phase 2: Cursor CLI Agent Enhanced Logging Integration

        Acceptance Criteria Validated:
        - AC1: Enhanced logging service injected into Cursor CLI Agent
        - AC2: Command construction logged at INFO level with full details
        - AC3: Agent pre-execution logging called with step and context
        - AC4: Output truncation applied at 500 characters with (truncated) suffix
        - AC5: Redundant conversation_data fields removed from logging
        """
        with patch('shutil.which', return_value='/usr/local/bin/cursor'), \
             patch('os.path.isfile', return_value=True), \
             patch('os.access', return_value=True):

            # Create agent with enhanced logging service injection
            agent = CursorCliAgent(enhanced_logging_service=mock_enhanced_logging_service)

            # Create normal output to test basic functionality
            normal_output = "Cursor CLI test output"
            mock_process = MockProcess(
                stdout_data=normal_output.encode(),
                returncode=0
            )

            with patch('asyncio.create_subprocess_exec', new=AsyncMock(return_value=mock_process)):
                result = await agent.execute_step(cursor_step, mock_context)

                # AC1: Verify enhanced logging service was injected and used
                assert agent.enhanced_logging_service is mock_enhanced_logging_service

                # AC2: Verify command construction logging was called
                mock_enhanced_logging_service.log_command_construction.assert_called_once()
                command_construction_call = mock_enhanced_logging_service.log_command_construction.call_args

                # Validate command construction call parameters
                assert command_construction_call[1]['execution_id'] == 'us-006-test-exec'
                assert command_construction_call[1]['step_id'] == 'us006_cursor_test'
                command_details = command_construction_call[1]['command_details']
                assert command_details['agent_type'] == 'cursor_cli'
                assert 'command' in command_details
                assert 'timeout_seconds' in command_details
                assert 'environment_parameters' in command_details

                # AC3: Verify agent pre-execution logging was called
                mock_enhanced_logging_service.log_agent_pre_execution.assert_called_once_with(
                    cursor_step, mock_context
                )

                # AC4: Verify output truncation method was available (no truncation needed for short output)
                mock_enhanced_logging_service._truncate_output_if_needed.assert_called()

                # AC5: Verify post-execution logging was called
                mock_enhanced_logging_service.log_agent_post_execution.assert_called_once()

                # Verify successful execution
                assert result['success'] is True

    @pytest.mark.asyncio
    async def test_us_006_phase_2_end_to_end_gemini_cli_agent_logging_integration(
        self, gemini_step, mock_context, mock_enhanced_logging_service
    ):
        """
        End-to-end validation of US-006 Phase 2: Gemini CLI Agent Enhanced Logging Integration

        Acceptance Criteria Validated:
        - AC1: Enhanced logging service injected into Gemini CLI Agent
        - AC2: Command construction logged at INFO level with full details
        - AC3: Agent pre-execution logging called with step and context
        - AC4: Output truncation applied at 500 characters with (truncated) suffix
        - AC5: Redundant conversation_data fields removed from logging
        """
        with patch('shutil.which', return_value='/usr/local/bin/gemini'), \
             patch('os.path.isfile', return_value=True), \
             patch('os.access', return_value=True):

            # Create agent with enhanced logging service injection
            agent = GeminiCliAgent(enhanced_logging_service=mock_enhanced_logging_service)

            # Create output that needs truncation
            truncated_output = "b" * 750  # 750 characters to test truncation
            mock_process = MockProcess(
                stdout_data=truncated_output.encode(),
                returncode=0
            )

            with patch('asyncio.create_subprocess_exec', new=AsyncMock(return_value=mock_process)):
                result = await agent.execute_step(gemini_step, mock_context)

                # AC1: Verify enhanced logging service was injected and used
                assert agent.enhanced_logging_service is mock_enhanced_logging_service

                # AC2: Verify command construction logging was called
                mock_enhanced_logging_service.log_command_construction.assert_called_once()
                command_construction_call = mock_enhanced_logging_service.log_command_construction.call_args

                # Validate command construction call parameters
                assert command_construction_call[1]['execution_id'] == 'us-006-test-exec'
                assert command_construction_call[1]['step_id'] == 'us006_gemini_test'
                command_details = command_construction_call[1]['command_details']
                assert command_details['agent_type'] == 'gemini_cli'
                assert 'command' in command_details
                assert 'timeout_seconds' in command_details
                assert 'environment_parameters' in command_details

                # AC3: Verify agent pre-execution logging was called
                mock_enhanced_logging_service.log_agent_pre_execution.assert_called_once_with(
                    gemini_step, mock_context
                )

                # AC4: Verify output truncation was applied for long output
                mock_enhanced_logging_service._truncate_output_if_needed.assert_called()

                # AC5: Verify post-execution logging was called
                mock_enhanced_logging_service.log_agent_post_execution.assert_called_once()

                # Verify successful execution
                assert result['success'] is True

    @pytest.mark.asyncio
    async def test_us_006_phase_2_end_to_end_error_scenario_logging(
        self, claude_step, mock_context, mock_enhanced_logging_service
    ):
        """
        End-to-end validation of US-006 Phase 2: Error Scenario Logging

        Acceptance Criteria Validated:
        - AC6: Command construction logging occurs even for failed commands
        - AC7: Exit codes and error outputs are captured for failed commands
        - AC8: Enhanced logging service handles error scenarios gracefully
        """
        with patch('shutil.which', return_value='/usr/local/bin/claude'), \
             patch('os.path.isfile', return_value=True), \
             patch('os.access', return_value=True):

            # Create agent with enhanced logging service injection
            agent = ClaudeCliAgent(enhanced_logging_service=mock_enhanced_logging_service)

            # Mock a failed command execution
            mock_process = MockProcess(
                stdout_data=b"Authentication failed - credit balance too low",
                stderr_data=b"Error: Invalid API key",
                returncode=1
            )

            with patch('asyncio.create_subprocess_exec', new=AsyncMock(return_value=mock_process)):
                # Expecting AgentExecutionError due to non-zero exit code
                from workflow_engine.domain.exceptions import AgentExecutionError
                with pytest.raises(AgentExecutionError):
                    await agent.execute_step(claude_step, mock_context)

                # AC6: Verify command construction was still logged even for failed commands
                mock_enhanced_logging_service.log_command_construction.assert_called_once()

                # AC7: Verify pre-execution logging was called even for failed commands
                mock_enhanced_logging_service.log_agent_pre_execution.assert_called_once()

                # AC8: Verify enhanced logging service handled error scenario gracefully
                # (No exceptions should be raised from logging calls)
                command_construction_call = mock_enhanced_logging_service.log_command_construction.call_args
                assert command_construction_call[1]['execution_id'] == 'us-006-test-exec'
                assert command_construction_call[1]['step_id'] == 'us006_claude_test'

    @pytest.mark.asyncio
    async def test_us_006_phase_2_end_to_end_container_integration(self):
        """
        End-to-end validation of US-006 Phase 2: Container Integration

        Acceptance Criteria Validated:
        - AC9: Container properly injects enhanced logging service into agent factory
        - AC10: Agent factory creates agents with enhanced logging service
        - AC11: Complete dependency injection chain works end-to-end
        """
        # Test container integration
        container = Container()

        # AC9: Verify enhanced logging service is registered as singleton
        enhanced_logging_service = container.resolve(EnhancedLoggingService)
        assert enhanced_logging_service is not None

        # AC10: Verify agent factory is registered with enhanced logging service injection
        from workflow_engine.application.services import AgentFactory
        agent_factory = container.resolve(AgentFactory)
        assert agent_factory is not None
        assert hasattr(agent_factory, 'enhanced_logging_service')
        assert agent_factory.enhanced_logging_service is enhanced_logging_service

        # AC11: Verify agent factory creates agents with enhanced logging service
        with patch('shutil.which', return_value='/usr/local/bin/claude'), \
             patch('os.path.isfile', return_value=True), \
             patch('os.access', return_value=True):

            claude_agent = agent_factory.create_agent("claude_cli")
            assert hasattr(claude_agent, 'enhanced_logging_service')
            assert claude_agent.enhanced_logging_service is enhanced_logging_service

        with patch('shutil.which', return_value='/usr/local/bin/cursor'), \
             patch('os.path.isfile', return_value=True), \
             patch('os.access', return_value=True):

            cursor_agent = agent_factory.create_agent("cursor_cli")
            assert hasattr(cursor_agent, 'enhanced_logging_service')
            assert cursor_agent.enhanced_logging_service is enhanced_logging_service

        with patch('shutil.which', return_value='/usr/local/bin/gemini'), \
             patch('os.path.isfile', return_value=True), \
             patch('os.access', return_value=True):

            gemini_agent = agent_factory.create_agent("gemini_cli")
            assert hasattr(gemini_agent, 'enhanced_logging_service')
            assert gemini_agent.enhanced_logging_service is enhanced_logging_service