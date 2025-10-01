"""
Comprehensive exception hierarchy for workflow execution errors.

This module provides a rich exception system with contextual information,
error recovery strategies, and support for complex execution failure scenarios.
Follows Domain-Driven Design principles with clean separation of concerns.
"""

import traceback
from datetime import datetime, timezone
from enum import Enum, IntEnum
from typing import Dict, Any, List, Optional, Union, TYPE_CHECKING
from dataclasses import dataclass, field, asdict
from abc import ABC, abstractmethod

if TYPE_CHECKING:
    from .models.step import AgentType


class ErrorSeverity(IntEnum):
    """Enumeration of error severity levels, ordered by importance."""

    INFO = 1
    WARNING = 2
    ERROR = 3
    CRITICAL = 4


class ErrorRecoveryStrategy(str, Enum):
    """Enumeration of possible error recovery strategies."""

    RETRY = "retry"
    SKIP = "skip"
    ROLLBACK = "rollback"
    MANUAL_INTERVENTION = "manual_intervention"
    FAILOVER = "failover"
    ABORT = "abort"


class ErrorCategory(str, Enum):
    """Enumeration of error categories for automated handling."""

    TIMEOUT = "timeout"
    VALIDATION = "validation"
    AGENT = "agent"
    SYSTEM = "system"
    NETWORK = "network"
    PERMISSION = "permission"


@dataclass
class ExecutionErrorContext:
    """
    Rich context information for workflow execution errors.

    Provides comprehensive details about the execution state when an error occurred,
    enabling better debugging, monitoring, and recovery strategies.
    """

    execution_id: str
    workflow_name: str
    correlation_id: Optional[str] = None
    current_iteration: Optional[int] = None
    step_id: Optional[str] = None
    step_name: Optional[str] = None
    agent_type: Optional[str] = None
    execution_state: Dict[str, Any] = field(default_factory=dict)
    timing_info: Dict[str, Any] = field(default_factory=dict)
    resource_info: Dict[str, Any] = field(default_factory=dict)
    # Enhanced context fields for Phase 3
    available_variables: Dict[str, Any] = field(default_factory=dict)
    prompt_template: Optional[str] = None
    workflow_state: Dict[str, Any] = field(default_factory=dict)
    execution_phase: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert context to dictionary for serialization."""
        return asdict(self)


class WorkflowDomainError(Exception):
    """Base exception for all domain-layer specific errors."""
    pass


class WorkflowExecutionError(WorkflowDomainError):
    """
    Base class for all workflow execution errors with rich context and recovery information.

    Provides comprehensive error context, severity levels, recovery strategies,
    and detailed technical information to support debugging and error recovery.
    """

    def __init__(
        self,
        message: str,
        context: ExecutionErrorContext,
        severity: ErrorSeverity = ErrorSeverity.ERROR,
        recovery_strategies: Optional[List[ErrorRecoveryStrategy]] = None,
        error_code: Optional[str] = None,
        recovery_suggestions: Optional[List[str]] = None,
        technical_details: Optional[Dict[str, Any]] = None,
        user_message: Optional[str] = None,
        cause: Optional[Exception] = None
    ) -> None:
        super().__init__(message)
        self.context = context
        self.severity = severity
        self.recovery_strategies = recovery_strategies or []
        self.error_code = error_code
        self.recovery_suggestions = recovery_suggestions or []
        self.technical_details = technical_details or {}
        self.user_message = user_message
        self.cause = cause
        self.occurred_at = datetime.now(timezone.utc)
        # Capture stack trace at time of creation
        self.captured_stack_trace = self._capture_stack_trace()

    def get_detailed_message(self) -> str:
        """
        Get a detailed error message with full context.

        Returns:
            Comprehensive error message including context details
        """
        details = [f"Error: {str(self)}"]

        if self.error_code:
            details.append(f"Code: {self.error_code}")

        details.append(f"Severity: {self.severity.name}")
        details.append(f"Execution ID: {self.context.execution_id}")
        details.append(f"Workflow: {self.context.workflow_name}")

        if self.context.correlation_id:
            details.append(f"Correlation ID: {self.context.correlation_id}")

        if self.context.current_iteration is not None:
            details.append(f"iteration {self.context.current_iteration}")

        if self.context.step_id:
            details.append(f"step {self.context.step_id}")

        if self.recovery_strategies:
            strategies = ", ".join([s.value for s in self.recovery_strategies])
            details.append(f"Recovery strategies: {strategies}")

        return " | ".join(details)

    def to_dict(self) -> Dict[str, Any]:
        """
        Convert error to dictionary for serialization and logging.

        Returns:
            Dictionary representation of the error
        """
        return {
            "message": str(self),
            "error_code": self.error_code,
            "severity": self.severity.name.lower(),
            "occurred_at": self.occurred_at.isoformat(),
            "context": self.context.to_dict(),
            "recovery_strategies": [s.value for s in self.recovery_strategies],
            "recovery_suggestions": self.recovery_suggestions,
            "technical_details": self.technical_details,
            "user_message": self.user_message,
            "cause": str(self.cause) if self.cause else None
        }

    def is_retryable(self) -> bool:
        """
        Determine if this error represents a retryable condition.

        Returns:
            True if the error condition might be resolved by retrying
        """
        return ErrorRecoveryStrategy.RETRY in self.recovery_strategies

    def _capture_stack_trace(self) -> str:
        """Capture the current stack trace."""
        return traceback.format_exc()

    def to_structured_dict(self) -> Dict[str, Any]:
        """
        Convert error to structured dictionary format with required fields.

        Returns:
            Dictionary with type, message, code, stack_trace fields
        """
        return {
            "type": type(self).__name__,
            "message": str(self),
            "code": self.error_code,
            "stack_trace": getattr(self, 'stack_trace', None) or self.captured_stack_trace,
            "severity": self.severity.name.lower(),
            "occurred_at": self.occurred_at.isoformat(),
            "context": self.context.to_dict(),
            "recovery_strategies": [s.value for s in self.recovery_strategies],
            "category": self.get_error_category().value,
            "is_retryable": self.is_retryable()
        }

    def get_error_category(self) -> ErrorCategory:
        """
        Get the error category for automated handling.

        Returns:
            ErrorCategory enum value
        """
        # Default categorization logic - can be overridden in subclasses
        error_name = type(self).__name__.lower()

        if "timeout" in error_name:
            return ErrorCategory.TIMEOUT
        elif "validation" in error_name:
            return ErrorCategory.VALIDATION
        elif "agent" in error_name:
            return ErrorCategory.AGENT
        elif "network" in error_name or "connection" in error_name:
            return ErrorCategory.NETWORK
        elif "permission" in error_name or "access" in error_name:
            return ErrorCategory.PERMISSION
        else:
            return ErrorCategory.SYSTEM

    def is_timeout_error(self) -> bool:
        """Check if this is a timeout error."""
        return self.get_error_category() == ErrorCategory.TIMEOUT

    def is_validation_error(self) -> bool:
        """Check if this is a validation error."""
        return self.get_error_category() == ErrorCategory.VALIDATION

    def is_agent_error(self) -> bool:
        """Check if this is an agent error."""
        return self.get_error_category() == ErrorCategory.AGENT

    def is_system_error(self) -> bool:
        """Check if this is a system error."""
        return self.get_error_category() == ErrorCategory.SYSTEM


class IterationTimeoutError(WorkflowExecutionError):
    """
    Raised when an iteration times out during execution.

    Provides detailed timing context and iteration-specific recovery strategies.
    """

    def __init__(
        self,
        message: str,
        context: ExecutionErrorContext,
        iteration_number: int,
        elapsed_seconds: float,
        timeout_seconds: int,
        **kwargs: Any
    ) -> None:
        # Set default recovery strategies for timeout errors
        default_strategies = [ErrorRecoveryStrategy.RETRY, ErrorRecoveryStrategy.SKIP]
        recovery_strategies = kwargs.pop('recovery_strategies', default_strategies)

        # Generate default recovery suggestions
        default_suggestions = [
            f"Increase timeout for iteration {iteration_number} beyond {timeout_seconds} seconds",
            f"Retry iteration {iteration_number} with optimized parameters",
            f"Skip iteration {iteration_number} and continue with next iteration",
            "Review step complexity and consider breaking into smaller steps"
        ]
        recovery_suggestions = kwargs.pop('recovery_suggestions', default_suggestions)

        # Set default error code
        error_code = kwargs.pop('error_code', "ITER_TIMEOUT_001")

        super().__init__(
            message=message,
            context=context,
            recovery_strategies=recovery_strategies,
            recovery_suggestions=recovery_suggestions,
            error_code=error_code,
            **kwargs
        )

        self.iteration_number = iteration_number
        self.elapsed_seconds = elapsed_seconds
        self.timeout_seconds = timeout_seconds

    def get_error_category(self) -> ErrorCategory:
        """Override to return TIMEOUT category."""
        return ErrorCategory.TIMEOUT


class AgentExecutionError(WorkflowExecutionError):
    """
    Raised when an AI agent fails to execute a step.

    Provides agent-specific context and step execution details.
    """

    def __init__(
        self,
        message: str,
        context: ExecutionErrorContext,
        agent_type: "AgentType",  # Forward reference to avoid circular import
        step_id: str,
        agent_details: Optional[Dict[str, Any]] = None,
        step_context: Optional[Dict[str, Any]] = None,
        exit_code: Optional[int] = None,
        **kwargs: Any
    ) -> None:
        # Set agent-specific recovery strategies
        default_strategies = [ErrorRecoveryStrategy.RETRY, ErrorRecoveryStrategy.FAILOVER]
        recovery_strategies = kwargs.pop('recovery_strategies', default_strategies)

        # Generate agent-specific recovery suggestions
        agent_type_str = agent_type.value if hasattr(agent_type, 'value') else str(agent_type)
        default_suggestions = [
            f"Retry step {step_id} with the same {agent_type_str} agent",
            f"Try executing step {step_id} with a different agent type",
            "Check agent configuration and model parameters",
            "Verify input data format and step dependencies",
            "Review step prompt and ensure it's compatible with the agent"
        ]
        recovery_suggestions = kwargs.pop('recovery_suggestions', default_suggestions)

        # Generate agent-specific error code
        agent_code_map = {
            'claude_code': 'CLAUDE',
            'claude_cli': 'CLAUDE_CLI',
            'gemini_cli': 'GEMINI',
            'cursor_cli': 'CURSOR'
        }
        agent_code = agent_code_map.get(agent_type_str, 'UNKNOWN')
        error_code = kwargs.pop('error_code', f"AGENT_{agent_code}_001")

        super().__init__(
            message=message,
            context=context,
            recovery_strategies=recovery_strategies,
            recovery_suggestions=recovery_suggestions,
            error_code=error_code,
            **kwargs
        )

        self.agent_type = agent_type
        self.step_id = step_id
        self.agent_details = agent_details or {}
        self.step_context = step_context or {}
        self.exit_code = exit_code

    def get_error_category(self) -> ErrorCategory:
        """Override to return AGENT category."""
        return ErrorCategory.AGENT

    def is_retryable(self) -> bool:
        """
        Determine if agent error is retryable based on exit code.

        Returns:
            True if the error appears to be temporary
        """
        if self.exit_code is None:
            return super().is_retryable()

        # Exit code 1 typically indicates permanent failure
        # Exit code 2+ might indicate temporary issues
        return self.exit_code != 1


class FileProcessingError(WorkflowExecutionError):
    """
    Enhanced file processing error with comprehensive file operation context.

    Provides detailed information about file operations, paths, and states.
    """

    def __init__(
        self,
        message: str,
        context: ExecutionErrorContext,
        file_path: str,
        operation: str,
        file_context: Optional[Dict[str, Any]] = None,
        **kwargs: Any
    ) -> None:
        # Set operation-specific recovery strategies
        operation_strategies = {
            'read': [ErrorRecoveryStrategy.RETRY, ErrorRecoveryStrategy.SKIP],
            'write': [ErrorRecoveryStrategy.RETRY, ErrorRecoveryStrategy.ROLLBACK],
            'delete': [ErrorRecoveryStrategy.RETRY, ErrorRecoveryStrategy.MANUAL_INTERVENTION],
            'create': [ErrorRecoveryStrategy.RETRY, ErrorRecoveryStrategy.ROLLBACK]
        }
        default_strategies = operation_strategies.get(operation, [ErrorRecoveryStrategy.RETRY])
        recovery_strategies = kwargs.pop('recovery_strategies', default_strategies)

        # Generate operation-specific recovery suggestions
        operation_suggestions = {
            'read': [
                f"Retry reading file {file_path}",
                "Check file permissions and accessibility",
                "Verify file exists and is not corrupted",
                "Use alternative file source if available"
            ],
            'write': [
                f"Retry writing to file {file_path}",
                "Check disk space and write permissions",
                "Verify directory exists and is writable",
                "Clean up partial writes and retry"
            ],
            'delete': [
                f"Retry deleting file {file_path}",
                "Check file permissions and lock status",
                "Manually remove file if necessary"
            ]
        }
        default_suggestions = operation_suggestions.get(
            operation, [f"Retry {operation} operation on {file_path}"]
        )
        recovery_suggestions = kwargs.pop('recovery_suggestions', default_suggestions)

        # Generate operation-specific error code
        operation_code = operation.upper()
        error_code = kwargs.pop('error_code', f"FILE_{operation_code}_001")

        super().__init__(
            message=message,
            context=context,
            recovery_strategies=recovery_strategies,
            recovery_suggestions=recovery_suggestions,
            error_code=error_code,
            **kwargs
        )

        self.file_path = file_path
        self.operation = operation
        self.file_context = file_context or {}

    def get_error_category(self) -> ErrorCategory:
        """Override to return SYSTEM category for file processing errors."""
        return ErrorCategory.SYSTEM


class VariableSubstitutionError(WorkflowExecutionError):
    """
    Enhanced variable substitution error with template context.

    Provides detailed information about template variables and substitution failures.
    """

    def __init__(
        self,
        message: str,
        context: ExecutionErrorContext,
        template: str,
        missing_variables: Optional[List[str]] = None,
        available_variables: Optional[List[str]] = None,
        template_context: Optional[Dict[str, Any]] = None,
        **kwargs: Any
    ) -> None:
        # Set default recovery strategies
        default_strategies = [ErrorRecoveryStrategy.MANUAL_INTERVENTION, ErrorRecoveryStrategy.SKIP]
        recovery_strategies = kwargs.pop('recovery_strategies', default_strategies)

        # Generate recovery suggestions based on missing variables
        missing_vars = missing_variables or []
        default_suggestions = [
            f"Provide values for missing variables: {', '.join(missing_vars)}",
            "Check variable names and ensure they match step outputs",
            "Review workflow context and previous step results",
            "Verify variable substitution syntax in template"
        ]
        recovery_suggestions = kwargs.pop('recovery_suggestions', default_suggestions)

        # Set default error code
        error_code = kwargs.pop('error_code', "VAR_SUBST_001")

        super().__init__(
            message=message,
            context=context,
            recovery_strategies=recovery_strategies,
            recovery_suggestions=recovery_suggestions,
            error_code=error_code,
            **kwargs
        )

        self.template = template
        self.missing_variables = missing_variables or []
        self.available_variables = available_variables or []
        self.template_context = template_context or {}

    def get_error_category(self) -> ErrorCategory:
        """Override to return VALIDATION category for variable substitution errors."""
        return ErrorCategory.VALIDATION


class RetryableExecutionError(WorkflowExecutionError):
    """
    Base class for errors that support retry logic with exponential backoff.

    Provides retry context and backoff calculation for transient failures.
    """

    def __init__(
        self,
        message: str,
        context: ExecutionErrorContext,
        max_retries: int = 3,
        current_attempt: int = 1,
        backoff_seconds: float = 1.0,
        retry_context: Optional[Dict[str, Any]] = None,
        **kwargs: Any
    ) -> None:
        # Retryable errors are typically warnings unless they've exhausted retries
        default_severity = ErrorSeverity.WARNING if current_attempt < max_retries else ErrorSeverity.ERROR
        severity = kwargs.pop('severity', default_severity)

        # Always include retry strategy
        recovery_strategies = kwargs.get('recovery_strategies', [])
        if ErrorRecoveryStrategy.RETRY not in recovery_strategies:
            recovery_strategies.append(ErrorRecoveryStrategy.RETRY)
            kwargs['recovery_strategies'] = recovery_strategies

        super().__init__(
            message=message,
            context=context,
            severity=severity,
            **kwargs
        )

        self.max_retries = max_retries
        self.current_attempt = current_attempt
        self.backoff_seconds = backoff_seconds
        self.retry_context = retry_context or {}

    def is_retryable(self) -> bool:
        """Retryable errors are always retryable (by definition)."""
        return True

    def should_retry(self) -> bool:
        """
        Determine if another retry attempt should be made.

        Returns:
            True if current attempt is below max retries
        """
        return self.current_attempt < self.max_retries

    def get_next_backoff_seconds(self) -> float:
        """
        Calculate the backoff time for the next retry attempt.

        Returns:
            Backoff time in seconds using exponential backoff
        """
        return float(self.backoff_seconds * (2 ** self.current_attempt))


class NetworkConnectionError(RetryableExecutionError):
    """
    Raised when network connection failures occur.

    Typically retryable with exponential backoff.
    """

    def __init__(
        self,
        message: str,
        context: ExecutionErrorContext,
        host: str,
        port: Optional[int] = None,
        connection_details: Optional[Dict[str, Any]] = None,
        **kwargs: Any
    ) -> None:
        # Network errors get specific recovery suggestions
        default_suggestions = [
            "Check network connectivity and retry",
            f"Verify host {host} is reachable",
            "Check firewall and proxy settings",
            "Wait for network conditions to improve and retry"
        ]
        recovery_suggestions = kwargs.pop('recovery_suggestions', default_suggestions)

        # Set network-specific error code
        error_code = kwargs.pop('error_code', "NET_CONN_001")

        super().__init__(
            message=message,
            context=context,
            recovery_suggestions=recovery_suggestions,
            error_code=error_code,
            **kwargs
        )

        self.host = host
        self.port = port
        self.connection_details = connection_details or {}


class ExternalServiceError(RetryableExecutionError):
    """
    Raised when external service calls fail.

    Retryability depends on HTTP status code and service type.
    """

    def __init__(
        self,
        message: str,
        context: ExecutionErrorContext,
        service_name: str,
        http_status_code: Optional[int] = None,
        service_details: Optional[Dict[str, Any]] = None,
        **kwargs: Any
    ) -> None:
        # Service errors get specific recovery suggestions
        default_suggestions = [
            f"Retry call to {service_name}",
            "Check service status and availability",
            "Verify API credentials and permissions",
            "Review rate limits and quotas"
        ]
        recovery_suggestions = kwargs.pop('recovery_suggestions', default_suggestions)

        # Set service-specific error code
        error_code = kwargs.pop('error_code', f"SVC_{service_name.upper().replace(' ', '_')}_001")

        super().__init__(
            message=message,
            context=context,
            recovery_suggestions=recovery_suggestions,
            error_code=error_code,
            **kwargs
        )

        self.service_name = service_name
        self.http_status_code = http_status_code
        self.service_details = service_details or {}

    def is_retryable(self) -> bool:
        """
        Determine retryability based on HTTP status code.

        Returns:
            True for temporary failure status codes
        """
        if self.http_status_code is None:
            return super().is_retryable()

        # Retryable status codes (temporary failures)
        retryable_codes = {429, 500, 502, 503, 504}
        return self.http_status_code in retryable_codes


class AggregatedExecutionError(WorkflowExecutionError):
    """
    Represents multiple execution errors that occurred together.

    Provides aggregation, categorization, and analysis of multiple failures.
    """

    def __init__(
        self,
        message: str,
        context: ExecutionErrorContext,
        errors: List[WorkflowExecutionError],
        **kwargs: Any
    ) -> None:
        # Determine severity from highest child error severity
        max_severity = max((error.severity for error in errors), default=ErrorSeverity.ERROR)
        severity = kwargs.pop('severity', max_severity)

        # Collect unique recovery strategies from all errors
        all_strategies = set()
        for error in errors:
            all_strategies.update(error.recovery_strategies)
        recovery_strategies = kwargs.pop('recovery_strategies', list(all_strategies))

        # Set aggregated error code
        error_code = kwargs.pop('error_code', "AGG_EXEC_001")

        super().__init__(
            message=message,
            context=context,
            severity=severity,
            recovery_strategies=recovery_strategies,
            error_code=error_code,
            **kwargs
        )

        self.errors = errors

    def get_errors_by_type(self) -> Dict[str, List[WorkflowExecutionError]]:
        """
        Categorize errors by their type.

        Returns:
            Dictionary mapping error type names to lists of errors
        """
        categorized: Dict[str, List[WorkflowExecutionError]] = {}
        for error in self.errors:
            error_type = type(error).__name__
            if error_type not in categorized:
                categorized[error_type] = []
            categorized[error_type].append(error)
        return categorized

    def get_errors_by_severity(self) -> Dict[str, List[WorkflowExecutionError]]:
        """
        Categorize errors by their severity level.

        Returns:
            Dictionary mapping severity names to lists of errors
        """
        categorized: Dict[str, List[WorkflowExecutionError]] = {}
        for error in self.errors:
            severity_name = error.severity.name.lower()
            if severity_name not in categorized:
                categorized[severity_name] = []
            categorized[severity_name].append(error)
        return categorized

    def get_critical_errors(self) -> List[WorkflowExecutionError]:
        """
        Get only the critical errors from the aggregated set.

        Returns:
            List of errors with CRITICAL severity
        """
        return [error for error in self.errors if error.severity == ErrorSeverity.CRITICAL]

    def get_summary_statistics(self) -> Dict[str, Any]:
        """
        Get summary statistics for the aggregated errors.

        Returns:
            Dictionary with error counts and statistics
        """
        severity_counts = {}
        for severity in ErrorSeverity:
            severity_counts[f"{severity.name.lower()}_count"] = sum(
                1 for error in self.errors if error.severity == severity
            )

        return {
            "total_errors": len(self.errors),
            **severity_counts,
            "highest_severity": self.severity.name.lower(),
            "unique_error_types": len(set(type(error).__name__ for error in self.errors)),
            "retryable_errors": sum(1 for error in self.errors if error.is_retryable())
        }


# Phase 3 specific error classes for categorization testing
class TimeoutExecutionError(WorkflowExecutionError):
    """Specific timeout execution error for testing categorization."""

    def __init__(self, message: str, context: ExecutionErrorContext, **kwargs: Any) -> None:
        # Set default recovery strategies for timeout errors
        default_strategies = [ErrorRecoveryStrategy.RETRY, ErrorRecoveryStrategy.SKIP]
        recovery_strategies = kwargs.pop('recovery_strategies', default_strategies)

        super().__init__(
            message=message,
            context=context,
            recovery_strategies=recovery_strategies,
            **kwargs
        )

    def get_error_category(self) -> ErrorCategory:
        """Override to return TIMEOUT category."""
        return ErrorCategory.TIMEOUT


class ValidationExecutionError(WorkflowExecutionError):
    """Specific validation execution error for testing categorization."""

    def get_error_category(self) -> ErrorCategory:
        """Override to return VALIDATION category."""
        return ErrorCategory.VALIDATION


class SystemExecutionError(WorkflowExecutionError):
    """Specific system execution error for testing categorization."""

    def get_error_category(self) -> ErrorCategory:
        """Override to return SYSTEM category."""
        return ErrorCategory.SYSTEM


# Legacy exception classes (maintained for backward compatibility)
class InvalidStepError(WorkflowDomainError):
    """Raised when a workflow step is invalid or misconfigured."""
    pass


class ExecutionStateError(WorkflowDomainError):
    """Raised when a workflow execution state transition is invalid."""
    pass


class StepExecutionError(WorkflowDomainError):
    """Raised when a step execution fails or cannot be completed."""
    pass


class ExecutionTimeoutError(WorkflowDomainError):
    """Raised when a workflow execution exceeds the maximum allowed duration."""
    pass


class TimeoutError(WorkflowDomainError):
    """Base exception for all timeout-related errors."""
    pass


class StepTimeoutError(TimeoutError):
    """Raised when a step execution exceeds its timeout duration."""
    pass


class WorkflowTimeoutError(TimeoutError):
    """Raised when a workflow execution exceeds its timeout duration."""
    pass


class FileValidationError(WorkflowDomainError):
    """Raised when file validation fails."""
    pass
