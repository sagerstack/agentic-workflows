"""
Integration tests for exception hierarchy with ExecutionContext and domain events.

These tests verify that the exception hierarchy works correctly with the broader
workflow execution system, including proper integration with execution context
and domain event publishing.
"""

import pytest
from datetime import datetime, timezone
from unittest.mock import Mock, patch
from typing import Dict, Any

from workflow_engine.domain.exceptions import (
    ExecutionErrorContext,
    WorkflowExecutionError,
    IterationTimeoutError,
    AgentExecutionError,
    FileProcessingError,
    VariableSubstitutionError,
    ErrorSeverity,
    ErrorRecoveryStrategy,
    AggregatedExecutionError,
    NetworkConnectionError,
    ExternalServiceError,
)
from workflow_engine.domain.models.execution_context import (
    WorkflowExecutionContext,
    ExecutionStatus,
    StepExecutionResult
)
from workflow_engine.domain.models.workflow import (
    Workflow,
    WorkflowInput,
    WorkflowSettings,
    ExecutionMode,
    DurationType
)
from workflow_engine.domain.models.step import Step, AgentType


class TestExceptionContextIntegration:
    """Test exception integration with ExecutionContext."""

    def create_test_workflow(self) -> Workflow:
        """Create a test workflow for integration tests."""
        steps = [
            Step(
                id="step-1",
                name="Data Analysis",
                prompt="/prompts/analyze.md",
                agent=AgentType.CLAUDE_CODE,
                model="claude-3-opus",
                timeout=300
            ),
            Step(
                id="step-2",
                name="Report Generation",
                prompt="/prompts/report.md",
                agent=AgentType.GEMINI_CLI,
                model="gemini-pro",
                timeout=600
            )
        ]

        settings = WorkflowSettings(
            execution_mode=ExecutionMode.LOOP,
            max_iterations=3,
            max_duration=1800,
            max_duration_type=DurationType.SECONDS
        )

        inputs = [
            WorkflowInput(name="input_file", value="/data/source.csv"),
            WorkflowInput(name="output_dir", value="/results")
        ]

        return Workflow(
            name="test-workflow",
            inputs=inputs,
            settings=settings,
            steps=steps
        )

    def create_execution_context(self, workflow: Workflow) -> WorkflowExecutionContext:
        """Create a WorkflowExecutionContext for testing."""
        context = WorkflowExecutionContext(workflow=workflow)
        context.set_correlation_id("test-correlation-123")
        context.start_execution()
        return context

    def test_creating_error_from_execution_context(self):
        """Test creating an error with context derived from ExecutionContext."""
        workflow = self.create_test_workflow()
        execution_context = self.create_execution_context(workflow)

        # Start an iteration
        iteration_number = execution_context.start_iteration()

        # Create error context from execution context
        error_context = ExecutionErrorContext(
            execution_id=execution_context.execution_id,
            workflow_name=execution_context.workflow.name,
            correlation_id=execution_context._correlation_id,
            current_iteration=execution_context.current_iteration,
            step_id="step-1",
            step_name="Data Analysis",
            agent_type="claude_code",
            execution_state={
                "status": execution_context.status.value,
                "started_at": execution_context.started_at.isoformat() if execution_context.started_at else None,
                "current_step": "step-1"
            },
            timing_info={
                "iteration_started_at": datetime.now(timezone.utc).isoformat(),
                "step_timeout_seconds": 300
            }
        )

        # Create an agent execution error
        error = AgentExecutionError(
            message="Claude Code agent failed during data analysis",
            context=error_context,
            agent_type=AgentType.CLAUDE_CODE,
            step_id="step-1",
            exit_code=2
        )

        # Verify error context matches execution context
        assert error.context.execution_id == execution_context.execution_id
        assert error.context.workflow_name == workflow.name
        assert error.context.correlation_id == execution_context._correlation_id
        assert error.context.current_iteration == iteration_number
        assert error.context.step_id == "step-1"
        assert error.agent_type == AgentType.CLAUDE_CODE
        assert error.is_retryable()  # Exit code 2 is retryable

    def test_timeout_error_with_execution_timing(self):
        """Test timeout error creation using execution context timing."""
        workflow = self.create_test_workflow()
        execution_context = self.create_execution_context(workflow)

        # Simulate time passage
        started_at = datetime.now(timezone.utc)
        timed_out_at = datetime.now(timezone.utc)
        elapsed_seconds = 900.0  # 15 minutes

        error_context = ExecutionErrorContext(
            execution_id=execution_context.execution_id,
            workflow_name=execution_context.workflow.name,
            correlation_id=execution_context._correlation_id,
            current_iteration=1,
            timing_info={
                "started_at": started_at,
                "timed_out_at": timed_out_at,
                "elapsed_seconds": elapsed_seconds,
                "timeout_seconds": 600,  # 10 minutes timeout
                "execution_duration_seconds": execution_context.duration_seconds or 0
            }
        )

        timeout_error = IterationTimeoutError(
            message=f"Iteration 1 timed out after {elapsed_seconds} seconds",
            context=error_context,
            iteration_number=1,
            elapsed_seconds=elapsed_seconds,
            timeout_seconds=600
        )

        assert timeout_error.iteration_number == 1
        assert timeout_error.elapsed_seconds == 900.0
        assert timeout_error.timeout_seconds == 600
        assert timeout_error.severity == ErrorSeverity.ERROR
        assert ErrorRecoveryStrategy.RETRY in timeout_error.recovery_strategies

        # Verify recovery suggestions include timeout-specific advice
        suggestions = timeout_error.recovery_suggestions
        assert any("timeout" in suggestion.lower() for suggestion in suggestions)
        assert any("600 seconds" in suggestion for suggestion in suggestions)

    def test_file_processing_error_with_step_context(self):
        """Test file processing error with step execution context."""
        workflow = self.create_test_workflow()
        execution_context = self.create_execution_context(workflow)

        error_context = ExecutionErrorContext(
            execution_id=execution_context.execution_id,
            workflow_name=execution_context.workflow.name,
            correlation_id=execution_context._correlation_id,
            current_iteration=1,
            step_id="step-1",
            step_name="Data Analysis",
            execution_state={
                "input_files": ["/data/input.csv"],
                "output_directory": "/results",
                "processing_stage": "data_validation"
            }
        )

        file_context = {
            "file_path": "/data/input.csv",
            "file_size_bytes": 2048000,
            "operation": "read",
            "expected_format": "csv",
            "validation_errors": ["Invalid header format", "Missing required columns"]
        }

        file_error = FileProcessingError(
            message="Failed to validate input CSV file",
            context=error_context,
            file_path="/data/input.csv",
            operation="read",
            file_context=file_context
        )

        assert file_error.file_path == "/data/input.csv"
        assert file_error.operation == "read"
        assert file_error.file_context["validation_errors"] == ["Invalid header format", "Missing required columns"]
        assert file_error.error_code == "FILE_READ_001"
        assert ErrorRecoveryStrategy.RETRY in file_error.recovery_strategies

    def test_variable_substitution_error_with_workflow_context(self):
        """Test variable substitution error using workflow execution context."""
        workflow = self.create_test_workflow()
        execution_context = self.create_execution_context(workflow)

        # Add some context variables
        execution_context.update_context_variable("input_file", "/data/source.csv", "step-0")
        execution_context.update_context_variable("timestamp", "2023-12-01T10:00:00Z", "system")

        error_context = ExecutionErrorContext(
            execution_id=execution_context.execution_id,
            workflow_name=execution_context.workflow.name,
            correlation_id=execution_context._correlation_id,
            current_iteration=1,
            step_id="step-2",
            execution_state={
                "global_context": execution_context.global_context,
                "available_variables": list(execution_context.global_context.keys())
            }
        )

        template_context = {
            "template": "Process ${input_file} and save to ${output_dir}/${report_name}.pdf",
            "available_variables": ["input_file", "timestamp"],
            "missing_variables": ["output_dir", "report_name"],
            "variable_sources": {
                "input_file": "step-0",
                "timestamp": "system"
            }
        }

        substitution_error = VariableSubstitutionError(
            message="Missing required variables for report generation template",
            context=error_context,
            template="Process ${input_file} and save to ${output_dir}/${report_name}.pdf",
            missing_variables=["output_dir", "report_name"],
            available_variables=["input_file", "timestamp"],
            template_context=template_context
        )

        assert substitution_error.missing_variables == ["output_dir", "report_name"]
        assert substitution_error.available_variables == ["input_file", "timestamp"]
        assert "step-0" in substitution_error.template_context["variable_sources"]["input_file"]
        assert ErrorRecoveryStrategy.MANUAL_INTERVENTION in substitution_error.recovery_strategies

    def test_aggregated_error_from_multiple_step_failures(self):
        """Test creating aggregated error from multiple step failures in an iteration."""
        workflow = self.create_test_workflow()
        execution_context = self.create_execution_context(workflow)

        base_context = ExecutionErrorContext(
            execution_id=execution_context.execution_id,
            workflow_name=execution_context.workflow.name,
            correlation_id=execution_context._correlation_id,
            current_iteration=1
        )

        # Create multiple errors from different steps
        agent_error_context = ExecutionErrorContext(
            execution_id=base_context.execution_id,
            workflow_name=base_context.workflow_name,
            correlation_id=base_context.correlation_id,
            current_iteration=base_context.current_iteration,
            step_id="step-1",
            step_name="Data Analysis",
            agent_type="claude_code"
        )

        agent_error = AgentExecutionError(
            message="Step 1 agent execution failed",
            context=agent_error_context,
            agent_type=AgentType.CLAUDE_CODE,
            step_id="step-1",
            exit_code=1,  # Permanent failure
            severity=ErrorSeverity.ERROR
        )

        file_error_context = ExecutionErrorContext(
            execution_id=base_context.execution_id,
            workflow_name=base_context.workflow_name,
            correlation_id=base_context.correlation_id,
            current_iteration=base_context.current_iteration,
            step_id="step-2",
            step_name="Report Generation"
        )

        file_error = FileProcessingError(
            message="Step 2 file processing failed",
            context=file_error_context,
            file_path="/output/report.pdf",
            operation="write",
            severity=ErrorSeverity.WARNING
        )

        network_error_context = ExecutionErrorContext(
            execution_id=base_context.execution_id,
            workflow_name=base_context.workflow_name,
            correlation_id=base_context.correlation_id,
            current_iteration=base_context.current_iteration,
            step_id="step-1"
        )

        network_error = NetworkConnectionError(
            message="External API connection failed",
            context=network_error_context,
            host="api.external.com",
            port=443,
            severity=ErrorSeverity.CRITICAL
        )

        # Create aggregated error
        aggregated = AggregatedExecutionError(
            message="Multiple failures occurred during iteration 1",
            context=base_context,
            errors=[agent_error, file_error, network_error]
        )

        assert len(aggregated.errors) == 3
        assert aggregated.severity == ErrorSeverity.CRITICAL  # Highest from children

        # Test categorization
        by_type = aggregated.get_errors_by_type()
        assert "AgentExecutionError" in by_type
        assert "FileProcessingError" in by_type
        assert "NetworkConnectionError" in by_type

        by_severity = aggregated.get_errors_by_severity()
        assert "critical" in by_severity
        assert "error" in by_severity
        assert "warning" in by_severity

        critical_errors = aggregated.get_critical_errors()
        assert len(critical_errors) == 1
        assert critical_errors[0] == network_error

        # Test summary statistics
        stats = aggregated.get_summary_statistics()
        assert stats["total_errors"] == 3
        assert stats["critical_count"] == 1
        assert stats["error_count"] == 1
        assert stats["warning_count"] == 1
        assert stats["highest_severity"] == "critical"
        assert stats["retryable_errors"] == 2  # network_error and file_error are retryable

    def test_error_context_serialization_for_logging(self):
        """Test that error contexts can be properly serialized for logging and monitoring."""
        workflow = self.create_test_workflow()
        execution_context = self.create_execution_context(workflow)

        error_context = ExecutionErrorContext(
            execution_id=execution_context.execution_id,
            workflow_name=execution_context.workflow.name,
            correlation_id=execution_context._correlation_id,
            current_iteration=1,
            step_id="step-1",
            step_name="Data Analysis",
            agent_type="claude_code",
            execution_state={
                "status": "running",
                "progress": 0.75,
                "current_operation": "data_processing"
            },
            timing_info={
                "started_at": datetime.now(timezone.utc),
                "elapsed_seconds": 120.5,
                "timeout_seconds": 300
            },
            resource_info={
                "memory_usage_mb": 256,
                "cpu_usage_percent": 85.0
            }
        )

        error = AgentExecutionError(
            message="Agent execution failed with timeout",
            context=error_context,
            agent_type=AgentType.CLAUDE_CODE,
            step_id="step-1",
            technical_details={
                "stack_trace": "Traceback (most recent call last)...",
                "error_type": "TimeoutException",
                "agent_version": "1.0.2"
            },
            user_message="The AI agent took too long to process your request. Please try again."
        )

        # Test context serialization
        context_dict = error_context.to_dict()
        assert context_dict["execution_id"] == execution_context.execution_id
        assert context_dict["workflow_name"] == workflow.name
        assert context_dict["correlation_id"] == execution_context._correlation_id
        assert isinstance(context_dict["execution_state"], dict)
        assert isinstance(context_dict["timing_info"], dict)
        assert isinstance(context_dict["resource_info"], dict)

        # Test error serialization
        error_dict = error.to_dict()
        assert error_dict["message"] == "Agent execution failed with timeout"
        assert error_dict["error_code"] == "AGENT_CLAUDE_001"
        assert error_dict["severity"] == "error"
        assert "occurred_at" in error_dict
        assert error_dict["context"]["execution_id"] == execution_context.execution_id
        assert "retry" in error_dict["recovery_strategies"]
        assert error_dict["user_message"] == "The AI agent took too long to process your request. Please try again."
        assert "stack_trace" in error_dict["technical_details"]

    def test_error_correlation_with_domain_events(self):
        """Test that errors can be correlated with domain events using correlation IDs."""
        workflow = self.create_test_workflow()
        execution_context = self.create_execution_context(workflow)

        # Start iteration and generate domain events
        iteration_number = execution_context.start_iteration()

        # Simulate step events
        execution_context.raise_step_started_event(
            step_id="step-1",
            step_name="Data Analysis",
            step_type="analysis",
            step_inputs={"input_file": "/data/source.csv"}
        )

        # Create error with matching correlation ID
        error_context = ExecutionErrorContext(
            execution_id=execution_context.execution_id,
            workflow_name=execution_context.workflow.name,
            correlation_id=execution_context._correlation_id,
            current_iteration=iteration_number,
            step_id="step-1"
        )

        error = AgentExecutionError(
            message="Step failed during analysis phase",
            context=error_context,
            agent_type=AgentType.CLAUDE_CODE,
            step_id="step-1"
        )

        # Raise step failed event
        execution_context.raise_step_failed_event(
            step_id="step-1",
            step_name="Data Analysis",
            error_message=str(error),
            error_type=type(error).__name__,
            error_context=error.to_dict()
        )

        # Verify correlation
        domain_events = execution_context.get_domain_events()
        assert len(domain_events) >= 2  # IterationStarted, StepStarted, StepFailed

        # Verify that events were created and have correlation IDs
        assert all(hasattr(event, 'correlation_id') for event in domain_events)
        assert all(event.correlation_id == execution_context._correlation_id for event in domain_events)

        # Check for StepFailed event by type name
        step_failed_events = [event for event in domain_events if type(event).__name__ == "StepFailed"]
        assert len(step_failed_events) >= 1

        step_failed_event = step_failed_events[0]
        # Access event data correctly (DomainEvent stores data in event_data field)
        assert step_failed_event.event_data["step_id"] == error.step_id
        assert step_failed_event.event_data["error_type"] == "AgentExecutionError"

    def test_retry_logic_integration_with_execution_context(self):
        """Test retry logic integration with workflow execution context."""
        workflow = self.create_test_workflow()
        execution_context = self.create_execution_context(workflow)

        error_context = ExecutionErrorContext(
            execution_id=execution_context.execution_id,
            workflow_name=execution_context.workflow.name,
            correlation_id=execution_context._correlation_id,
            current_iteration=1,
            step_id="step-1"
        )

        # Create a retryable error with exponential backoff
        network_error = NetworkConnectionError(
            message="Connection to external API failed",
            context=error_context,
            host="api.external.com",
            port=443,
            max_retries=3,
            current_attempt=1,
            backoff_seconds=2.0
        )

        # Test retry logic
        assert network_error.is_retryable()
        assert network_error.should_retry()
        assert network_error.current_attempt == 1
        assert network_error.get_next_backoff_seconds() == 4.0  # 2.0 * (2^1)

        # Simulate subsequent attempts
        retry_error_2 = NetworkConnectionError(
            message="Connection to external API failed (attempt 2)",
            context=error_context,
            host="api.external.com",
            port=443,
            max_retries=3,
            current_attempt=2,
            backoff_seconds=2.0
        )

        assert retry_error_2.should_retry()
        assert retry_error_2.get_next_backoff_seconds() == 8.0  # 2.0 * (2^2)

        # Final attempt
        retry_error_3 = NetworkConnectionError(
            message="Connection to external API failed (final attempt)",
            context=error_context,
            host="api.external.com",
            port=443,
            max_retries=3,
            current_attempt=3,
            backoff_seconds=2.0,
            severity=ErrorSeverity.ERROR  # Becomes error when retries exhausted
        )

        assert not retry_error_3.should_retry()
        assert retry_error_3.severity == ErrorSeverity.ERROR

    def test_error_recovery_strategy_recommendations(self):
        """Test that error recovery strategies provide actionable recommendations."""
        workflow = self.create_test_workflow()
        execution_context = self.create_execution_context(workflow)

        error_context = ExecutionErrorContext(
            execution_id=execution_context.execution_id,
            workflow_name=execution_context.workflow.name,
            correlation_id=execution_context._correlation_id,
            current_iteration=2,
            step_id="step-2",
            execution_state={
                "completed_steps": ["step-1"],
                "failed_steps": [],
                "current_step": "step-2"
            }
        )

        # Test different recovery strategies
        timeout_error = IterationTimeoutError(
            message="Iteration timed out",
            context=error_context,
            iteration_number=2,
            elapsed_seconds=1200.0,
            timeout_seconds=600
        )

        agent_error = AgentExecutionError(
            message="Agent failed with configuration error",
            context=error_context,
            agent_type=AgentType.GEMINI_CLI,
            step_id="step-2",
            exit_code=1  # Permanent failure
        )

        file_error = FileProcessingError(
            message="Output file write failed",
            context=error_context,
            file_path="/results/output.json",
            operation="write"
        )

        # Test timeout error recovery strategies
        assert ErrorRecoveryStrategy.RETRY in timeout_error.recovery_strategies
        assert ErrorRecoveryStrategy.SKIP in timeout_error.recovery_strategies
        timeout_suggestions = timeout_error.recovery_suggestions
        assert any("increase timeout" in suggestion.lower() for suggestion in timeout_suggestions)
        assert any("retry" in suggestion.lower() for suggestion in timeout_suggestions)

        # Test agent error recovery strategies
        assert ErrorRecoveryStrategy.RETRY in agent_error.recovery_strategies
        assert ErrorRecoveryStrategy.FAILOVER in agent_error.recovery_strategies
        agent_suggestions = agent_error.recovery_suggestions
        assert any("different agent" in suggestion.lower() for suggestion in agent_suggestions)
        assert any("configuration" in suggestion.lower() for suggestion in agent_suggestions)

        # Test file error recovery strategies
        assert ErrorRecoveryStrategy.RETRY in file_error.recovery_strategies
        assert ErrorRecoveryStrategy.ROLLBACK in file_error.recovery_strategies
        file_suggestions = file_error.recovery_suggestions
        assert any("retry" in suggestion.lower() for suggestion in file_suggestions)
        assert any("permission" in suggestion.lower() for suggestion in file_suggestions)