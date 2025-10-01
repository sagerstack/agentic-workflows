import pytest
from abc import ABC, abstractmethod
from unittest.mock import Mock

from workflow_engine.domain.models.step import Step, AgentType
from workflow_engine.application.services import Agent as ApplicationAgentInterface

# Define a mock Step for testing purposes
@pytest.fixture
def mock_step():
    return Step(
        id="test_step",
        name="Test Step",
        prompt="Test prompt",
        agent=AgentType.GEMINI_CLI,
        model="gemini-pro"
    )

# Define a concrete implementation of BaseAgent for testing
class ConcreteAgent(ApplicationAgentInterface):
    def execute_step(self, step: Step, context: dict) -> dict:
        return {"output": "Concrete Agent Output"}

    def is_available(self) -> bool:
        return True


class TestBaseAgentInterface:
    def test_base_agent_is_abstract(self):
        """
        Ensures that the BaseAgent interface cannot be instantiated directly.
        """
        with pytest.raises(TypeError, match="Can't instantiate abstract class Agent without an implementation for abstract methods 'execute_step', 'is_available'"):
            # Attempt to instantiate the abstract interface directly
            # This will fail if the interface is correctly defined as abstract
            ApplicationAgentInterface()

    def test_concrete_agent_implements_interface(self, mock_step):
        """
        Ensures a concrete agent can be instantiated and its methods can be called.
        """
        agent = ConcreteAgent()
        assert agent.is_available() is True
        output = agent.execute_step(mock_step, {})
        assert output == {"output": "Concrete Agent Output"}

    def test_concrete_agent_missing_execute_step_raises_error(self):
        """
        Ensures that a concrete agent missing execute_step raises TypeError.
        """
        class IncompleteAgent(ApplicationAgentInterface):
            def is_available(self) -> bool:
                return True

        with pytest.raises(TypeError, match="Can't instantiate abstract class IncompleteAgent without an implementation for abstract method 'execute_step'"):
            IncompleteAgent()

    def test_concrete_agent_missing_is_available_raises_error(self):
        """
        Ensures that a concrete agent missing is_available raises TypeError.
        """
        class IncompleteAgent(ApplicationAgentInterface):
            def execute_step(self, step: Step, context: dict) -> dict:
                return {"output": "Incomplete Agent Output"}

        with pytest.raises(TypeError, match="Can't instantiate abstract class IncompleteAgent without an implementation for abstract method 'is_available'"):
            IncompleteAgent()