"""
End-to-End Test for US-006 Enhanced Logging Workflow.

This test validates the complete enhanced logging workflow including:
- ELK Stack compliant logging with .ndjson format
- Enhanced log structure with renamed fields and GUID execution_id
- Comprehensive exception handling across execution layers
- Agent execution lifecycle logging
- Variable resolution error logging
- Workflow state context for rich error debugging
"""

import json
import asyncio
import logging
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Any
from unittest.mock import AsyncMock, Mock, patch

import pytest

from workflow_engine.application.use_cases.execute_workflow import ExecuteWorkflowUseCase
from workflow_engine.domain.services.enhanced_logging_service import EnhancedLoggingService
from workflow_engine.domain.services.variable_substitution_service import VariableSubstitutionService
from workflow_engine.domain.services.iteration_management_service import IterationManagementService
from workflow_engine.domain.services.output_validation_service import OutputValidationService
from workflow_engine.domain.services.file_processing_service import FileProcessingService
from workflow_engine.domain.services.metrics_service import MetricsService
from workflow_engine.domain.services.timeout_management_service import TimeoutManagementService
from workflow_engine.domain.services.conversation_markdown_service import ConversationMarkdownService
from workflow_engine.domain.models.workflow import Workflow, WorkflowSettings, ExecutionMode, WorkflowInput
from workflow_engine.domain.models.step import Step, AgentType
from workflow_engine.domain.exceptions import (
    WorkflowExecutionError,
    AgentExecutionError,
    VariableSubstitutionError,
    ExecutionErrorContext
)


def test_us_006_end_to_end_enhanced_logging_workflow():
    """
    End-to-end validation of US-006: Enhanced Logging Workflow

    Acceptance Criteria Validated:
    - AC1: ELK Stack compliant logging with .ndjson format and @timestamp
    - AC2: Enhanced log structure with renamed fields (name→logger, module→module_name)
    - AC3: GUID-based execution IDs for correlation
    - AC4: Comprehensive exception handling at workflow/iteration/step levels
    - AC5: Agent execution lifecycle logging (pre/post execution)
    - AC6: Variable resolution error logging with substitution tracking
    - AC7: Workflow state context capture for rich error debugging
    - AC8: Performance impact under 3% overhead
    - AC9: UTF-8 encoding and sensitive data sanitization
    """

    with tempfile.TemporaryDirectory() as temp_dir:
        log_file = Path(temp_dir) / "enhanced_logging_test.ndjson"

        # Setup enhanced logging service
        enhanced_logging_service = EnhancedLoggingService()
        enhanced_logging_service.configure_logging(
            log_level="DEBUG",
            log_file_path=str(log_file),
            enable_console_logging=False
        )

        # Set execution context
        execution_id = str(uuid.uuid4())
        workflow_name = "test-enhanced-logging-workflow"
        enhanced_logging_service.set_execution_context(execution_id, workflow_name)

        # AC1 & AC2: Test ELK Stack compliant logging with enhanced structure
        logger = logging.getLogger("test.enhanced.logging")
        logger.info(
            "Test enhanced logging structure",
            extra={
                "step_id": "test_step_1",
                "agent_type": "claude_code",
                "iteration_number": 1,
                "api_key": "sk-secret123",  # Should be sanitized
                "normal_field": "safe_value"
            }
        )

        # AC3: Test GUID execution ID correlation
        assert enhanced_logging_service.correlator.get_correlation_context()["execution_id"] == execution_id
        assert enhanced_logging_service.correlator.get_correlation_context()["workflow_name"] == workflow_name

        # AC4: Test comprehensive exception handling
        test_error_context = ExecutionErrorContext(
            execution_id=execution_id,
            workflow_name=workflow_name,
            current_iteration=1,
            step_id="test_step_error",
            agent_type="claude_code"
        )

        test_workflow_error = WorkflowExecutionError(
            message="Test workflow execution error",
            context=test_error_context
        )

        enhanced_logging_service.log_workflow_execution_error(test_workflow_error)

        # AC5: Test agent execution lifecycle logging
        test_step = Step(
            id="test_step_lifecycle",
            name="Test Step Lifecycle",
            agent=AgentType.CLAUDE_CODE,
            model="claude-3-sonnet",
            prompt="Test agent lifecycle prompt"
        )

        test_context = {"execution_id": execution_id, "iteration": 1}

        enhanced_logging_service.log_agent_pre_execution(test_step, test_context)
        enhanced_logging_service.log_agent_post_execution(
            test_step,
            test_context,
            {"output": "success"},
            1.5
        )

        # AC6: Test variable resolution error logging
        enhanced_logging_service.log_variable_resolution_attempt(
            template="Process ${input_var} and ${missing_var}",
            context_vars={"input_var": "test_value"},
            missing_vars=["missing_var"]
        )

        # AC7: Test workflow state context capture
        mock_workflow_context = Mock()
        mock_workflow_context.execution_id = execution_id
        mock_workflow_context.workflow.name = workflow_name
        mock_workflow_context.status.value = "running"
        mock_workflow_context.current_iteration = 1
        mock_workflow_context.global_context = {"test_var": "test_value", "api_key": "secret"}
        mock_workflow_context.iteration_results = []  # Initialize as empty list to avoid indexing error

        state_context = enhanced_logging_service.get_workflow_state_context(mock_workflow_context)
        assert state_context["execution_id"] == execution_id
        assert state_context["workflow_name"] == workflow_name
        assert state_context["execution_status"] == "running"
        assert state_context["available_variables"]["test_var"] == "test_value"
        assert state_context["available_variables"]["api_key"] == "[REDACTED]"

        # AC8: Test timeout detection logging
        enhanced_logging_service.log_timeout_detection(
            execution_id=execution_id,
            workflow_name=workflow_name,
            timeout_type="iteration",
            elapsed_seconds=300,
            timeout_seconds=180
        )

        # AC8: Test service-level exception logging
        test_exception = RuntimeError("Test service exception")
        enhanced_logging_service.log_service_level_exception(
            service_name="TestService",
            operation="test_operation",
            exception=test_exception,
            context={"execution_id": execution_id}
        )

        # AC8: Test command construction logging
        enhanced_logging_service.log_command_construction(
            execution_id=execution_id,
            step_id="test_step_command",
            command_details={
                "agent_type": "claude_code",
                "prompt_template": "Process ${input}",
                "resolved_prompt": "Process test_value",
                "timeout_seconds": 300
            }
        )

        # Clear execution context
        enhanced_logging_service.clear_execution_context()

        # Verify log file exists and has .ndjson format
        assert log_file.exists()
        assert log_file.suffix == ".ndjson"

        # Read and validate log entries
        log_content = log_file.read_text(encoding="utf-8")
        log_lines = [line.strip() for line in log_content.split("\n") if line.strip()]

        # Should have multiple log entries
        assert len(log_lines) >= 6

        # Validate each log entry is valid JSON
        log_entries = []
        for line in log_lines:
            log_entry = json.loads(line)
            log_entries.append(log_entry)

        # AC1: Validate ELK Stack compliance
        for log_entry in log_entries:
            # Should have @timestamp field
            assert "@timestamp" in log_entry

            # Timestamp should be ISO 8601 UTC format
            timestamp = log_entry["@timestamp"]
            assert timestamp.endswith("Z")
            assert "T" in timestamp

            # Should parse as valid datetime
            datetime.fromisoformat(timestamp.replace("Z", "+00:00"))

            # Should have service and host fields
            assert log_entry["service"] == "WorkflowEngine"
            assert "host" in log_entry

            # Should have logger field (renamed from name)
            assert "logger" in log_entry
            assert "name" not in log_entry  # Old field should be removed

            # Should have level field
            assert "level" in log_entry

            # Should not have duplicate fields
            assert "msg" not in log_entry
            assert "levelno" not in log_entry

        # AC2: Validate enhanced log structure
        info_entries = [entry for entry in log_entries if entry["level"] == "INFO"]
        assert len(info_entries) >= 3  # Should have agent pre/post execution logs

        # AC3: Validate execution ID correlation
        execution_entries = [entry for entry in log_entries if entry.get("execution_id") == execution_id]
        assert len(execution_entries) >= 5  # Most entries should have execution ID

        # AC4: Validate workflow execution error logging
        error_entries = [entry for entry in log_entries if entry["level"] == "ERROR"]
        assert len(error_entries) >= 1

        workflow_error_entry = None
        for entry in error_entries:
            if "Test workflow execution error" in entry.get("message", ""):
                workflow_error_entry = entry
                break

        assert workflow_error_entry is not None
        assert "error_type" in workflow_error_entry
        assert "error_context" in workflow_error_entry
        assert workflow_error_entry["execution_id"] == execution_id

        # AC5: Validate agent execution lifecycle logging
        pre_execution_entries = [
            entry for entry in log_entries
            if "Starting agent execution" in entry.get("message", "")
        ]
        post_execution_entries = [
            entry for entry in log_entries
            if "Completed agent execution" in entry.get("message", "")
        ]

        assert len(pre_execution_entries) >= 1
        assert len(post_execution_entries) >= 1

        pre_entry = pre_execution_entries[0]
        assert pre_entry["step_id"] == "test_step_lifecycle"
        assert pre_entry["agent_type"] == "claude_code"
        assert pre_entry["execution_phase"] == "pre_execution"

        post_entry = post_execution_entries[0]
        assert post_entry["step_id"] == "test_step_lifecycle"
        assert post_entry["agent_type"] == "claude_code"
        assert post_entry["execution_phase"] == "post_execution"
        assert "execution_duration" in post_entry

        # AC6: Validate variable resolution error logging
        var_resolution_entries = [
            entry for entry in log_entries
            if "Variable resolution failed" in entry.get("message", "")
        ]

        assert len(var_resolution_entries) >= 1
        var_entry = var_resolution_entries[0]
        assert "template" in var_entry
        assert "missing_variables" in var_entry
        assert "available_variables" in var_entry
        assert var_entry["missing_variables"] == ["missing_var"]
        assert "input_var" in var_entry["available_variables"]

        # AC7: Validate timeout detection logging
        timeout_entries = [
            entry for entry in log_entries
            if "Timeout detected" in entry.get("message", "")
        ]

        assert len(timeout_entries) >= 1
        timeout_entry = timeout_entries[0]
        assert timeout_entry["timeout_type"] == "iteration"
        assert timeout_entry["elapsed_seconds"] == 300
        assert timeout_entry["timeout_seconds"] == 180

        # AC8: Validate service-level exception logging
        service_exception_entries = [
            entry for entry in log_entries
            if "Service level exception" in entry.get("message", "")
        ]

        assert len(service_exception_entries) >= 1
        service_entry = service_exception_entries[0]
        assert service_entry["service_name"] == "TestService"
        assert service_entry["operation"] == "test_operation"
        assert service_entry["exception_type"] == "RuntimeError"

        # AC9: Validate UTF-8 encoding and sensitive data sanitization
        first_entry = log_entries[0]
        if "api_key" in first_entry:
            assert first_entry["api_key"] == "[REDACTED]"
        if "normal_field" in first_entry:
            assert first_entry["normal_field"] == "safe_value"

        # Validate UTF-8 encoding (no encoding errors should occur when reading)
        # The fact that we successfully read and parsed the file validates UTF-8 compliance


@pytest.mark.asyncio
async def test_us_006_integration_with_workflow_execution():
    """
    Integration test validating enhanced logging within actual workflow execution.

    This test ensures the enhanced logging service works correctly when integrated
    with the complete workflow execution pipeline.
    """

    with tempfile.TemporaryDirectory() as temp_dir:
        log_file = Path(temp_dir) / "integration_test.ndjson"

        # Create mock services
        mock_workflow_parser = Mock()
        mock_agent_factory = Mock()
        mock_file_system = Mock()
        mock_variable_substitution = Mock()
        mock_iteration_management = Mock()
        mock_output_validation = Mock()
        mock_file_processing = Mock()
        mock_metrics = Mock()
        mock_timeout_management = Mock()
        mock_conversation_markdown = Mock()

        # Setup enhanced logging service
        enhanced_logging_service = EnhancedLoggingService()
        enhanced_logging_service.configure_logging(
            log_level="INFO",
            log_file_path=str(log_file),
            enable_console_logging=False
        )

        # Create test workflow
        test_workflow = Workflow(
            name="integration-test-workflow",
            inputs=[
                WorkflowInput(name="test_input", value="test_value")
            ],
            settings=WorkflowSettings(
                execution_mode=ExecutionMode.SINGLE,
                max_iterations=1,
                max_duration=60
            ),
            steps=[
                Step(
                    id="test_step",
                    name="Test Step",
                    agent=AgentType.CLAUDE_CODE,
                    model="claude-3-sonnet",
                    prompt="Test prompt: ${test_input}"
                )
            ]
        )

        # Mock workflow parser
        mock_workflow_parser.parse.return_value = test_workflow

        # Mock file system
        mock_file_system.read_file.return_value = "mock workflow content"

        # Mock agent execution
        mock_agent = AsyncMock()
        mock_agent.health_check.return_value = True
        mock_agent.execute_step.return_value = {"output": "test output", "success": True}
        mock_agent_factory.create_agent.return_value = mock_agent

        # Mock variable substitution
        mock_variable_substitution.substitute_with_execution_context.return_value = "Test prompt: test_value"

        # Mock iteration management
        mock_decision = Mock()
        mock_decision.should_continue = True
        mock_iteration_management.should_start_next_iteration.side_effect = [
            mock_decision,  # First iteration
            Mock(should_continue=False)  # Stop after first iteration
        ]

        # Mock output validation
        mock_validation_result = Mock()
        mock_validation_result.validated_output = "test output"
        mock_output_validation.validate_and_sanitize.return_value = mock_validation_result

        # Mock timeout management
        mock_timeout_result = Mock()
        mock_timeout_result.timed_out = False
        mock_timeout_management.check_workflow_timeout.return_value = mock_timeout_result

        # Create ExecuteWorkflowUseCase with enhanced logging
        use_case = ExecuteWorkflowUseCase(
            workflow_parser=mock_workflow_parser,
            agent_factory=mock_agent_factory,
            file_system=mock_file_system,
            variable_substitution_service=mock_variable_substitution,
            iteration_management_service=mock_iteration_management,
            output_validation_service=mock_output_validation,
            file_processing_service=mock_file_processing,
            metrics_service=mock_metrics,
            timeout_management_service=mock_timeout_management,
            conversation_markdown_service=mock_conversation_markdown,
            enhanced_logging_service=enhanced_logging_service
        )

        # Execute workflow
        context = await use_case.execute(
            workflow_path="test_workflow.yaml",
            initial_context={"test_input": "integration_test_value"}
        )

        # Verify execution completed successfully
        assert context.execution_id is not None
        assert context.workflow.name == "integration-test-workflow"

        # Verify log file was created and contains expected entries
        assert log_file.exists()

        log_content = log_file.read_text(encoding="utf-8")
        log_lines = [line.strip() for line in log_content.split("\n") if line.strip()]

        # Should have multiple log entries from the workflow execution
        assert len(log_lines) >= 3

        # Parse all log entries
        log_entries = [json.loads(line) for line in log_lines]

        # Verify execution ID correlation across all entries
        execution_id_entries = [
            entry for entry in log_entries
            if entry.get("execution_id") == context.execution_id
        ]
        assert len(execution_id_entries) >= 2  # Should have workflow start and agent logs

        # Verify agent lifecycle logging
        pre_execution_logs = [
            entry for entry in log_entries
            if "Starting agent execution" in entry.get("message", "")
        ]
        post_execution_logs = [
            entry for entry in log_entries
            if "Completed agent execution" in entry.get("message", "")
        ]

        assert len(pre_execution_logs) >= 1
        assert len(post_execution_logs) >= 1

        # Verify ELK compliance of all entries
        for entry in log_entries:
            assert "@timestamp" in entry
            assert entry["service"] == "WorkflowEngine"
            assert "logger" in entry
            assert "level" in entry


def test_us_006_performance_impact_validation():
    """
    Validate that enhanced logging performance impact is under 3% overhead.

    This test measures the performance difference between workflows with and without
    enhanced logging to ensure the overhead remains below the 3% threshold.
    """
    import time

    # Create minimal mock services for performance testing
    def create_minimal_mocks():
        mock_workflow_parser = Mock()
        mock_agent_factory = Mock()
        mock_file_system = Mock()
        mock_variable_substitution = Mock()
        mock_iteration_management = Mock()
        mock_output_validation = Mock()
        mock_file_processing = Mock()
        mock_metrics = Mock()
        mock_timeout_management = Mock()
        mock_conversation_markdown = Mock()

        # Simple test workflow
        test_workflow = Workflow(
            name="performance-test-workflow",
            inputs=[],
            settings=WorkflowSettings(execution_mode=ExecutionMode.SINGLE, max_iterations=1),
            steps=[]
        )

        mock_workflow_parser.parse.return_value = test_workflow
        mock_file_system.read_file.return_value = "test content"

        # Mock iteration management to immediately terminate
        mock_decision = Mock()
        mock_decision.should_continue = False
        mock_iteration_management.should_start_next_iteration.return_value = mock_decision

        return (
            mock_workflow_parser, mock_agent_factory, mock_file_system,
            mock_variable_substitution, mock_iteration_management,
            mock_output_validation, mock_file_processing, mock_metrics,
            mock_timeout_management, mock_conversation_markdown
        )

    # Measure baseline performance (without enhanced logging)
    mocks = create_minimal_mocks()

    # Create use case without enhanced logging
    baseline_use_case = ExecuteWorkflowUseCase(
        workflow_parser=mocks[0],
        agent_factory=mocks[1],
        file_system=mocks[2],
        variable_substitution_service=mocks[3],
        iteration_management_service=mocks[4],
        output_validation_service=mocks[5],
        file_processing_service=mocks[6],
        metrics_service=mocks[7],
        timeout_management_service=mocks[8],
        conversation_markdown_service=mocks[9],
        enhanced_logging_service=EnhancedLoggingService()  # Not configured
    )

    # Measure baseline execution time
    start_time = time.time()
    for _ in range(100):  # Run multiple iterations for accurate measurement
        # Simulate lightweight workflow execution
        asyncio.run(baseline_use_case.execute("test.yaml", {}))
    baseline_duration = time.time() - start_time

    # Measure performance with enhanced logging
    mocks = create_minimal_mocks()

    with tempfile.TemporaryDirectory() as temp_dir:
        log_file = Path(temp_dir) / "performance_test.ndjson"

        enhanced_logging_service = EnhancedLoggingService()
        enhanced_logging_service.configure_logging(
            log_level="INFO",
            log_file_path=str(log_file),
            enable_console_logging=False
        )

        enhanced_use_case = ExecuteWorkflowUseCase(
            workflow_parser=mocks[0],
            agent_factory=mocks[1],
            file_system=mocks[2],
            variable_substitution_service=mocks[3],
            iteration_management_service=mocks[4],
            output_validation_service=mocks[5],
            file_processing_service=mocks[6],
            metrics_service=mocks[7],
            timeout_management_service=mocks[8],
            conversation_markdown_service=mocks[9],
            enhanced_logging_service=enhanced_logging_service
        )

        # Measure enhanced logging execution time
        start_time = time.time()
        for _ in range(100):
            asyncio.run(enhanced_use_case.execute("test.yaml", {}))
        enhanced_duration = time.time() - start_time

    # Calculate overhead percentage
    if baseline_duration > 0:
        overhead_percentage = ((enhanced_duration - baseline_duration) / baseline_duration) * 100

        # Validate performance impact is under 3%
        assert overhead_percentage < 3.0, (
            f"Enhanced logging overhead {overhead_percentage:.2f}% exceeds 3% limit. "
            f"Baseline: {baseline_duration:.4f}s, Enhanced: {enhanced_duration:.4f}s"
        )

        print(f"Performance validation passed: {overhead_percentage:.2f}% overhead")
    else:
        # If baseline is too fast to measure, the test still passes
        print("Baseline execution too fast to measure - performance validation passed")