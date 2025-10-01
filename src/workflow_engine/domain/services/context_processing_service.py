"""
Context Processing Service for US-008 Lightweight File Context System.

This service provides agent-specific context processing capabilities that transform
StepContext configurations into the appropriate format for each agent type.
"""

from abc import ABC, abstractmethod
from typing import Dict, Type

from ..models.step import StepContext, ContextFormat


class ContextProcessor(ABC):
    """Abstract base class for agent-specific context processors."""

    @abstractmethod
    def process_context(self, context: StepContext) -> str:
        """Process context for specific agent type.

        Args:
            context: The StepContext configuration to process

        Returns:
            Formatted context string appropriate for the agent type
        """
        pass


class ClaudeCliContextProcessor(ContextProcessor):
    """Context processor for Claude CLI agent."""

    def process_context(self, context: StepContext) -> str:
        """Process context for Claude CLI agent.

        Args:
            context: The StepContext configuration to process

        Returns:
            Formatted context string for Claude CLI
        """
        if context.format == ContextFormat.TEXT:
            return f"\nAdditional Instructions:\n{context.content}"
        elif context.format == ContextFormat.FILE:
            files = [f"@{f.strip()}" for f in context.content.split(",")]
            return f"\nContext Files: {','.join(files)}"
        else:
            raise ValueError(f"Unsupported context format: {context.format}")


class GeminiCliContextProcessor(ContextProcessor):
    """Context processor for Gemini CLI agent."""

    def process_context(self, context: StepContext) -> str:
        """Process context for Gemini CLI agent.

        Args:
            context: The StepContext configuration to process

        Returns:
            Formatted context string for Gemini CLI
        """
        if context.format == ContextFormat.TEXT:
            return f"\n{context.content}"
        elif context.format == ContextFormat.FILE:
            files = [f"@{f.strip()}" for f in context.content.split(",")]
            return f" {' '.join(files)}"
        else:
            raise ValueError(f"Unsupported context format: {context.format}")


class CursorCliContextProcessor(ContextProcessor):
    """Context processor for Cursor CLI agent."""

    def process_context(self, context: StepContext) -> str:
        """Process context for Cursor CLI agent.

        Args:
            context: The StepContext configuration to process

        Returns:
            Formatted context string for Cursor CLI
        """
        if context.format == ContextFormat.TEXT:
            return f"\n{context.content}"
        elif context.format == ContextFormat.FILE:
            files = [f"@{f.strip()}" for f in context.content.split(",")]
            return f" {' '.join(files)}"
        else:
            raise ValueError(f"Unsupported context format: {context.format}")


class ContextProcessorFactory:
    """Factory for creating agent-specific context processors."""

    _processors: Dict[str, Type[ContextProcessor]] = {
        "claude_cli": ClaudeCliContextProcessor,
        "claude_code": ClaudeCliContextProcessor,  # Fallback to Claude CLI
        "gemini_cli": GeminiCliContextProcessor,
        "cursor_cli": CursorCliContextProcessor,
    }

    @classmethod
    def create_processor(cls, agent_type: str) -> ContextProcessor:
        """Create a context processor for the specified agent type.

        Args:
            agent_type: The agent type to create a processor for

        Returns:
            Context processor instance for the agent type

        Raises:
            ValueError: If the agent type is not supported
        """
        processor_class = cls._processors.get(agent_type)
        if processor_class is None:
            raise ValueError(f"Unsupported agent type: {agent_type}")

        return processor_class()

    @classmethod
    def get_supported_agents(cls) -> list[str]:
        """Get list of supported agent types.

        Returns:
            List of supported agent type strings
        """
        return list(cls._processors.keys())