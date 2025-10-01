from abc import ABC, abstractmethod
from typing import Any, Dict, Tuple, List

from workflow_engine.domain.models import Workflow, Step, AgentType


class WorkflowParser(ABC):
    """Interface for parsing a workflow definition file."""

    @abstractmethod
    def parse(self, file_path: str) -> Workflow:
        """Parses the file at the given path and returns a Workflow object."""
        pass


class Agent(ABC):
    """Interface for an AI agent that can execute a workflow step."""

    @abstractmethod
    def execute_step(self, step: Step, context: Dict[str, Any]) -> Dict[str, Any]:
        """Executes a single step of a workflow and returns the output."""
        pass

    @abstractmethod
    def is_available(self) -> bool:
        """Checks if the agent is available and properly configured.

        Returns:
            True if the agent is available, False otherwise.
        """
        pass


class AgentFactory(ABC):
    """Interface for a factory that creates agent instances."""

    @abstractmethod
    def create_agent(self, agent_type: AgentType) -> Agent:
        """Creates an agent instance based on the specified type."""
        pass


import abc
from typing import Protocol, Any, Dict, List

from workflow_engine.domain.models.workflow import Workflow
from workflow_engine.domain.models.step import Step


class WorkflowParser(Protocol):
    @abc.abstractmethod
    def parse(self, workflow_path: str) -> Workflow:
        raise NotImplementedError


class Agent(Protocol):
    @abc.abstractmethod
    async def execute_step(self, step: Step, context: Dict[str, Any]) -> Dict[str, Any]:
        raise NotImplementedError

    @abc.abstractmethod
    async def health_check(self) -> bool:
        raise NotImplementedError


class AgentFactory(Protocol):
    @abc.abstractmethod
    def create_agent(self, agent_type: str) -> Agent:
        raise NotImplementedError


class FileSystem(Protocol):
    @abc.abstractmethod
    def read_file(self, file_path: str) -> str:
        raise NotImplementedError

    @abc.abstractmethod
    def write_file(self, file_path: str, content: str) -> None:
        raise NotImplementedError

    @abc.abstractmethod
    def list_directory(self, path: str, ignore_patterns: List[str] | None = None) -> List[str]:
        raise NotImplementedError

    @abc.abstractmethod
    def file_exists(self, file_path: str) -> bool:
        raise NotImplementedError

    @abc.abstractmethod
    def create_directory(self, directory_path: str) -> None:
        raise NotImplementedError
