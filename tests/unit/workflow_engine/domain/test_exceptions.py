"""
Comprehensive unit tests for the workflow execution exception hierarchy.

This module tests the enhanced exception system that provides rich context,
error recovery suggestions, and supports complex execution failure scenarios.
"""

import pytest
from datetime import datetime, timezone
from typing import Dict, Any, List, Optional
from unittest.mock import Mock

from workflow_engine.domain.exceptions import (
    WorkflowDomainError,
    WorkflowExecutionError,
    IterationTimeoutError,
    AgentExecutionError,
    FileProcessingError,
    VariableSubstitutionError,
    ExecutionStateError,
    StepExecutionError,
    ErrorSeverity,
    ErrorRecoveryStrategy,
    ExecutionErrorContext,
    AggregatedExecutionError,
    NetworkConnectionError,
    ExternalServiceError,
    RetryableExecutionError,
)
from workflow_engine.domain.models.step import AgentType


class TestErrorSeverity:
    """Test the ErrorSeverity enumeration."""

    def test_error_severity_levels(self):
        """Test that all expected severity levels are available."""
        assert ErrorSeverity.CRITICAL.value == 4
        assert ErrorSeverity.ERROR.value == 3
        assert ErrorSeverity.WARNING.value == 2
        assert ErrorSeverity.INFO.value == 1

    def test_severity_comparison(self):
        """Test that severity levels can be compared."""
        assert ErrorSeverity.CRITICAL > ErrorSeverity.ERROR
        assert ErrorSeverity.ERROR > ErrorSeverity.WARNING
        assert ErrorSeverity.WARNING > ErrorSeverity.INFO


class TestErrorRecoveryStrategy:
    """Test the ErrorRecoveryStrategy enumeration."""

    def test_recovery_strategies(self):
        """Test that all expected recovery strategies are available."""
        assert ErrorRecoveryStrategy.RETRY.value == "retry"
        assert ErrorRecoveryStrategy.SKIP.value == "skip"
        assert ErrorRecoveryStrategy.ROLLBACK.value == "rollback"
        assert ErrorRecoveryStrategy.MANUAL_INTERVENTION.value == "manual_intervention"
        assert ErrorRecoveryStrategy.FAILOVER.value == "failover"
        assert ErrorRecoveryStrategy.ABORT.value == "abort"


class TestExecutionErrorContext:
    """Test the ExecutionErrorContext dataclass."""

    def test_context_creation_minimal(self):
        """Test creating context with minimal required fields."""
        context = ExecutionErrorContext(
            execution_id="exec-123",
            workflow_name="test-workflow"
        )

        assert context.execution_id == "exec-123"
        assert context.workflow_name == "test-workflow"
        assert context.correlation_id is None
        assert context.current_iteration is None
        assert context.step_id is None
        assert context.execution_state == {}
        assert context.timing_info == {}
        assert context.resource_info == {}

    def test_context_creation_complete(self):
        """Test creating context with all fields."""
        timing_info = {
            "started_at": datetime.now(timezone.utc),
            "elapsed_seconds": 120.5,
            "timeout_seconds": 300
        }

        resource_info = {
            "memory_usage_mb": 256,
            "cpu_usage_percent": 75.0,
            "disk_usage_mb": 100
        }

        execution_state = {
            "current_step": "step-2",
            "completed_steps": ["step-1"],
            "pending_steps": ["step-3", "step-4"]
        }

        context = ExecutionErrorContext(
            execution_id="exec-123",
            workflow_name="test-workflow",
            correlation_id="corr-456",
            current_iteration=2,
            step_id="step-2",
            step_name="Data Processing",
            agent_type="claude_code",
            execution_state=execution_state,
            timing_info=timing_info,
            resource_info=resource_info
        )

        assert context.execution_id == "exec-123"
        assert context.correlation_id == "corr-456"
        assert context.current_iteration == 2
        assert context.step_id == "step-2"
        assert context.step_name == "Data Processing"
        assert context.agent_type == "claude_code"
        assert context.execution_state == execution_state
        assert context.timing_info == timing_info
        assert context.resource_info == resource_info

    def test_context_to_dict(self):
        """Test converting context to dictionary."""
        context = ExecutionErrorContext(
            execution_id="exec-123",
            workflow_name="test-workflow",
            correlation_id="corr-456"
        )

        context_dict = context.to_dict()

        assert context_dict["execution_id"] == "exec-123"
        assert context_dict["workflow_name"] == "test-workflow"
        assert context_dict["correlation_id"] == "corr-456"
        assert "execution_state" in context_dict
        assert "timing_info" in context_dict
        assert "resource_info" in context_dict


class TestWorkflowExecutionError:
    """Test the base WorkflowExecutionError class."""

    def test_creation_minimal(self):
        """Test creating error with minimal required parameters."""
        context = ExecutionErrorContext(
            execution_id="exec-123",
            workflow_name="test-workflow"
        )

        error = WorkflowExecutionError(
            message="Execution failed",
            context=context
        )

        assert str(error) == "Execution failed"
        assert error.context == context
        assert error.severity == ErrorSeverity.ERROR  # Default
        assert error.recovery_strategies == []
        assert error.error_code is None
        assert error.recovery_suggestions == []
        assert error.technical_details == {}
        assert error.user_message is None

    def test_creation_complete(self):
        """Test creating error with all parameters."""
        context = ExecutionErrorContext(
            execution_id="exec-123",
            workflow_name="test-workflow",
            correlation_id="corr-456"
        )

        recovery_strategies = [ErrorRecoveryStrategy.RETRY, ErrorRecoveryStrategy.SKIP]
        recovery_suggestions = [
            "Retry the operation after checking network connectivity",
            "Skip this step and continue with next iteration"
        ]
        technical_details = {
            "exception_type": "ConnectionError",
            "stack_trace": "...",
            "failed_operation": "api_call"
        }

        error = WorkflowExecutionError(
            message="Network connection failed",
            context=context,
            severity=ErrorSeverity.CRITICAL,
            recovery_strategies=recovery_strategies,
            error_code="NET_001",
            recovery_suggestions=recovery_suggestions,
            technical_details=technical_details,
            user_message="Unable to connect to external service. Please check your network connection."
        )

        assert str(error) == "Network connection failed"
        assert error.context == context
        assert error.severity == ErrorSeverity.CRITICAL
        assert error.recovery_strategies == recovery_strategies
        assert error.error_code == "NET_001"
        assert error.recovery_suggestions == recovery_suggestions
        assert error.technical_details == technical_details
        assert error.user_message == "Unable to connect to external service. Please check your network connection."

    def test_get_detailed_message(self):
        """Test getting detailed error message."""
        context = ExecutionErrorContext(
            execution_id="exec-123",
            workflow_name="test-workflow",
            correlation_id="corr-456",
            current_iteration=2,
            step_id="step-2"
        )

        error = WorkflowExecutionError(
            message="Step execution failed",
            context=context,
            error_code="STEP_001"
        )

        detailed_message = error.get_detailed_message()

        assert "Step execution failed" in detailed_message
        assert "exec-123" in detailed_message
        assert "test-workflow" in detailed_message
        assert "corr-456" in detailed_message
        assert "iteration 2" in detailed_message
        assert "step-2" in detailed_message
        assert "STEP_001" in detailed_message

    def test_to_dict(self):
        """Test converting error to dictionary."""
        context = ExecutionErrorContext(
            execution_id="exec-123",
            workflow_name="test-workflow"
        )

        error = WorkflowExecutionError(
            message="Test error",
            context=context,
            severity=ErrorSeverity.WARNING,
            error_code="TEST_001"
        )

        error_dict = error.to_dict()

        assert error_dict["message"] == "Test error"
        assert error_dict["severity"] == "warning"
        assert error_dict["error_code"] == "TEST_001"
        assert "context" in error_dict
        assert error_dict["context"]["execution_id"] == "exec-123"

    def test_is_retryable_default(self):
        """Test that base error is not retryable by default."""
        context = ExecutionErrorContext(
            execution_id="exec-123",
            workflow_name="test-workflow"
        )

        error = WorkflowExecutionError(
            message="Test error",
            context=context
        )

        assert not error.is_retryable()

    def test_inheritance_from_workflow_domain_error(self):
        """Test that WorkflowExecutionError inherits from WorkflowDomainError."""
        context = ExecutionErrorContext(
            execution_id="exec-123",
            workflow_name="test-workflow"
        )

        error = WorkflowExecutionError(
            message="Test error",
            context=context
        )

        assert isinstance(error, WorkflowDomainError)


class TestIterationTimeoutError:
    """Test the IterationTimeoutError class."""

    def test_creation_with_timing_context(self):
        """Test creating iteration timeout error with timing context."""
        started_at = datetime.now(timezone.utc)
        timed_out_at = datetime(2023, 12, 1, 10, 5, 0, tzinfo=timezone.utc)

        timing_info = {
            "started_at": started_at,
            "timed_out_at": timed_out_at,
            "elapsed_seconds": 300.0,
            "timeout_seconds": 300,
            "remaining_seconds": 0
        }

        context = ExecutionErrorContext(
            execution_id="exec-123",
            workflow_name="test-workflow",
            current_iteration=3,
            timing_info=timing_info
        )

        error = IterationTimeoutError(
            message="Iteration 3 timed out after 300 seconds",
            context=context,
            iteration_number=3,
            elapsed_seconds=300.0,
            timeout_seconds=300
        )

        assert str(error) == "Iteration 3 timed out after 300 seconds"
        assert error.iteration_number == 3
        assert error.elapsed_seconds == 300.0
        assert error.timeout_seconds == 300
        assert error.severity == ErrorSeverity.ERROR
        assert ErrorRecoveryStrategy.RETRY in error.recovery_strategies
        assert ErrorRecoveryStrategy.SKIP in error.recovery_strategies
        assert isinstance(error, WorkflowExecutionError)

    def test_default_recovery_suggestions(self):
        """Test that iteration timeout error has appropriate recovery suggestions."""
        context = ExecutionErrorContext(
            execution_id="exec-123",
            workflow_name="test-workflow",
            current_iteration=2
        )

        error = IterationTimeoutError(
            message="Timeout occurred",
            context=context,
            iteration_number=2,
            elapsed_seconds=600.0,
            timeout_seconds=500
        )

        suggestions = error.recovery_suggestions
        assert len(suggestions) > 0
        assert any("increase timeout" in suggestion.lower() for suggestion in suggestions)
        assert any("retry" in suggestion.lower() for suggestion in suggestions)

    def test_error_code_generation(self):
        """Test that iteration timeout error has appropriate error code."""
        context = ExecutionErrorContext(
            execution_id="exec-123",
            workflow_name="test-workflow"
        )

        error = IterationTimeoutError(
            message="Timeout occurred",
            context=context,
            iteration_number=1,
            elapsed_seconds=300.0,
            timeout_seconds=300
        )

        assert error.error_code == "ITER_TIMEOUT_001"


class TestAgentExecutionError:
    """Test the AgentExecutionError class."""

    def test_creation_with_agent_context(self):
        """Test creating agent execution error with agent context."""
        context = ExecutionErrorContext(
            execution_id="exec-123",
            workflow_name="test-workflow",
            step_id="step-1",
            step_name="Code Analysis",
            agent_type="claude_code"
        )

        agent_details = {
            "model": "claude-3-opus",
            "mcp_server": "/path/to/mcp.json",
            "timeout_seconds": 300,
            "attempt_number": 1
        }

        step_context = {
            "input_files": ["/src/main.py", "/src/utils.py"],
            "expected_output": "analysis_report.json",
            "step_dependencies": ["step-0"]
        }

        error = AgentExecutionError(
            message="Claude Code agent failed to analyze code",
            context=context,
            agent_type=AgentType.CLAUDE_CODE,
            step_id="step-1",
            agent_details=agent_details,
            step_context=step_context,
            exit_code=1
        )

        assert str(error) == "Claude Code agent failed to analyze code"
        assert error.agent_type == AgentType.CLAUDE_CODE
        assert error.step_id == "step-1"
        assert error.agent_details == agent_details
        assert error.step_context == step_context
        assert error.exit_code == 1
        assert error.severity == ErrorSeverity.ERROR
        assert isinstance(error, WorkflowExecutionError)

    def test_agent_specific_recovery_strategies(self):
        """Test that agent errors have agent-specific recovery strategies."""
        context = ExecutionErrorContext(
            execution_id="exec-123",
            workflow_name="test-workflow",
            step_id="step-1",
            agent_type="gemini_cli"
        )

        error = AgentExecutionError(
            message="Gemini CLI agent failed",
            context=context,
            agent_type=AgentType.GEMINI_CLI,
            step_id="step-1",
            exit_code=2
        )

        assert ErrorRecoveryStrategy.RETRY in error.recovery_strategies
        assert ErrorRecoveryStrategy.FAILOVER in error.recovery_strategies

        suggestions = error.recovery_suggestions
        assert any("retry" in suggestion.lower() for suggestion in suggestions)
        assert any("different agent" in suggestion.lower() for suggestion in suggestions)

    def test_error_code_by_agent_type(self):
        """Test that error codes are generated based on agent type."""
        context = ExecutionErrorContext(
            execution_id="exec-123",
            workflow_name="test-workflow"
        )

        claude_error = AgentExecutionError(
            message="Claude error",
            context=context,
            agent_type=AgentType.CLAUDE_CODE,
            step_id="step-1"
        )

        gemini_error = AgentExecutionError(
            message="Gemini error",
            context=context,
            agent_type=AgentType.GEMINI_CLI,
            step_id="step-1"
        )

        assert claude_error.error_code == "AGENT_CLAUDE_001"
        assert gemini_error.error_code == "AGENT_GEMINI_001"

    def test_is_retryable_based_on_exit_code(self):
        """Test that retryability is determined by exit code."""
        context = ExecutionErrorContext(
            execution_id="exec-123",
            workflow_name="test-workflow"
        )

        # Temporary failure (retryable)
        retryable_error = AgentExecutionError(
            message="Temporary failure",
            context=context,
            agent_type=AgentType.CLAUDE_CODE,
            step_id="step-1",
            exit_code=2  # Temporary failure
        )

        # Permanent failure (not retryable)
        permanent_error = AgentExecutionError(
            message="Permanent failure",
            context=context,
            agent_type=AgentType.CLAUDE_CODE,
            step_id="step-1",
            exit_code=1  # Permanent failure
        )

        assert retryable_error.is_retryable()
        assert not permanent_error.is_retryable()


class TestEnhancedFileProcessingError:
    """Test the enhanced FileProcessingError class."""

    def test_creation_with_file_context(self):
        """Test creating file processing error with file context."""
        context = ExecutionErrorContext(
            execution_id="exec-123",
            workflow_name="test-workflow",
            step_id="step-1"
        )

        file_context = {
            "file_path": "/data/input.csv",
            "file_size_bytes": 1024000,
            "operation": "read",
            "expected_format": "csv",
            "actual_format": "json"
        }

        error = FileProcessingError(
            message="Failed to process input file",
            context=context,
            file_path="/data/input.csv",
            operation="read",
            file_context=file_context
        )

        assert str(error) == "Failed to process input file"
        assert error.file_path == "/data/input.csv"
        assert error.operation == "read"
        assert error.file_context == file_context
        assert error.severity == ErrorSeverity.ERROR
        assert isinstance(error, WorkflowExecutionError)

    def test_operation_specific_recovery_strategies(self):
        """Test that recovery strategies vary by file operation."""
        context = ExecutionErrorContext(
            execution_id="exec-123",
            workflow_name="test-workflow"
        )

        read_error = FileProcessingError(
            message="Read failed",
            context=context,
            file_path="/data/input.txt",
            operation="read"
        )

        write_error = FileProcessingError(
            message="Write failed",
            context=context,
            file_path="/data/output.txt",
            operation="write"
        )

        # Read errors should suggest retry and alternative sources
        assert ErrorRecoveryStrategy.RETRY in read_error.recovery_strategies
        read_suggestions = read_error.recovery_suggestions
        assert any("retry" in suggestion.lower() for suggestion in read_suggestions)

        # Write errors should suggest retry and cleanup
        assert ErrorRecoveryStrategy.RETRY in write_error.recovery_strategies
        write_suggestions = write_error.recovery_suggestions
        assert any("retry" in suggestion.lower() for suggestion in write_suggestions)

    def test_error_code_by_operation(self):
        """Test that error codes are generated based on operation type."""
        context = ExecutionErrorContext(
            execution_id="exec-123",
            workflow_name="test-workflow"
        )

        read_error = FileProcessingError(
            message="Read failed",
            context=context,
            file_path="/data/input.txt",
            operation="read"
        )

        write_error = FileProcessingError(
            message="Write failed",
            context=context,
            file_path="/data/output.txt",
            operation="write"
        )

        assert read_error.error_code == "FILE_READ_001"
        assert write_error.error_code == "FILE_WRITE_001"


class TestEnhancedVariableSubstitutionError:
    """Test the enhanced VariableSubstitutionError class."""

    def test_creation_with_template_context(self):
        """Test creating variable substitution error with template context."""
        context = ExecutionErrorContext(
            execution_id="exec-123",
            workflow_name="test-workflow",
            step_id="step-1"
        )

        template_context = {
            "template": "Process ${input_file} and save to ${output_dir}/result.txt",
            "available_variables": ["input_file"],
            "missing_variables": ["output_dir"],
            "variable_sources": {"input_file": "step-0"}
        }

        error = VariableSubstitutionError(
            message="Missing required variable: output_dir",
            context=context,
            template="Process ${input_file} and save to ${output_dir}/result.txt",
            missing_variables=["output_dir"],
            available_variables=["input_file"],
            template_context=template_context
        )

        assert str(error) == "Missing required variable: output_dir"
        assert error.template == "Process ${input_file} and save to ${output_dir}/result.txt"
        assert error.missing_variables == ["output_dir"]
        assert error.available_variables == ["input_file"]
        assert error.template_context == template_context
        assert error.severity == ErrorSeverity.ERROR
        assert isinstance(error, WorkflowExecutionError)

    def test_recovery_suggestions_for_missing_variables(self):
        """Test recovery suggestions for missing variables."""
        context = ExecutionErrorContext(
            execution_id="exec-123",
            workflow_name="test-workflow"
        )

        error = VariableSubstitutionError(
            message="Missing variables",
            context=context,
            template="Use ${var1} and ${var2}",
            missing_variables=["var1", "var2"],
            available_variables=["var0"]
        )

        suggestions = error.recovery_suggestions
        assert len(suggestions) > 0
        assert any("missing variable" in suggestion.lower() for suggestion in suggestions)
        assert any("check" in suggestion.lower() for suggestion in suggestions)


class TestRetryableExecutionError:
    """Test the RetryableExecutionError class."""

    def test_creation_with_retry_context(self):
        """Test creating retryable error with retry context."""
        context = ExecutionErrorContext(
            execution_id="exec-123",
            workflow_name="test-workflow"
        )

        retry_context = {
            "max_retries": 3,
            "current_attempt": 2,
            "backoff_seconds": 5.0,
            "last_attempt_at": datetime.now(timezone.utc)
        }

        error = RetryableExecutionError(
            message="Temporary service unavailable",
            context=context,
            max_retries=3,
            current_attempt=2,
            backoff_seconds=5.0,
            retry_context=retry_context
        )

        assert str(error) == "Temporary service unavailable"
        assert error.max_retries == 3
        assert error.current_attempt == 2
        assert error.backoff_seconds == 5.0
        assert error.retry_context == retry_context
        assert error.is_retryable()
        assert error.severity == ErrorSeverity.WARNING  # Retryable errors are warnings
        assert isinstance(error, WorkflowExecutionError)

    def test_should_retry_logic(self):
        """Test the retry logic."""
        context = ExecutionErrorContext(
            execution_id="exec-123",
            workflow_name="test-workflow"
        )

        # Should retry (under limit)
        retryable_error = RetryableExecutionError(
            message="Temporary failure",
            context=context,
            max_retries=3,
            current_attempt=2
        )

        # Should not retry (at limit)
        exhausted_error = RetryableExecutionError(
            message="Exhausted retries",
            context=context,
            max_retries=3,
            current_attempt=3
        )

        assert retryable_error.should_retry()
        assert not exhausted_error.should_retry()

    def test_get_next_backoff_seconds(self):
        """Test exponential backoff calculation."""
        context = ExecutionErrorContext(
            execution_id="exec-123",
            workflow_name="test-workflow"
        )

        error = RetryableExecutionError(
            message="Temporary failure",
            context=context,
            max_retries=5,
            current_attempt=2,
            backoff_seconds=2.0
        )

        next_backoff = error.get_next_backoff_seconds()
        # Should be backoff_seconds * (2 ^ current_attempt) = 2.0 * (2 ^ 2) = 8.0
        assert next_backoff == 8.0


class TestNetworkConnectionError:
    """Test the NetworkConnectionError class."""

    def test_creation_with_network_context(self):
        """Test creating network error with connection context."""
        context = ExecutionErrorContext(
            execution_id="exec-123",
            workflow_name="test-workflow"
        )

        connection_details = {
            "host": "api.example.com",
            "port": 443,
            "protocol": "https",
            "timeout_seconds": 30,
            "connection_attempt": 2
        }

        error = NetworkConnectionError(
            message="Failed to connect to API server",
            context=context,
            host="api.example.com",
            port=443,
            connection_details=connection_details
        )

        assert str(error) == "Failed to connect to API server"
        assert error.host == "api.example.com"
        assert error.port == 443
        assert error.connection_details == connection_details
        assert error.is_retryable()  # Network errors are retryable
        assert error.severity == ErrorSeverity.WARNING
        assert isinstance(error, RetryableExecutionError)


class TestExternalServiceError:
    """Test the ExternalServiceError class."""

    def test_creation_with_service_context(self):
        """Test creating external service error with service context."""
        context = ExecutionErrorContext(
            execution_id="exec-123",
            workflow_name="test-workflow"
        )

        service_details = {
            "service_name": "OpenAI API",
            "endpoint": "/v1/chat/completions",
            "http_status": 429,
            "response_time_ms": 5000,
            "error_response": {"error": "rate_limit_exceeded"}
        }

        error = ExternalServiceError(
            message="OpenAI API rate limit exceeded",
            context=context,
            service_name="OpenAI API",
            http_status_code=429,
            service_details=service_details
        )

        assert str(error) == "OpenAI API rate limit exceeded"
        assert error.service_name == "OpenAI API"
        assert error.http_status_code == 429
        assert error.service_details == service_details
        assert error.is_retryable()  # 429 is retryable
        assert isinstance(error, RetryableExecutionError)

    def test_retryable_by_status_code(self):
        """Test that retryability is determined by HTTP status code."""
        context = ExecutionErrorContext(
            execution_id="exec-123",
            workflow_name="test-workflow"
        )

        # Retryable status codes
        retryable_error = ExternalServiceError(
            message="Server error",
            context=context,
            service_name="Test API",
            http_status_code=503  # Service unavailable
        )

        # Non-retryable status codes
        permanent_error = ExternalServiceError(
            message="Unauthorized",
            context=context,
            service_name="Test API",
            http_status_code=401  # Unauthorized
        )

        assert retryable_error.is_retryable()
        assert not permanent_error.is_retryable()


class TestAggregatedExecutionError:
    """Test the AggregatedExecutionError class."""

    def test_creation_with_multiple_errors(self):
        """Test creating aggregated error with multiple child errors."""
        context = ExecutionErrorContext(
            execution_id="exec-123",
            workflow_name="test-workflow"
        )

        error1 = WorkflowExecutionError(
            message="First error",
            context=context,
            severity=ErrorSeverity.ERROR
        )

        error2 = WorkflowExecutionError(
            message="Second error",
            context=context,
            severity=ErrorSeverity.WARNING
        )

        error3 = WorkflowExecutionError(
            message="Third error",
            context=context,
            severity=ErrorSeverity.CRITICAL
        )

        aggregated = AggregatedExecutionError(
            message="Multiple execution failures occurred",
            context=context,
            errors=[error1, error2, error3]
        )

        assert str(aggregated) == "Multiple execution failures occurred"
        assert len(aggregated.errors) == 3
        assert aggregated.errors[0] == error1
        assert aggregated.errors[1] == error2
        assert aggregated.errors[2] == error3
        assert aggregated.severity == ErrorSeverity.CRITICAL  # Highest severity wins
        assert isinstance(aggregated, WorkflowExecutionError)

    def test_severity_determined_by_highest_child(self):
        """Test that aggregated error severity is determined by highest child severity."""
        context = ExecutionErrorContext(
            execution_id="exec-123",
            workflow_name="test-workflow"
        )

        warning_error = WorkflowExecutionError(
            message="Warning",
            context=context,
            severity=ErrorSeverity.WARNING
        )

        info_error = WorkflowExecutionError(
            message="Info",
            context=context,
            severity=ErrorSeverity.INFO
        )

        aggregated = AggregatedExecutionError(
            message="Multiple issues",
            context=context,
            errors=[warning_error, info_error]
        )

        assert aggregated.severity == ErrorSeverity.WARNING

    def test_error_categorization(self):
        """Test categorizing errors by type and severity."""
        context = ExecutionErrorContext(
            execution_id="exec-123",
            workflow_name="test-workflow"
        )

        agent_error = AgentExecutionError(
            message="Agent failed",
            context=context,
            agent_type=AgentType.CLAUDE_CODE,
            step_id="step-1"
        )

        file_error = FileProcessingError(
            message="File processing failed",
            context=context,
            file_path="/data/input.txt",
            operation="read"
        )

        timeout_error = IterationTimeoutError(
            message="Timeout",
            context=context,
            iteration_number=1,
            elapsed_seconds=300.0,
            timeout_seconds=300
        )

        aggregated = AggregatedExecutionError(
            message="Multiple failures",
            context=context,
            errors=[agent_error, file_error, timeout_error]
        )

        categorized = aggregated.get_errors_by_type()

        assert "AgentExecutionError" in categorized
        assert "FileProcessingError" in categorized
        assert "IterationTimeoutError" in categorized
        assert len(categorized["AgentExecutionError"]) == 1
        assert len(categorized["FileProcessingError"]) == 1
        assert len(categorized["IterationTimeoutError"]) == 1

    def test_get_critical_errors(self):
        """Test getting only critical errors from aggregated error."""
        context = ExecutionErrorContext(
            execution_id="exec-123",
            workflow_name="test-workflow"
        )

        critical_error = WorkflowExecutionError(
            message="Critical failure",
            context=context,
            severity=ErrorSeverity.CRITICAL
        )

        warning_error = WorkflowExecutionError(
            message="Warning",
            context=context,
            severity=ErrorSeverity.WARNING
        )

        aggregated = AggregatedExecutionError(
            message="Mixed failures",
            context=context,
            errors=[critical_error, warning_error]
        )

        critical_errors = aggregated.get_critical_errors()

        assert len(critical_errors) == 1
        assert critical_errors[0] == critical_error

    def test_summary_statistics(self):
        """Test getting summary statistics for aggregated error."""
        context = ExecutionErrorContext(
            execution_id="exec-123",
            workflow_name="test-workflow"
        )

        errors = [
            WorkflowExecutionError("Error 1", context, severity=ErrorSeverity.CRITICAL),
            WorkflowExecutionError("Error 2", context, severity=ErrorSeverity.ERROR),
            WorkflowExecutionError("Error 3", context, severity=ErrorSeverity.WARNING),
            WorkflowExecutionError("Error 4", context, severity=ErrorSeverity.WARNING),
        ]

        aggregated = AggregatedExecutionError(
            message="Multiple failures",
            context=context,
            errors=errors
        )

        stats = aggregated.get_summary_statistics()

        assert stats["total_errors"] == 4
        assert stats["critical_count"] == 1
        assert stats["error_count"] == 1
        assert stats["warning_count"] == 2
        assert stats["info_count"] == 0
        assert stats["highest_severity"] == "critical"