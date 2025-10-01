"""
Test cases for US-006 Phase 3: Structured Error Objects and Categorization
Tests the standardized error object structure, categorization taxonomy, and context capture.
"""

import pytest
import traceback
from datetime import datetime, timezone
from typing import Dict, Any, List, Optional

from workflow_engine.domain.exceptions import (
    ExecutionErrorContext,
    WorkflowExecutionError,
    AgentExecutionError,
    IterationTimeoutError,
    ErrorSeverity,
    ErrorRecoveryStrategy,
    ErrorCategory,
    TimeoutExecutionError,
    ValidationExecutionError,
    SystemExecutionError,
)


class TestStructuredErrorObjects:
    """Test standardized error object structure with type, message, code, stack_trace fields."""

    def test_structured_error_object_schema(self):
        """Test that error objects contain required structured fields."""
        # Arrange
        context = ExecutionErrorContext(
            execution_id="test-id",
            workflow_name="test-workflow"
        )

        # Act - Create error with expected structured fields
        error = WorkflowExecutionError(
            message="Test error message",
            context=context,
            error_code="TEST_001",
            severity=ErrorSeverity.ERROR
        )

        # Add stack trace
        error.stack_trace = "test stack trace"

        # Convert to structured dict
        error_dict = error.to_structured_dict()

        # Assert - Check all required structured fields exist
        assert "type" in error_dict
        assert "message" in error_dict
        assert "code" in error_dict
        assert "stack_trace" in error_dict
        assert error_dict["type"] == "WorkflowExecutionError"
        assert error_dict["message"] == "Test error message"
        assert error_dict["code"] == "TEST_001"
        assert error_dict["stack_trace"] == "test stack trace"

    def test_error_categorization_taxonomy(self):
        """Test error type categorization for automated handling."""
        # Now that we implemented error categorization, test it works
        context = ExecutionErrorContext(
            execution_id="test-id",
            workflow_name="test-workflow"
        )
        error = WorkflowExecutionError("Test", context)

        # Should have categorization methods
        category = error.get_error_category()
        assert category.value in ["timeout", "validation", "agent", "system", "network", "permission"]

        # Test categorization helper methods
        assert hasattr(error, 'is_timeout_error')
        assert hasattr(error, 'is_validation_error')
        assert hasattr(error, 'is_agent_error')
        assert hasattr(error, 'is_system_error')

    def test_error_stack_trace_capture(self):
        """Test that full Python stack traces are captured in error logs."""
        # Now that we implemented stack trace capture, test it works
        try:
            raise ValueError("Inner error")
        except Exception as e:
            context = ExecutionErrorContext(
                execution_id="test-id",
                workflow_name="test-workflow"
            )

            # Should capture full stack trace
            error = WorkflowExecutionError(
                message="Wrapper error",
                context=context,
                cause=e
            )

            # Should have captured stack trace
            assert hasattr(error, 'captured_stack_trace')
            assert error.captured_stack_trace is not None
            # The stack trace should contain error information
            assert "ValueError: Inner error" in error.captured_stack_trace

    def test_rich_error_context_fields(self):
        """Test that error context includes available_variables, prompt_template, workflow_state."""
        # Now that we implemented rich context capture, test it works
        context = ExecutionErrorContext(
            execution_id="test-id",
            workflow_name="test-workflow",
            available_variables={"var1": "value1"},
            prompt_template="Test prompt: ${var1}",
            workflow_state={"status": "running"},
            execution_phase="step_execution"
        )

        # Should have rich context fields
        assert hasattr(context, 'available_variables')
        assert hasattr(context, 'prompt_template')
        assert hasattr(context, 'workflow_state')
        assert hasattr(context, 'execution_phase')

        # Check field values
        assert context.available_variables == {"var1": "value1"}
        assert context.prompt_template == "Test prompt: ${var1}"
        assert context.workflow_state == {"status": "running"}
        assert context.execution_phase == "step_execution"


class TestErrorCategorization:
    """Test error categorization taxonomy for automated handling."""

    def test_timeout_error_category(self):
        """Test timeout error categorization."""
        from workflow_engine.domain.exceptions import TimeoutExecutionError, ErrorCategory

        context = ExecutionErrorContext(
            execution_id="test-id",
            workflow_name="test-workflow"
        )
        error = TimeoutExecutionError("Timeout", context)

        assert error.get_error_category() == ErrorCategory.TIMEOUT
        assert error.is_timeout_error() is True
        # Default timeout errors should be retryable
        assert error.is_retryable() is True or ErrorRecoveryStrategy.RETRY in error.recovery_strategies

    def test_validation_error_category(self):
        """Test validation error categorization."""
        from workflow_engine.domain.exceptions import ValidationExecutionError, ErrorCategory

        context = ExecutionErrorContext(
            execution_id="test-id",
            workflow_name="test-workflow"
        )
        error = ValidationExecutionError("Validation failed", context)

        assert error.get_error_category() == ErrorCategory.VALIDATION
        assert error.is_validation_error() is True
        # Validation errors are typically not retryable
        assert error.is_retryable() is False or ErrorRecoveryStrategy.RETRY not in error.recovery_strategies

    def test_agent_error_category(self):
        """Test agent error categorization."""
        from workflow_engine.domain.exceptions import AgentExecutionError, ErrorCategory

        context = ExecutionErrorContext(
            execution_id="test-id",
            workflow_name="test-workflow"
        )
        error = AgentExecutionError(
            message="Agent failed",
            context=context,
            agent_type="claude_cli",
            step_id="test-step"
        )

        assert error.get_error_category() == ErrorCategory.AGENT
        assert error.is_agent_error() is True

    def test_system_error_category(self):
        """Test system error categorization."""
        from workflow_engine.domain.exceptions import SystemExecutionError, ErrorCategory

        context = ExecutionErrorContext(
            execution_id="test-id",
            workflow_name="test-workflow"
        )
        error = SystemExecutionError("System failure", context)

        assert error.get_error_category() == ErrorCategory.SYSTEM
        assert error.is_system_error() is True


class TestMultiLevelExceptionHandling:
    """Test multi-level exception handling with structured error capture."""

    def test_workflow_level_exception_context_creation(self):
        """Test that workflow-level exceptions create proper rich error context."""
        # Test that the _create_rich_error_context method works properly
        from workflow_engine.application.use_cases.execute_workflow import ExecuteWorkflowUseCase
        from workflow_engine.domain.models.execution_context import WorkflowExecutionContext, ExecutionStatus

        # Create a mock use case instance
        use_case = ExecuteWorkflowUseCase(
            file_system=None,
            variable_substitution_service=None,
            agent_factory=None,
            enhanced_logging_service=None,
            metrics_service=None,
            timeout_management_service=None,
            iteration_management_service=None,
            conversation_markdown_service=None,
            workflow_parser=None,
            output_validation_service=None,
            file_processing_service=None
        )

        # Create a minimal workflow for testing
        from workflow_engine.domain.models.workflow import Workflow, WorkflowSettings, ExecutionMode
        workflow = Workflow(
            name="test-workflow",
            inputs=[],
            steps=[],
            settings=WorkflowSettings(execution_mode=ExecutionMode.SINGLE, max_iterations=1)
        )

        # Create a mock workflow context
        workflow_context = WorkflowExecutionContext(
            execution_id="test-execution",
            workflow=workflow,
            global_context={"var1": "value1", "api_key": "secret123"}
        )
        workflow_context.status = ExecutionStatus.RUNNING

        # Test error context creation
        error_context = use_case._create_rich_error_context(
            execution_id="test-execution",
            workflow_name="test-workflow",
            workflow_context=workflow_context,
            execution_phase="workflow_execution",
            available_variables={"user_input": "test input"},
            error_exception=ValueError("Test error")
        )

        # Verify rich context fields are populated
        assert error_context.execution_id == "test-execution"
        assert error_context.workflow_name == "test-workflow"
        assert error_context.execution_phase == "workflow_execution"
        assert "var1" in error_context.available_variables
        assert error_context.available_variables["api_key"] == "[REDACTED]"  # Sensitive data redacted
        assert error_context.workflow_state["status"] == "running"

    def test_iteration_level_exception_context_enrichment(self):
        """Test iteration-level exception handling includes iteration context."""
        context = ExecutionErrorContext(
            execution_id="test-id",
            workflow_name="test-workflow",
            current_iteration=3,
            execution_phase="iteration_execution",
            available_variables={"iteration_var": "iteration_value"},
            workflow_state={"current_iteration": 3}
        )

        error = WorkflowExecutionError("Iteration failed", context)
        structured_error = error.to_structured_dict()

        # Verify iteration-specific context
        assert structured_error["context"]["current_iteration"] == 3
        assert structured_error["context"]["execution_phase"] == "iteration_execution"
        assert "iteration_var" in structured_error["context"]["available_variables"]

    def test_step_level_exception_context_enrichment(self):
        """Test step-level exception handling includes step context."""
        context = ExecutionErrorContext(
            execution_id="test-id",
            workflow_name="test-workflow",
            step_id="step-1",
            agent_type="claude_cli",
            execution_phase="step_execution",
            prompt_template="Process ${input_data}",
            available_variables={"input_data": "test data"}
        )

        error = AgentExecutionError(
            message="Step execution failed",
            context=context,
            agent_type="claude_cli",
            step_id="step-1"
        )
        structured_error = error.to_structured_dict()

        # Verify step-specific context
        assert structured_error["context"]["step_id"] == "step-1"
        assert structured_error["context"]["agent_type"] == "claude_cli"
        assert structured_error["context"]["prompt_template"] == "Process ${input_data}"
        assert structured_error["category"] == "agent"

    def test_agent_level_timeout_detection_context(self):
        """Test agent-level timeout detection creates proper error context."""
        context = ExecutionErrorContext(
            execution_id="test-id",
            workflow_name="test-workflow",
            agent_type="claude_cli",
            execution_phase="agent_command_timeout",
            timing_info={
                "execution_duration": 65.0,
                "timeout_threshold": 60.0,
                "timed_out": True
            },
            resource_info={
                "command": "claude prompt.txt",
                "process_killed": True
            }
        )

        error = IterationTimeoutError(
            message="Agent execution timed out",
            context=context,
            iteration_number=1,
            elapsed_seconds=65.0,
            timeout_seconds=60.0
        )
        structured_error = error.to_structured_dict()

        # Verify timeout-specific context
        assert structured_error["context"]["execution_phase"] == "agent_command_timeout"
        assert structured_error["context"]["timing_info"]["timed_out"] is True
        assert structured_error["context"]["timing_info"]["execution_duration"] == 65.0
        assert structured_error["category"] == "timeout"
        assert structured_error["is_retryable"] is True

    def test_error_sanitization_removes_sensitive_data(self):
        """Test that error context sanitization properly removes sensitive information."""
        from workflow_engine.application.use_cases.execute_workflow import ExecuteWorkflowUseCase

        use_case = ExecuteWorkflowUseCase(
            file_system=None,
            variable_substitution_service=None,
            agent_factory=None,
            enhanced_logging_service=None,
            metrics_service=None,
            timeout_management_service=None,
            iteration_management_service=None,
            conversation_markdown_service=None,
            workflow_parser=None,
            output_validation_service=None,
            file_processing_service=None
        )

        sensitive_variables = {
            "api_key": "sk-1234567890abcdef",
            "password": "supersecret",
            "bearer_token": "bearer_xyz123",
            "normal_var": "safe_value",
            "long_output": "x" * 150  # Test truncation
        }

        sanitized = use_case._sanitize_error_context_variables(sensitive_variables)

        # Verify sensitive data is redacted
        assert sanitized["api_key"] == "[REDACTED]"
        assert sanitized["password"] == "[REDACTED]"
        assert sanitized["bearer_token"] == "[REDACTED]"
        assert sanitized["normal_var"] == "safe_value"
        assert sanitized["long_output"].endswith("...(truncated)")
        assert len(sanitized["long_output"]) == 104  # 100 chars + "...(truncated)"


class TestErrorScenarioHandling:
    """Test specific error scenarios for different error categories."""

    def test_timeout_error_scenario_handling(self):
        """Test complete timeout error scenario with proper categorization."""
        context = ExecutionErrorContext(
            execution_id="timeout-test",
            workflow_name="timeout-workflow",
            execution_phase="agent_execution",
            timing_info={
                "execution_duration": 65.0,
                "timeout_threshold": 60.0,
                "timed_out": True
            }
        )

        error = TimeoutExecutionError("Operation timed out", context)

        # Verify timeout scenario handling
        assert error.is_timeout_error() is True
        assert error.is_retryable() is True
        assert error.get_error_category() == ErrorCategory.TIMEOUT
        assert error.recovery_strategies == [ErrorRecoveryStrategy.RETRY, ErrorRecoveryStrategy.SKIP]

    def test_validation_error_scenario_handling(self):
        """Test validation error scenario with prompt template context."""
        context = ExecutionErrorContext(
            execution_id="validation-test",
            workflow_name="validation-workflow",
            execution_phase="variable_substitution",
            prompt_template="Process ${missing_var} with ${available_var}",
            available_variables={"available_var": "value1"}
        )

        error = ValidationExecutionError("Missing required variable: missing_var", context)

        # Verify validation scenario handling
        assert error.is_validation_error() is True
        assert error.is_retryable() is False
        assert error.get_error_category() == ErrorCategory.VALIDATION
        assert "missing_var" in str(error)

    def test_agent_error_scenario_handling(self):
        """Test agent error scenario with command execution context."""
        context = ExecutionErrorContext(
            execution_id="agent-test",
            workflow_name="agent-workflow",
            step_id="failing-step",
            agent_type="claude_cli",
            execution_phase="agent_command_execution",
            resource_info={
                "command": "claude --model sonnet prompt.txt",
                "exit_code": 1,
                "stderr": "Authentication failed"
            }
        )

        error = AgentExecutionError(
            message="Claude CLI execution failed",
            context=context,
            agent_type="claude_cli",
            step_id="failing-step",
            exit_code=1
        )

        # Verify agent scenario handling
        assert error.is_agent_error() is True
        assert error.get_error_category() == ErrorCategory.AGENT
        assert error.agent_type == "claude_cli"
        assert error.exit_code == 1

    def test_system_error_scenario_handling(self):
        """Test system error scenario with resource information."""
        context = ExecutionErrorContext(
            execution_id="system-test",
            workflow_name="system-workflow",
            execution_phase="file_processing",
            resource_info={
                "file_path": "/tmp/nonexistent.txt",
                "operation": "read",
                "disk_space": "low"
            }
        )

        error = SystemExecutionError("File system error", context)

        # Verify system scenario handling
        assert error.is_system_error() is True
        assert error.get_error_category() == ErrorCategory.SYSTEM
        assert "/tmp/nonexistent.txt" in str(error.context.resource_info)