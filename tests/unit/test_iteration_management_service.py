"""
Test suite for IterationManagementService domain service.

Tests the business logic for managing workflow iteration lifecycle,
termination conditions, timeout handling, and failure recovery.
"""

import pytest
from datetime import datetime, timezone, timedelta
from unittest.mock import Mock, patch
from typing import List, Dict, Any

from workflow_engine.domain.services.iteration_management_service import (
    IterationManagementService,
    IterationDecision,
    IterationDecisionReason,
    TerminationCondition,
    ResourceConstraints,
)
from workflow_engine.domain.models.execution_context import (
    WorkflowExecutionContext,
    ExecutionStatus,
    IterationResult,
    StepExecutionResult,
)
from workflow_engine.domain.models.workflow import (
    Workflow,
    WorkflowSettings,
    ExecutionMode,
    DurationType,
)
from workflow_engine.domain.models.step import Step, AgentType
from workflow_engine.domain.exceptions import (
    WorkflowDomainError,
    ExecutionTimeoutError,
    ExecutionStateError,
)


# Common fixtures for all tests
@pytest.fixture
def service() -> IterationManagementService:
    """Create an IterationManagementService instance."""
    return IterationManagementService()

@pytest.fixture
def basic_workflow() -> Workflow:
    """Create a basic workflow for testing."""
    return Workflow(
        name="test_workflow",
        inputs=[],
        settings=WorkflowSettings(
            execution_mode=ExecutionMode.LOOP,
            max_iterations=3,
            max_duration=60,
            max_duration_type=DurationType.SECONDS
        ),
        steps=[
            Step(
                id="step1",
                name="Test Step 1",
                prompt="Test prompt",
                agent=AgentType.CLAUDE_CODE,
                model="claude-3-sonnet"
            )
        ]
    )

@pytest.fixture
def execution_context(basic_workflow: Workflow) -> WorkflowExecutionContext:
    """Create a WorkflowExecutionContext for testing."""
    context = WorkflowExecutionContext(workflow=basic_workflow)
    context.start_execution()
    return context

@pytest.fixture
def resource_constraints() -> ResourceConstraints:
    """Create resource constraints for testing."""
    return ResourceConstraints(
        max_memory_mb=512,
        max_cpu_percent=80.0,
        max_concurrent_steps=5
    )


class TestIterationManagementService:
    """Test suite for IterationManagementService."""
    pass


class TestIterationDecisionLogic:
    """Test iteration decision logic."""

    def test_should_start_first_iteration_for_single_mode(self, service: IterationManagementService, execution_context: WorkflowExecutionContext):
        """Test that first iteration should start for SINGLE execution mode."""
        execution_context.workflow.settings.execution_mode = ExecutionMode.SINGLE
        execution_context.workflow.settings.max_iterations = 1
        execution_context.execution_mode = ExecutionMode.SINGLE
        execution_context.max_iterations = 1

        decision = service.should_start_next_iteration(execution_context)

        assert decision.should_continue is True
        assert decision.reason == IterationDecisionReason.FIRST_ITERATION
        assert decision.next_iteration_number == 1

    def test_should_not_continue_after_single_iteration(self, service: IterationManagementService, execution_context: WorkflowExecutionContext):
        """Test that no more iterations should run after first iteration in SINGLE mode."""
        execution_context.workflow.settings.execution_mode = ExecutionMode.SINGLE
        execution_context.workflow.settings.max_iterations = 1
        execution_context.execution_mode = ExecutionMode.SINGLE
        execution_context.max_iterations = 1

        # Complete first iteration
        execution_context.start_iteration()
        step_results = [
            StepExecutionResult(
                step_id="step1",
                status=ExecutionStatus.COMPLETED,
                started_at=datetime.now(timezone.utc),
                completed_at=datetime.now(timezone.utc),
                output="test output"
            )
        ]
        execution_context.complete_iteration(step_results)

        decision = service.should_start_next_iteration(execution_context)

        assert decision.should_continue is False
        assert decision.reason == IterationDecisionReason.MAX_ITERATIONS_REACHED

    def test_should_continue_loop_mode_under_max_iterations(self, service: IterationManagementService, execution_context: WorkflowExecutionContext):
        """Test that iterations should continue in LOOP mode when under max iterations."""
        # Complete first iteration successfully
        execution_context.start_iteration()
        step_results = [
            StepExecutionResult(
                step_id="step1",
                status=ExecutionStatus.COMPLETED,
                started_at=datetime.now(timezone.utc),
                completed_at=datetime.now(timezone.utc),
                output="test output"
            )
        ]
        execution_context.complete_iteration(step_results)

        decision = service.should_start_next_iteration(execution_context)

        assert decision.should_continue is True
        assert decision.reason == IterationDecisionReason.CONTINUE_LOOP
        assert decision.next_iteration_number == 2

    def test_should_stop_at_max_iterations(self, service: IterationManagementService, execution_context: WorkflowExecutionContext):
        """Test that iterations should stop when max iterations reached."""
        # Complete 3 iterations (max_iterations = 3)
        for i in range(3):
            execution_context.start_iteration()
            step_results = [
                StepExecutionResult(
                    step_id="step1",
                    status=ExecutionStatus.COMPLETED,
                    started_at=datetime.now(timezone.utc),
                    completed_at=datetime.now(timezone.utc),
                    output=f"output {i+1}"
                )
            ]
            execution_context.complete_iteration(step_results)

        decision = service.should_start_next_iteration(execution_context)

        assert decision.should_continue is False
        assert decision.reason == IterationDecisionReason.MAX_ITERATIONS_REACHED

    def test_should_stop_after_failed_iteration(self, service: IterationManagementService, execution_context: WorkflowExecutionContext):
        """Test that iterations should stop after a failed iteration."""
        execution_context.start_iteration()
        step_results = [
            StepExecutionResult(
                step_id="step1",
                status=ExecutionStatus.FAILED,
                started_at=datetime.now(timezone.utc),
                completed_at=datetime.now(timezone.utc),
                error_message="Step failed"
            )
        ]
        execution_context.complete_iteration(step_results)

        # When iteration fails, execution context status becomes FAILED,
        # so the decision should be EXECUTION_NOT_RUNNING rather than PREVIOUS_ITERATION_FAILED
        decision = service.should_start_next_iteration(execution_context)

        assert decision.should_continue is False
        assert decision.reason == IterationDecisionReason.EXECUTION_NOT_RUNNING

    def test_should_stop_when_execution_not_running(self, service: IterationManagementService, execution_context: WorkflowExecutionContext):
        """Test that iterations should not start when execution is not running."""
        execution_context.status = ExecutionStatus.COMPLETED

        decision = service.should_start_next_iteration(execution_context)

        assert decision.should_continue is False
        assert decision.reason == IterationDecisionReason.EXECUTION_NOT_RUNNING


class TestTimeoutHandling:
    """Test timeout and duration constraint handling."""

    def test_should_timeout_when_max_duration_exceeded(self, service: IterationManagementService, execution_context: WorkflowExecutionContext):
        """Test that execution should timeout when max duration is exceeded."""
        # Set started time to exceed max duration
        execution_context.started_at = datetime.now(timezone.utc) - timedelta(seconds=120)  # 2 minutes ago
        execution_context.max_duration_seconds = 60  # 1 minute max

        decision = service.should_start_next_iteration(execution_context)

        assert decision.should_continue is False
        assert decision.reason == IterationDecisionReason.TIMEOUT_EXCEEDED

    def test_get_remaining_time_calculates_correctly(self, service: IterationManagementService, execution_context: WorkflowExecutionContext):
        """Test that remaining time is calculated correctly."""
        start_time = datetime.now(timezone.utc) - timedelta(seconds=30)
        execution_context.started_at = start_time
        execution_context.max_duration_seconds = 60

        remaining_time = service.get_remaining_execution_time(execution_context)

        # Should have approximately 30 seconds remaining (allow 1 second tolerance)
        assert 29 <= remaining_time <= 31

    def test_get_remaining_time_returns_zero_when_exceeded(self, service: IterationManagementService, execution_context: WorkflowExecutionContext):
        """Test that remaining time returns 0 when timeout exceeded."""
        execution_context.started_at = datetime.now(timezone.utc) - timedelta(seconds=120)
        execution_context.max_duration_seconds = 60

        remaining_time = service.get_remaining_execution_time(execution_context)

        assert remaining_time <= 0

    def test_is_execution_timed_out_returns_true_when_exceeded(self, service: IterationManagementService, execution_context: WorkflowExecutionContext):
        """Test that timeout detection works correctly."""
        execution_context.started_at = datetime.now(timezone.utc) - timedelta(seconds=120)
        execution_context.max_duration_seconds = 60

        is_timed_out = service.is_execution_timed_out(execution_context)

        assert is_timed_out is True


class TestResourceConstraints:
    """Test resource constraint handling."""

    def test_check_resource_constraints_passes_when_under_limits(self, service: IterationManagementService, resource_constraints: ResourceConstraints):
        """Test that resource constraints pass when under limits."""
        # Mock resource usage under limits
        with patch('psutil.virtual_memory') as mock_memory, \
             patch('psutil.cpu_percent') as mock_cpu:

            mock_memory.return_value.used = 256 * 1024 * 1024  # 256 MB
            mock_cpu.return_value = 50.0  # 50% CPU

            result = service.check_resource_constraints(resource_constraints)

            assert result.constraints_met is True
            assert result.memory_usage_mb <= resource_constraints.max_memory_mb
            assert result.cpu_usage_percent <= resource_constraints.max_cpu_percent

    def test_check_resource_constraints_fails_when_memory_exceeded(self, service: IterationManagementService, resource_constraints: ResourceConstraints):
        """Test that resource constraints fail when memory limit exceeded."""
        with patch('psutil.virtual_memory') as mock_memory, \
             patch('psutil.cpu_percent') as mock_cpu:

            mock_memory.return_value.used = 1024 * 1024 * 1024  # 1 GB
            mock_cpu.return_value = 50.0

            result = service.check_resource_constraints(resource_constraints)

            assert result.constraints_met is False
            assert "memory" in result.violation_reason.lower()

    def test_check_resource_constraints_fails_when_cpu_exceeded(self, service: IterationManagementService, resource_constraints: ResourceConstraints):
        """Test that resource constraints fail when CPU limit exceeded."""
        with patch('psutil.virtual_memory') as mock_memory, \
             patch('psutil.cpu_percent') as mock_cpu:

            mock_memory.return_value.used = 256 * 1024 * 1024  # 256 MB
            mock_cpu.return_value = 90.0  # 90% CPU

            result = service.check_resource_constraints(resource_constraints)

            assert result.constraints_met is False
            assert "cpu" in result.violation_reason.lower()


class TestTerminationConditions:
    """Test early termination condition handling."""

    def test_evaluate_termination_conditions_success_threshold(self, service: IterationManagementService, execution_context: WorkflowExecutionContext):
        """Test early termination based on success threshold."""
        termination_conditions = [
            TerminationCondition(
                type="success_threshold",
                parameters={"threshold": 0.8, "metric": "step_success_rate"}
            )
        ]

        # Create successful iterations
        for i in range(2):
            execution_context.start_iteration()
            step_results = [
                StepExecutionResult(
                    step_id="step1",
                    status=ExecutionStatus.COMPLETED,
                    started_at=datetime.now(timezone.utc),
                    completed_at=datetime.now(timezone.utc),
                    output=f"output {i+1}"
                )
            ]
            execution_context.complete_iteration(step_results)

        should_terminate, reason = service.evaluate_termination_conditions(
            execution_context, termination_conditions
        )

        assert should_terminate is True
        assert "success_threshold" in reason

    def test_evaluate_termination_conditions_no_early_termination(self, service: IterationManagementService, execution_context: WorkflowExecutionContext):
        """Test that no early termination occurs when conditions not met."""
        termination_conditions = [
            TerminationCondition(
                type="success_threshold",
                parameters={"threshold": 0.8, "metric": "step_success_rate"}
            )
        ]

        # Create one successful iteration but then one failed iteration to bring success rate below threshold
        execution_context.start_iteration()
        step_results = [
            StepExecutionResult(
                step_id="step1",
                status=ExecutionStatus.COMPLETED,
                started_at=datetime.now(timezone.utc),
                completed_at=datetime.now(timezone.utc),
                output="output 1"
            )
        ]
        execution_context.complete_iteration(step_results)

        # Reset context status to RUNNING for second iteration (since complete_iteration sets it to COMPLETED)
        execution_context.status = ExecutionStatus.RUNNING
        execution_context.current_iteration = 1  # Reset to allow next iteration

        execution_context.start_iteration()
        step_results = [
            StepExecutionResult(
                step_id="step1",
                status=ExecutionStatus.FAILED,
                started_at=datetime.now(timezone.utc),
                completed_at=datetime.now(timezone.utc),
                error_message="Step failed"
            )
        ]
        # Don't complete this iteration to avoid execution status change
        # Just manually add the iteration result
        failed_iteration = IterationResult(
            iteration_number=2,
            status=ExecutionStatus.FAILED,
            started_at=datetime.now(timezone.utc) - timedelta(seconds=10),
            completed_at=datetime.now(timezone.utc),
            step_results=step_results
        )
        execution_context.iteration_results.append(failed_iteration)

        # Now success rate should be 50% (1 success, 1 failure) which is < 80%
        should_terminate, reason = service.evaluate_termination_conditions(
            execution_context, termination_conditions
        )

        assert should_terminate is False
        assert reason is None


class TestFailureRecovery:
    """Test failure recovery and resilience logic."""

    def test_analyze_iteration_failure_identifies_step_failure(self, service: IterationManagementService):
        """Test that iteration failure analysis identifies step failures correctly."""
        iteration_result = IterationResult(
            iteration_number=1,
            status=ExecutionStatus.FAILED,
            started_at=datetime.now(timezone.utc),
            step_results=[
                StepExecutionResult(
                    step_id="step1",
                    status=ExecutionStatus.FAILED,
                    started_at=datetime.now(timezone.utc),
                    completed_at=datetime.now(timezone.utc),
                    error_message="Network timeout"
                )
            ]
        )

        failure_analysis = service.analyze_iteration_failure(iteration_result)

        assert failure_analysis.failure_type == "step_failure"
        assert failure_analysis.failed_step_id == "step1"
        assert "Network timeout" in failure_analysis.error_message
        assert failure_analysis.is_recoverable is True

    def test_should_attempt_recovery_for_recoverable_failures(self, service: IterationManagementService, execution_context: WorkflowExecutionContext):
        """Test that recovery should be attempted for recoverable failures."""
        # Create a failed iteration with recoverable error
        execution_context.start_iteration()
        step_results = [
            StepExecutionResult(
                step_id="step1",
                status=ExecutionStatus.FAILED,
                started_at=datetime.now(timezone.utc),
                completed_at=datetime.now(timezone.utc),
                error_message="Temporary network error"
            )
        ]
        execution_context.complete_iteration(step_results)

        recovery_strategy = service.determine_recovery_strategy(execution_context)

        assert recovery_strategy.should_retry is True
        assert recovery_strategy.retry_count == 1
        assert recovery_strategy.backoff_seconds > 0

    def test_should_not_attempt_recovery_after_max_retries(self, service: IterationManagementService, basic_workflow: Workflow):
        """Test that recovery should not be attempted after max retries exceeded."""
        # Create a fresh context to manually add failed iterations without automatic status change
        context = WorkflowExecutionContext(workflow=basic_workflow)
        context.start_execution()

        # Manually create failed iteration results without going through complete_iteration
        # which would change the execution status to FAILED
        for i in range(4):  # Exceed typical max retry count
            failed_iteration = IterationResult(
                iteration_number=i + 1,
                status=ExecutionStatus.FAILED,
                started_at=datetime.now(timezone.utc) - timedelta(seconds=60),
                completed_at=datetime.now(timezone.utc) - timedelta(seconds=50),
                duration_seconds=10.0,
                step_results=[
                    StepExecutionResult(
                        step_id="step1",
                        status=ExecutionStatus.FAILED,
                        started_at=datetime.now(timezone.utc) - timedelta(seconds=60),
                        completed_at=datetime.now(timezone.utc) - timedelta(seconds=50),
                        error_message="Persistent error"
                    )
                ]
            )
            context.iteration_results.append(failed_iteration)

        recovery_strategy = service.determine_recovery_strategy(context)

        assert recovery_strategy.should_retry is False
        assert "max_retries_exceeded" in recovery_strategy.reason


class TestIntegrationWithExecutionContext:
    """Test integration with WorkflowExecutionContext."""

    def test_service_respects_execution_context_state(self, service: IterationManagementService, execution_context: WorkflowExecutionContext):
        """Test that service respects execution context state."""
        # Test with different execution states
        test_cases = [
            (ExecutionStatus.PENDING, False),
            (ExecutionStatus.RUNNING, True),
            (ExecutionStatus.COMPLETED, False),
            (ExecutionStatus.FAILED, False),
            (ExecutionStatus.CANCELLED, False),
        ]

        for status, should_continue in test_cases:
            execution_context.status = status
            decision = service.should_start_next_iteration(execution_context)

            if should_continue and execution_context.current_iteration == 0:
                assert decision.should_continue is True
            else:
                assert decision.should_continue is False

    def test_service_raises_events_through_context(self, service: IterationManagementService, execution_context: WorkflowExecutionContext):
        """Test that service operations raise appropriate domain events through context."""
        initial_event_count = len(execution_context.get_domain_events())

        # This should trigger timeout event through the context
        execution_context.started_at = datetime.now(timezone.utc) - timedelta(seconds=120)
        execution_context.max_duration_seconds = 60

        # handle_execution_timeout raises ExecutionTimeoutError, so we need to catch it
        with pytest.raises(ExecutionTimeoutError):
            service.handle_execution_timeout(execution_context)

        events = execution_context.get_domain_events()
        assert len(events) > initial_event_count
        # Should include ExecutionTimedOut event
        timeout_events = [e for e in events if e.__class__.__name__ == "ExecutionTimedOut"]
        assert len(timeout_events) > 0


class TestServiceStatelessness:
    """Test that the service is stateless and thread-safe."""

    def test_service_is_stateless(self, service: IterationManagementService, execution_context: WorkflowExecutionContext):
        """Test that service operations don't maintain internal state."""
        # Make multiple calls and verify they don't affect each other
        decision1 = service.should_start_next_iteration(execution_context)
        decision2 = service.should_start_next_iteration(execution_context)

        assert decision1.should_continue == decision2.should_continue
        assert decision1.reason == decision2.reason
        assert decision1.next_iteration_number == decision2.next_iteration_number

    def test_service_can_handle_multiple_contexts(self, service: IterationManagementService, basic_workflow: Workflow):
        """Test that service can handle multiple execution contexts independently."""
        context1 = WorkflowExecutionContext(workflow=basic_workflow)
        context1.start_execution()

        context2 = WorkflowExecutionContext(workflow=basic_workflow)
        context2.start_execution()

        decision1 = service.should_start_next_iteration(context1)
        decision2 = service.should_start_next_iteration(context2)

        # Both should be independent
        assert decision1.should_continue is True
        assert decision2.should_continue is True
        assert decision1.next_iteration_number == 1
        assert decision2.next_iteration_number == 1