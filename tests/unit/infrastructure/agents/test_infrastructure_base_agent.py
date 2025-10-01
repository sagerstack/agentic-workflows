import pytest
from abc import ABC, abstractmethod
from unittest.mock import Mock

from workflow_engine.domain.models.step import Step, AgentType
from workflow_engine.application.services import Agent as ApplicationAgentInterface
from workflow_engine.infrastructure.agents.base_agent import BaseAgent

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
class ConcreteInfrastructureAgent(BaseAgent):
    def execute_step(self, step: Step, context: dict) -> dict:
        return {"output": "Concrete Infrastructure Agent Output"}

    def is_available(self) -> bool:
        return True


class TestInfrastructureBaseAgent:
    def test_base_agent_is_abstract(self):
        """
        Ensures that the infrastructure BaseAgent cannot be instantiated directly.
        """
        with pytest.raises(TypeError, match="Can't instantiate abstract class BaseAgent without an implementation for abstract methods 'execute_step', 'is_available'"):
            BaseAgent()

    def test_concrete_infrastructure_agent_implements_base_agent(self, mock_step):
        """
        Ensures a concrete infrastructure agent can be instantiated and its methods can be called.
        """
        agent = ConcreteInfrastructureAgent()
        assert agent.is_available() is True
        output = agent.execute_step(mock_step, {})
        assert output == {"output": "Concrete Infrastructure Agent Output"}

    def test_concrete_infrastructure_agent_implements_application_interface(self):
        """
        Ensures that the concrete infrastructure agent also adheres to the application layer's Agent interface.
        """
        assert isinstance(ConcreteInfrastructureAgent(), ApplicationAgentInterface)

    def test_subclass_missing_execute_step_raises_error(self):
        """
        Ensures that a subclass of BaseAgent missing execute_step raises TypeError.
        """
        class IncompleteSubclass(BaseAgent):
            def is_available(self) -> bool:
                return True

        with pytest.raises(TypeError, match="Can't instantiate abstract class IncompleteSubclass without an implementation for abstract method 'execute_step'"):
            IncompleteSubclass()

    def test_subclass_missing_is_available_raises_error(self):
        """
        Ensures that a subclass of BaseAgent missing is_available raises TypeError.
        """
        class IncompleteSubclass(BaseAgent):
            def execute_step(self, step: Step, context: dict) -> dict:
                return {"output": "Incomplete Subclass Output"}

        with pytest.raises(TypeError, match="Can't instantiate abstract class IncompleteSubclass without an implementation for abstract method 'is_available'"):
            IncompleteSubclass()