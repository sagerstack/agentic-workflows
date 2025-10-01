from typing import Dict, Type, Any, Optional

from workflow_engine.application.services import Agent, AgentFactory
from workflow_engine.infrastructure.agents.claude_code_agent import ClaudeCodeAgent
from workflow_engine.infrastructure.agents.claude_cli_agent import ClaudeCliAgent
from workflow_engine.infrastructure.agents.gemini_cli_agent import GeminiCliAgent
from workflow_engine.infrastructure.agents.cursor_cli_agent import CursorCliAgent
from workflow_engine.domain.exceptions import WorkflowDomainError
from workflow_engine.domain.services.enhanced_logging_service import EnhancedLoggingService


class AgentFactoryAdapter(AgentFactory):
    """
    Concrete implementation of AgentFactory that creates specific Agent instances.
    """
    def __init__(self, enhanced_logging_service: Optional[EnhancedLoggingService] = None):
        """Initialize the agent factory with optional enhanced logging service.

        Args:
            enhanced_logging_service: Optional enhanced logging service to inject into agents
        """
        self.enhanced_logging_service = enhanced_logging_service
        self._agents: Dict[str, Type[Agent]] = {
            "claude_code": ClaudeCodeAgent,
            "claude_cli": ClaudeCliAgent,
            "gemini_cli": GeminiCliAgent,
            "cursor_cli": CursorCliAgent,
        }

    def create_agent(self, agent_type: str) -> Agent:
        """
        Creates and returns an Agent instance based on the agent_type.

        Args:
            agent_type: The type of agent to create (e.g., "claude_code_agent").

        Returns:
            An instance of a concrete Agent.

        Raises:
            WorkflowDomainError: If the agent_type is not recognized.
        """
        # Handle both string and enum inputs
        agent_type_str = agent_type.value if hasattr(agent_type, 'value') else agent_type
        agent_class = self._agents.get(agent_type_str)
        if not agent_class:
            raise WorkflowDomainError(f"Unknown agent type: {agent_type_str}")

        # Inject enhanced logging service for CLI agents that support it
        if agent_type_str in ["claude_cli", "cursor_cli", "gemini_cli"] and self.enhanced_logging_service:
            return agent_class(enhanced_logging_service=self.enhanced_logging_service)
        else:
            return agent_class()

    async def check_all_agents_health(self) -> Dict[str, bool]:
        """Checks the health of all registered agents."""
        health_status = {}
        for agent_name, agent_class in self._agents.items():
            # Inject enhanced logging service for CLI agents that support it
            if agent_name in ["claude_cli", "cursor_cli", "gemini_cli"] and self.enhanced_logging_service:
                agent_instance = agent_class(enhanced_logging_service=self.enhanced_logging_service)
            else:
                agent_instance = agent_class()
            health_status[agent_name] = await agent_instance.health_check()
        return health_status
