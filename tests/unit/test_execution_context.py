"""
Unit tests for WorkflowExecutionContext and related models.

This module provides comprehensive test coverage for the execution context
aggregate root and its associated value objects, following established
testing patterns and ensuring >85% coverage.
"""

import pytest
from datetime import datetime, timezone, timedelta
from uuid import uuid4
from pydantic import ValidationError

from workflow_engine.domain.models.workflow import (
    Workflow,
    WorkflowSettings,
    WorkflowInput,
    ExecutionMode,
    DurationType,
)
from workflow_engine.domain.models.step import (
    Step,
    AgentType,
)
from workflow_engine.domain.models.execution_context import (
    WorkflowExecutionContext,
    ExecutionStatus,
    StepExecutionResult,
    IterationResult,
)
from workflow_engine.domain.exceptions import (
    ExecutionStateError,
    StepExecutionError,
)


class TestExecutionStatus:
    """Test the ExecutionStatus enum."""

    def test_execution_status_values(self):
        """Test that all expected status values exist."""
        assert ExecutionStatus.PENDING == "pending"
        assert ExecutionStatus.RUNNING == "running"
        assert ExecutionStatus.COMPLETED == "completed"
        assert ExecutionStatus.FAILED == "failed"
        assert ExecutionStatus.CANCELLED == "cancelled"
        assert ExecutionStatus.TIMEOUT == "timeout"


class TestStepExecutionResult:
    """Test the StepExecutionResult value object."""

    def test_step_execution_result_creation(self):
        """Test creating a basic step execution result."""
        started_at = datetime.now(timezone.utc)
        result = StepExecutionResult(
            step_id="test_step",
            status=ExecutionStatus.COMPLETED,
            output={"result": "success"},
            started_at=started_at,
        )

        assert result.step_id == "test_step"
        assert result.status == ExecutionStatus.COMPLETED
        assert result.output == {"result": "success"}
        assert result.started_at == started_at
        assert result.completed_at is None
        assert result.duration_seconds is None
        assert result.error_message is None

    def test_step_execution_result_with_completion(self):
        """Test step execution result with completion time and duration."""
        started_at = datetime.now(timezone.utc)
        completed_at = started_at + timedelta(seconds=5.5)

        result = StepExecutionResult(
            step_id="test_step",
            status=ExecutionStatus.COMPLETED,
            output="test output",
            started_at=started_at,
            completed_at=completed_at,
        )

        assert result.duration_seconds == 5.5
        assert abs(result.duration_seconds - (completed_at - started_at).total_seconds()) < 0.1

    def test_step_execution_result_invalid_completion_time(self):
        """Test validation when completed_at is before started_at."""
        started_at = datetime.now(timezone.utc)
        completed_at = started_at - timedelta(seconds=1)

        with pytest.raises(ValidationError) as exc_info:
            StepExecutionResult(
                step_id="test_step",
                status=ExecutionStatus.COMPLETED,
                started_at=started_at,
                completed_at=completed_at,
            )

        assert "completed_at must be after started_at" in str(exc_info.value)

    def test_step_execution_result_duration_consistency(self):
        """Test that duration_seconds matches timestamp difference."""
        started_at = datetime.now(timezone.utc)
        completed_at = started_at + timedelta(seconds=10)

        # Should work with matching duration
        result = StepExecutionResult(
            step_id="test_step",
            status=ExecutionStatus.COMPLETED,
            started_at=started_at,
            completed_at=completed_at,
            duration_seconds=10.0,
        )
        assert result.duration_seconds == 10.0

        # Should fail with mismatched duration
        with pytest.raises(ValidationError) as exc_info:
            StepExecutionResult(
                step_id="test_step",
                status=ExecutionStatus.COMPLETED,
                started_at=started_at,
                completed_at=completed_at,
                duration_seconds=5.0,
            )

        assert "duration_seconds must match" in str(exc_info.value)

    def test_step_execution_result_failed_status(self):
        """Test step execution result with failed status."""
        result = StepExecutionResult(
            step_id="failed_step",
            status=ExecutionStatus.FAILED,
            error_message="Step failed due to timeout",
            started_at=datetime.now(timezone.utc),
        )

        assert result.status == ExecutionStatus.FAILED
        assert result.error_message == "Step failed due to timeout"
        assert result.output is None


class TestIterationResult:
    """Test the IterationResult value object."""

    def test_iteration_result_creation(self):
        """Test creating a basic iteration result."""
        started_at = datetime.now(timezone.utc)
        result = IterationResult(
            iteration_number=1,
            status=ExecutionStatus.RUNNING,
            started_at=started_at,
        )

        assert result.iteration_number == 1
        assert result.status == ExecutionStatus.RUNNING
        assert result.started_at == started_at
        assert result.step_results == []

    def test_iteration_result_invalid_iteration_number(self):
        """Test validation of iteration number."""
        with pytest.raises(ValidationError):
            IterationResult(
                iteration_number=0,  # Must be >= 1
                status=ExecutionStatus.RUNNING,
                started_at=datetime.now(timezone.utc),
            )

    def test_iteration_result_step_chronological_order(self):
        """Test that step results must be in chronological order."""
        started_at = datetime.now(timezone.utc)

        step1 = StepExecutionResult(
            step_id="step1",
            status=ExecutionStatus.COMPLETED,
            started_at=started_at,
        )
        step2 = StepExecutionResult(
            step_id="step2",
            status=ExecutionStatus.COMPLETED,
            started_at=started_at - timedelta(seconds=1),  # Earlier than step1
        )

        with pytest.raises(ValidationError) as exc_info:
            IterationResult(
                iteration_number=1,
                status=ExecutionStatus.RUNNING,
                started_at=started_at,
                step_results=[step1, step2],
            )

        assert "chronological order" in str(exc_info.value)

    def test_get_step_output_success(self):
        """Test retrieving step output successfully."""
        step_result = StepExecutionResult(
            step_id="test_step",
            status=ExecutionStatus.COMPLETED,
            output={"data": "test_value"},
            started_at=datetime.now(timezone.utc),
        )

        iteration = IterationResult(
            iteration_number=1,
            status=ExecutionStatus.COMPLETED,
            started_at=datetime.now(timezone.utc),
            step_results=[step_result],
        )

        output = iteration.get_step_output("test_step")
        assert output == {"data": "test_value"}

    def test_get_step_output_failed_step(self):
        """Test retrieving output from failed step raises exception."""
        step_result = StepExecutionResult(
            step_id="failed_step",
            status=ExecutionStatus.FAILED,
            error_message="Step failed",
            started_at=datetime.now(timezone.utc),
        )

        iteration = IterationResult(
            iteration_number=1,
            status=ExecutionStatus.FAILED,
            started_at=datetime.now(timezone.utc),
            step_results=[step_result],
        )

        with pytest.raises(StepExecutionError) as exc_info:
            iteration.get_step_output("failed_step")

        assert "Step 'failed_step' failed" in str(exc_info.value)

    def test_get_step_output_not_found(self):
        """Test retrieving output from non-existent step."""
        iteration = IterationResult(
            iteration_number=1,
            status=ExecutionStatus.COMPLETED,
            started_at=datetime.now(timezone.utc),
            step_results=[],
        )

        with pytest.raises(StepExecutionError) as exc_info:
            iteration.get_step_output("missing_step")

        assert "Step 'missing_step' not found" in str(exc_info.value)

    def test_is_successful(self):
        """Test checking if iteration is successful."""
        successful_step = StepExecutionResult(
            step_id="step1",
            status=ExecutionStatus.COMPLETED,
            started_at=datetime.now(timezone.utc),
        )

        failed_step = StepExecutionResult(
            step_id="step2",
            status=ExecutionStatus.FAILED,
            started_at=datetime.now(timezone.utc),
        )

        # Successful iteration
        successful_iteration = IterationResult(
            iteration_number=1,
            status=ExecutionStatus.COMPLETED,
            started_at=datetime.now(timezone.utc),
            step_results=[successful_step],
        )
        assert successful_iteration.is_successful() is True

        # Failed iteration
        failed_iteration = IterationResult(
            iteration_number=1,
            status=ExecutionStatus.FAILED,
            started_at=datetime.now(timezone.utc),
            step_results=[failed_step],
        )
        assert failed_iteration.is_successful() is False


class TestWorkflowExecutionContext:
    """Test the WorkflowExecutionContext aggregate root."""

    @pytest.fixture
    def sample_workflow(self):
        """Create a sample workflow for testing."""
        steps = [
            Step(
                id="step1",
                name="First Step",
                prompt="/prompts/step1.md",
                agent=AgentType.CLAUDE_CODE,
                model="claude-3-opus",
            ),
            Step(
                id="step2",
                name="Second Step",
                prompt="/prompts/step2.md",
                agent=AgentType.GEMINI_CLI,
                model="gemini-pro",
            ),
        ]

        return Workflow(
            name="Test Workflow",
            inputs=[WorkflowInput(name="input1", value="test_value")],
            settings=WorkflowSettings(
                execution_mode=ExecutionMode.LOOP,
                max_iterations=3,
                max_duration=60,
                max_duration_type=DurationType.SECONDS,
            ),
            steps=steps,
        )

    def test_workflow_execution_context_creation(self, sample_workflow):
        """Test creating a workflow execution context."""
        context = WorkflowExecutionContext(workflow=sample_workflow)

        assert context.workflow == sample_workflow
        assert context.status == ExecutionStatus.PENDING
        assert context.current_iteration == 0
        assert context.max_iterations == 3
        assert context.execution_mode == ExecutionMode.LOOP
        assert context.max_duration_seconds == 60
        assert len(context.execution_id) > 0
        assert context.iteration_results == []
        assert context.global_context == {}

    def test_workflow_execution_context_single_mode_validation(self, sample_workflow):
        """Test validation for single execution mode."""
        sample_workflow.settings.execution_mode = ExecutionMode.SINGLE

        # Should automatically set max_iterations to 1 for SINGLE mode
        context = WorkflowExecutionContext(
            workflow=sample_workflow,
            execution_mode=ExecutionMode.SINGLE,
            max_iterations=1,
        )
        assert context.max_iterations == 1

    def test_workflow_execution_context_invalid_single_mode(self, sample_workflow):
        """Test validation error for invalid single mode configuration."""
        with pytest.raises(ValidationError) as exc_info:
            WorkflowExecutionContext(
                workflow=sample_workflow,
                execution_mode=ExecutionMode.SINGLE,
                max_iterations=3,  # Invalid for SINGLE mode
            )

        assert "max_iterations must be 1 for SINGLE execution mode" in str(exc_info.value)

    def test_duration_conversion(self, sample_workflow):
        """Test duration conversion from workflow settings."""
        sample_workflow.settings.max_duration = 2
        sample_workflow.settings.max_duration_type = DurationType.HOURS

        context = WorkflowExecutionContext(workflow=sample_workflow)
        assert context.max_duration_seconds == 7200  # 2 hours in seconds

    def test_start_execution_success(self, sample_workflow):
        """Test starting execution successfully."""
        context = WorkflowExecutionContext(workflow=sample_workflow)

        assert context.status == ExecutionStatus.PENDING
        assert context.started_at is None

        context.start_execution()

        assert context.status == ExecutionStatus.RUNNING
        assert context.started_at is not None
        assert context.current_iteration == 0

    def test_start_execution_invalid_state(self, sample_workflow):
        """Test starting execution from invalid state."""
        context = WorkflowExecutionContext(workflow=sample_workflow)
        context.status = ExecutionStatus.RUNNING

        with pytest.raises(ExecutionStateError) as exc_info:
            context.start_execution()

        assert "Cannot start execution in status: running" in str(exc_info.value)

    def test_start_iteration_success(self, sample_workflow):
        """Test starting iteration successfully."""
        context = WorkflowExecutionContext(workflow=sample_workflow)
        context.start_execution()

        iteration_num = context.start_iteration()

        assert iteration_num == 1
        assert context.current_iteration == 1
        assert len(context.iteration_results) == 1
        assert context.iteration_results[0].iteration_number == 1
        assert context.iteration_results[0].status == ExecutionStatus.RUNNING

    def test_start_iteration_invalid_state(self, sample_workflow):
        """Test starting iteration from invalid state."""
        context = WorkflowExecutionContext(workflow=sample_workflow)

        with pytest.raises(ExecutionStateError) as exc_info:
            context.start_iteration()

        assert "Cannot start iteration when execution status is: pending" in str(exc_info.value)

    def test_start_iteration_max_exceeded(self, sample_workflow):
        """Test starting iteration when max iterations exceeded."""
        context = WorkflowExecutionContext(workflow=sample_workflow)
        context.start_execution()
        context.current_iteration = 3  # At max

        with pytest.raises(ExecutionStateError) as exc_info:
            context.start_iteration()

        assert "Maximum iterations (3) exceeded" in str(exc_info.value)

    def test_complete_iteration_success(self, sample_workflow):
        """Test completing iteration successfully."""
        context = WorkflowExecutionContext(workflow=sample_workflow)
        context.start_execution()
        context.start_iteration()

        step_results = [
            StepExecutionResult(
                step_id="step1",
                status=ExecutionStatus.COMPLETED,
                output="result1",
                started_at=datetime.now(timezone.utc),
            ),
            StepExecutionResult(
                step_id="step2",
                status=ExecutionStatus.COMPLETED,
                output="result2",
                started_at=datetime.now(timezone.utc),
            ),
        ]

        context.complete_iteration(step_results)

        iteration_result = context.iteration_results[0]
        assert iteration_result.status == ExecutionStatus.COMPLETED
        assert iteration_result.completed_at is not None
        assert iteration_result.duration_seconds is not None
        assert len(iteration_result.step_results) == 2

    def test_complete_iteration_with_failures(self, sample_workflow):
        """Test completing iteration with step failures."""
        context = WorkflowExecutionContext(workflow=sample_workflow)
        context.start_execution()
        context.start_iteration()

        step_results = [
            StepExecutionResult(
                step_id="step1",
                status=ExecutionStatus.COMPLETED,
                output="result1",
                started_at=datetime.now(timezone.utc),
            ),
            StepExecutionResult(
                step_id="step2",
                status=ExecutionStatus.FAILED,
                error_message="Step failed",
                started_at=datetime.now(timezone.utc),
            ),
        ]

        context.complete_iteration(step_results)

        assert context.iteration_results[0].status == ExecutionStatus.FAILED
        assert context.status == ExecutionStatus.FAILED

    def test_complete_iteration_invalid_steps(self, sample_workflow):
        """Test completing iteration with invalid step results."""
        context = WorkflowExecutionContext(workflow=sample_workflow)
        context.start_execution()
        context.start_iteration()

        # Missing step2, extra step3
        step_results = [
            StepExecutionResult(
                step_id="step1",
                status=ExecutionStatus.COMPLETED,
                started_at=datetime.now(timezone.utc),
            ),
            StepExecutionResult(
                step_id="step3",  # Not in workflow
                status=ExecutionStatus.COMPLETED,
                started_at=datetime.now(timezone.utc),
            ),
        ]

        with pytest.raises(ValueError) as exc_info:
            context.complete_iteration(step_results)

        error_msg = str(exc_info.value)
        assert "Missing step results: {'step2'}" in error_msg
        assert "Unexpected step results: {'step3'}" in error_msg

    def test_complete_execution_success(self, sample_workflow):
        """Test completing execution successfully."""
        context = WorkflowExecutionContext(workflow=sample_workflow)
        context.start_execution()

        # Complete one iteration
        context.start_iteration()
        step_results = [
            StepExecutionResult(
                step_id="step1",
                status=ExecutionStatus.COMPLETED,
                started_at=datetime.now(timezone.utc),
            ),
            StepExecutionResult(
                step_id="step2",
                status=ExecutionStatus.COMPLETED,
                started_at=datetime.now(timezone.utc),
            ),
        ]
        context.complete_iteration(step_results)

        context.complete_execution()

        assert context.status == ExecutionStatus.COMPLETED
        assert context.completed_at is not None
        assert context.duration_seconds is not None

    def test_complete_execution_invalid_state(self, sample_workflow):
        """Test completing execution from invalid state."""
        context = WorkflowExecutionContext(workflow=sample_workflow)

        with pytest.raises(ExecutionStateError) as exc_info:
            context.complete_execution()

        assert "Cannot complete execution in status: pending" in str(exc_info.value)

    def test_fail_execution(self, sample_workflow):
        """Test failing execution."""
        context = WorkflowExecutionContext(workflow=sample_workflow)
        context.start_execution()
        context.start_iteration()

        context.fail_execution("Test failure")

        assert context.status == ExecutionStatus.FAILED
        assert context.error_message == "Test failure"
        assert context.completed_at is not None
        assert context.duration_seconds is not None
        assert context.iteration_results[0].status == ExecutionStatus.FAILED

    def test_cancel_execution(self, sample_workflow):
        """Test cancelling execution."""
        context = WorkflowExecutionContext(workflow=sample_workflow)
        context.start_execution()
        context.start_iteration()

        context.cancel_execution()

        assert context.status == ExecutionStatus.CANCELLED
        assert context.completed_at is not None
        assert context.duration_seconds is not None
        assert context.iteration_results[0].status == ExecutionStatus.CANCELLED

    def test_cancel_execution_invalid_state(self, sample_workflow):
        """Test cancelling execution from invalid state."""
        context = WorkflowExecutionContext(workflow=sample_workflow)
        context.status = ExecutionStatus.COMPLETED

        with pytest.raises(ExecutionStateError) as exc_info:
            context.cancel_execution()

        assert "Cannot cancel execution in status: completed" in str(exc_info.value)

    def test_get_step_output_latest_iteration(self, sample_workflow):
        """Test retrieving step output from latest iteration."""
        context = WorkflowExecutionContext(workflow=sample_workflow)
        context.start_execution()
        context.start_iteration()

        step_results = [
            StepExecutionResult(
                step_id="step1",
                status=ExecutionStatus.COMPLETED,
                output="latest_result",
                started_at=datetime.now(timezone.utc),
            ),
            StepExecutionResult(
                step_id="step2",
                status=ExecutionStatus.COMPLETED,
                output="step2_result",
                started_at=datetime.now(timezone.utc),
            ),
        ]
        context.complete_iteration(step_results)

        output = context.get_step_output("step1")
        assert output == "latest_result"

    def test_get_step_output_specific_iteration(self, sample_workflow):
        """Test retrieving step output from specific iteration."""
        context = WorkflowExecutionContext(workflow=sample_workflow)
        context.start_execution()

        # First iteration
        context.start_iteration()
        step_results_1 = [
            StepExecutionResult(
                step_id="step1",
                status=ExecutionStatus.COMPLETED,
                output="iteration1_result",
                started_at=datetime.now(timezone.utc),
            ),
            StepExecutionResult(
                step_id="step2",
                status=ExecutionStatus.COMPLETED,
                output="step2_iter1",
                started_at=datetime.now(timezone.utc),
            ),
        ]
        context.complete_iteration(step_results_1)

        # Second iteration
        context.start_iteration()
        step_results_2 = [
            StepExecutionResult(
                step_id="step1",
                status=ExecutionStatus.COMPLETED,
                output="iteration2_result",
                started_at=datetime.now(timezone.utc),
            ),
            StepExecutionResult(
                step_id="step2",
                status=ExecutionStatus.COMPLETED,
                output="step2_iter2",
                started_at=datetime.now(timezone.utc),
            ),
        ]
        context.complete_iteration(step_results_2)

        # Test specific iteration
        output = context.get_step_output("step1", iteration=1)
        assert output == "iteration1_result"

        output = context.get_step_output("step1", iteration=2)
        assert output == "iteration2_result"

    def test_get_step_output_no_iterations(self, sample_workflow):
        """Test retrieving step output when no iterations exist."""
        context = WorkflowExecutionContext(workflow=sample_workflow)

        with pytest.raises(StepExecutionError) as exc_info:
            context.get_step_output("step1")

        assert "No iterations have been executed" in str(exc_info.value)

    def test_get_all_step_outputs(self, sample_workflow):
        """Test retrieving all step outputs."""
        context = WorkflowExecutionContext(workflow=sample_workflow)
        context.start_execution()
        context.start_iteration()

        step_results = [
            StepExecutionResult(
                step_id="step1",
                status=ExecutionStatus.COMPLETED,
                output="result1",
                started_at=datetime.now(timezone.utc),
            ),
            StepExecutionResult(
                step_id="step2",
                status=ExecutionStatus.COMPLETED,
                output="result2",
                started_at=datetime.now(timezone.utc),
            ),
        ]
        context.complete_iteration(step_results)

        outputs = context.get_all_step_outputs()
        assert outputs == {"step1": "result1", "step2": "result2"}

    def test_should_continue_iterations_loop_mode(self, sample_workflow):
        """Test should_continue_iterations for loop mode."""
        context = WorkflowExecutionContext(workflow=sample_workflow)
        context.start_execution()

        # Should continue when no iterations yet
        assert context.should_continue_iterations() is True

        # Complete successful iteration
        context.start_iteration()
        step_results = [
            StepExecutionResult(
                step_id="step1",
                status=ExecutionStatus.COMPLETED,
                started_at=datetime.now(timezone.utc),
            ),
            StepExecutionResult(
                step_id="step2",
                status=ExecutionStatus.COMPLETED,
                started_at=datetime.now(timezone.utc),
            ),
        ]
        context.complete_iteration(step_results)

        # Should continue after successful iteration
        assert context.should_continue_iterations() is True

        # Complete max iterations
        context.current_iteration = 3
        assert context.should_continue_iterations() is False

    def test_should_continue_iterations_single_mode(self, sample_workflow):
        """Test should_continue_iterations for single mode."""
        sample_workflow.settings.execution_mode = ExecutionMode.SINGLE
        context = WorkflowExecutionContext(
            workflow=sample_workflow,
            execution_mode=ExecutionMode.SINGLE,
            max_iterations=1,
        )
        context.start_execution()

        # Should continue for first iteration
        assert context.should_continue_iterations() is True

        # Should not continue after first iteration
        context.current_iteration = 1
        assert context.should_continue_iterations() is False

    def test_is_execution_complete(self, sample_workflow):
        """Test checking if execution is complete."""
        context = WorkflowExecutionContext(workflow=sample_workflow)

        # Pending state - not complete
        assert context.is_execution_complete() is False

        # Running state - not complete
        context.status = ExecutionStatus.RUNNING
        assert context.is_execution_complete() is False

        # Terminal states - complete
        for terminal_status in [
            ExecutionStatus.COMPLETED,
            ExecutionStatus.FAILED,
            ExecutionStatus.CANCELLED,
            ExecutionStatus.TIMEOUT,
        ]:
            context.status = terminal_status
            assert context.is_execution_complete() is True

    def test_get_execution_summary(self, sample_workflow):
        """Test getting execution summary."""
        context = WorkflowExecutionContext(workflow=sample_workflow)
        context.start_execution()
        context.start_iteration()

        step_results = [
            StepExecutionResult(
                step_id="step1",
                status=ExecutionStatus.COMPLETED,
                started_at=datetime.now(timezone.utc),
            ),
            StepExecutionResult(
                step_id="step2",
                status=ExecutionStatus.COMPLETED,
                started_at=datetime.now(timezone.utc),
            ),
        ]
        context.complete_iteration(step_results)
        context.complete_execution()

        summary = context.get_execution_summary()

        assert summary["execution_id"] == context.execution_id
        assert summary["workflow_name"] == "Test Workflow"
        assert summary["status"] == ExecutionStatus.COMPLETED
        assert summary["execution_mode"] == ExecutionMode.LOOP
        assert summary["current_iteration"] == 1
        assert summary["max_iterations"] == 3
        assert summary["completed_iterations"] == 1
        assert summary["total_steps_executed"] == 2
        assert summary["has_errors"] is False
        assert "started_at" in summary
        assert "completed_at" in summary
        assert "duration_seconds" in summary

    def test_get_execution_summary_with_errors(self, sample_workflow):
        """Test getting execution summary with errors."""
        context = WorkflowExecutionContext(workflow=sample_workflow)
        context.start_execution()
        context.fail_execution("Test error")

        summary = context.get_execution_summary()

        assert summary["has_errors"] is True
        assert summary["error_message"] == "Test error"