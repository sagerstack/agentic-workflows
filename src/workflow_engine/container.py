from typing import Type, Dict, Any, Callable
from enum import Enum

from .application.services import WorkflowParser, FileSystem, AgentFactory
from .infrastructure.parsers.yaml_parser import YamlParser
from .infrastructure.file_system.file_system_adapter import FileSystemAdapter
from .infrastructure.agents.agent_factory_adapter import AgentFactoryAdapter
from .application.use_cases.execute_workflow import ExecuteWorkflowUseCase
from .domain.services.variable_substitution_service import VariableSubstitutionService
from .domain.services.iteration_management_service import IterationManagementService
from .domain.services.output_validation_service import OutputValidationService
from .domain.services.file_processing_service import FileProcessingService
from .domain.services.metrics_service import MetricsService
from .domain.services.timeout_management_service import TimeoutManagementService
from .domain.services.conversation_markdown_service import ConversationMarkdownService
from .domain.services.enhanced_logging_service import EnhancedLoggingService
from .domain.services.template_service import TemplateService


class Scope(Enum):
    SINGLETON = "singleton"
    TRANSIENT = "transient"


class Container:
    """A simple Dependency Injection Container."""

    def __init__(self):
        self._registry: Dict[Type, Dict[str, Any]] = {}
        self._singletons: Dict[Type, Any] = {}
        self._register_dependencies()

    def _register_dependencies(self) -> None:
        """Registers all application dependencies."""
        self.register(WorkflowParser, YamlParser)
        self.register(FileSystem, FileSystemAdapter)
        # Agent factory with enhanced logging service injection
        self.register(
            AgentFactory,
            lambda: AgentFactoryAdapter(enhanced_logging_service=self.resolve(EnhancedLoggingService))
        )
        # Variable substitution service with enhanced logging injection (Phase 4)
        self.register(
            VariableSubstitutionService,
            lambda: VariableSubstitutionService(enhanced_logging_service=self.resolve(EnhancedLoggingService))
        )
        self.register(IterationManagementService, IterationManagementService) # Domain service
        self.register(OutputValidationService, OutputValidationService) # Domain service
        self.register(FileProcessingService, FileProcessingService) # Domain service
        self.register(MetricsService, MetricsService, scope="singleton") # Domain service
        self.register(TimeoutManagementService, TimeoutManagementService) # Domain service
        self.register(ConversationMarkdownService, ConversationMarkdownService) # Domain service
        self.register(EnhancedLoggingService, EnhancedLoggingService, scope="singleton") # Enhanced logging service
        self.register(TemplateService, TemplateService) # Template service

        # Register Use Cases
        # ExecuteWorkflowUseCase requires all domain services
        self.register(
            ExecuteWorkflowUseCase,
            lambda: ExecuteWorkflowUseCase(
                workflow_parser=self.resolve(WorkflowParser),
                agent_factory=self.resolve(AgentFactory),
                file_system=self.resolve(FileSystem),
                variable_substitution_service=self.resolve(VariableSubstitutionService),
                iteration_management_service=self.resolve(IterationManagementService),
                output_validation_service=self.resolve(OutputValidationService),
                file_processing_service=self.resolve(FileProcessingService),
                metrics_service=self.resolve(MetricsService),
                timeout_management_service=self.resolve(TimeoutManagementService),
                conversation_markdown_service=self.resolve(ConversationMarkdownService),
                enhanced_logging_service=self.resolve(EnhancedLoggingService),
                template_service=self.resolve(TemplateService)
            )
        )

    def register(self, interface: Type, implementation: Type | Callable[..., Any], scope: str = "transient") -> None:
        """
        Registers an interface with its implementation and scope.

        Args:
            interface: The abstract base class or interface.
            implementation: The concrete class or a callable (factory function) implementing the interface.
            scope: The lifecycle scope ("singleton" or "transient").

        Raises:
            ValueError: If an invalid scope is provided.
        """
        if scope not in [s.value for s in Scope]:
            raise ValueError(f"Invalid scope: {scope}")
        
        self._registry[interface] = {
            "implementation": implementation,
            "scope": Scope(scope)
        }

    def resolve(self, interface: Type) -> Any:
        """
        Resolves an instance of the registered interface.

        Args:
            interface: The interface to resolve.

        Returns:
            An instance of the registered implementation.

        Raises:
            ValueError: If the service is not registered.
        """
        if interface not in self._registry:
            raise ValueError(f"Service {interface.__name__} not registered")

        registration = self._registry[interface]
        implementation = registration["implementation"]
        scope = registration["scope"]

        if scope == Scope.SINGLETON:
            if interface not in self._singletons:
                # If implementation is a callable, call it to get the instance
                self._singletons[interface] = implementation() if callable(implementation) else implementation()
            return self._singletons[interface]
        elif scope == Scope.TRANSIENT:
            # If implementation is a callable, call it to get the instance
            return implementation() if callable(implementation) else implementation()
        else:
            # Should not happen due to scope validation in register
            raise ValueError(f"Unknown scope: {scope}")
