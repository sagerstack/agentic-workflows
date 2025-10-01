from abc import ABC, abstractmethod
from typing import Any, Dict, List
from pathlib import Path

from ...application.services import Agent as ApplicationAgentInterface
from ...domain.models import Step

class BaseAgent(ApplicationAgentInterface, ABC):
    """Abstract base class for all agent implementations in the infrastructure layer.

    This class implements the ApplicationAgentInterface (port) and provides a common
    base for concrete agent adapters (e.g., ClaudeCodeAgent, GeminiCliAgent).
    """

    @abstractmethod
    def execute_step(self, step: Step, context: Dict[str, Any], files: List[Path] = []) -> Dict[str, Any]:
        """Executes a single step of a workflow using the specific agent's capabilities.

        Args:
            step: The Step object containing details for the current step.
            context: A dictionary containing runtime context and previous step outputs.
            files: A list of paths to files relevant to the step.

        Returns:
            A dictionary representing the output of the step execution.
        """
        pass

    @abstractmethod
    async def health_check(self) -> bool:
        """Performs a health check of the agent."""
        pass
