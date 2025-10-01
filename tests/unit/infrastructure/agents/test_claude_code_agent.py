import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from dotenv import dotenv_values
import os

from workflow_engine.domain.models.step import Step, AgentType
from workflow_engine.infrastructure.agents.claude_code_agent import ClaudeCodeAgent
from workflow_engine.infrastructure.agents.base_agent import BaseAgent

@pytest.fixture
def mock_step():
    return Step(
        id="test_step",
        name="Test Step",
        prompt="Test prompt",
        agent=AgentType.CLAUDE_CODE,
        model="claude-3-opus"
    )

@pytest.fixture
def mock_context():
    return {"some_key": "some_value"}


class TestClaudeCodeAgent:
    def test_claude_code_agent_inherits_from_base_agent(self):
        """
        Ensures ClaudeCodeAgent correctly inherits from BaseAgent.
        """
        agent = ClaudeCodeAgent()
        assert isinstance(agent, BaseAgent)

    @pytest.mark.asyncio
    async def test_execute_step_success(self, mock_step, mock_context):
        """
        Tests successful execution of a step using ClaudeCodeAgent with a real API key.
        Requires ANTHROPIC_API_KEY to be set in the environment.
        """
        # Arrange
        test_env_vars = dotenv_values("tests/.env.test")
        
        with patch.dict(os.environ, test_env_vars):
            agent = ClaudeCodeAgent()
            
            # Act
            result = await agent.execute_step(mock_step, mock_context)
            
            # Assert
            assert result["success"] is True
            assert result["output"] is not None and len(result["output"]) > 0

    # @pytest.mark.asyncio
    # async def test_execute_step_no_response(self, mock_claude_sdk_client, mock_claude_code_options, mock_step, mock_context):
    #     """
    #     Tests execution when Claude returns no content.
    #     """
    #     # Arrange
    #     mock_claude_sdk_client.receive_response.return_value = AsyncMock()
    #     mock_claude_sdk_client.receive_response.return_value.__aiter__.return_value = mock_claude_sdk_client.receive_response.return_value # Make it an async iterator of itself
    #     mock_claude_sdk_client.receive_response.return_value.__anext__.side_effect = [
    #         StopAsyncIteration # Signal end of iteration
    #     ]
    # 
    #     agent = ClaudeCodeAgent()
    # 
    #     with patch.dict(os.environ, {"ANTHROPIC_API_KEY": "test_key"}):
    #         # Act
    #         result = await agent.execute_step(mock_step, mock_context)
    # 
    #         # Assert
    #         assert result["output"] == ""
    #         assert result["success"] is True # No response is not necessarily a failure from agent perspective

    # @pytest.mark.asyncio
    # async def test_execute_step_exception_handling(self, mock_claude_sdk_client, mock_claude_code_options, mock_step, mock_context):
    #     """
    #     Tests exception handling during step execution.
    #     """
    #     # Arrange
    #     mock_claude_sdk_client.query.side_effect = Exception("Claude API Error")
    #     
    #     agent = ClaudeCodeAgent()
    #     
    #     with patch.dict(os.environ, {"ANTHROPIC_API_KEY": "test_key"}):
    #         # Act
    #         result = await agent.execute_step(mock_step, mock_context)
    #         
    #         # Assert
    #         assert result["success"] is False
    #         assert "Claude API Error" in result["error"]

    def test_is_available_true(self):
        """
        Tests is_available when ANTHROPIC_API_KEY is set (from .env.test).
        """
        test_env_vars = dotenv_values("tests/.env.test")
        with patch.dict(os.environ, test_env_vars):
            agent = ClaudeCodeAgent()
            assert agent.is_available() is True

    def test_is_available_false_no_api_key(self):
        """
        Tests is_available when ANTHROPIC_API_KEY is not set.
        """
        with patch.dict(os.environ, {}, clear=True):
            agent = ClaudeCodeAgent()
            assert agent.is_available() is False