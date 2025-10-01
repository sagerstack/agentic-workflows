"""
Unit tests for WorkflowExecutionContext domain events integration.

This module tests the integration of domain events with the WorkflowExecutionContext
aggregate root, ensuring events are properly raised during lifecycle operations.
"""

import pytest
from datetime import datetime, timezone, timedelta
from unittest.mock import Mock

from workflow_engine.domain.models.execution_context import (
    WorkflowExecutionContext,
    ExecutionStatus,
    StepExecutionResult,
    IterationResult,
)
from workflow_engine.domain.models.workflow import Workflow, WorkflowSettings, ExecutionMode, DurationType
from workflow_engine.domain.models.step import Step
from workflow_engine.domain.events.lifecycle_events import (
    WorkflowStarted,
    WorkflowCompleted,
    WorkflowFailed,
    WorkflowCancelled,
    IterationStarted,
    IterationCompleted,
    IterationFailed,
    StepStarted,
    StepCompleted,
    StepFailed,
    ExecutionTimedOut,
    ContextVariableUpdated,
)
from workflow_engine.domain.events.publisher_service import create_event_publisher_service


@pytest.fixture
def sample_workflow():
    """Create a sample workflow for testing."""
    steps = [
        Step(
            id="step-1",
            name="First Step",
            prompt="Test prompt 1",
            agent="claude_code",
            model="claude-3-sonnet-20240229"
        ),
        Step(
            id="step-2",
            name="Second Step",
            prompt="Test prompt 2",
            agent="claude_code",
            model="claude-3-sonnet-20240229"
        ),
    ]

    settings = WorkflowSettings(
        execution_mode=ExecutionMode.LOOP,
        max_iterations=3,
        max_duration=120,
        max_duration_type=DurationType.SECONDS
    )

    return Workflow(
        name="test-workflow",
        inputs=[],
        settings=settings,
        steps=steps
    )


@pytest.fixture
def execution_context(sample_workflow):
    """Create a WorkflowExecutionContext for testing."""
    return WorkflowExecutionContext(
        workflow=sample_workflow,
        correlation_id="test-correlation-123"
    )


class TestWorkflowExecutionContextEvents:
    """Test domain events raised by WorkflowExecutionContext."""

    def test_start_execution_raises_workflow_started_event(self, execution_context):
        """Test that starting execution raises WorkflowStarted event."""
        execution_context.start_execution()

        events = execution_context.get_domain_events()
        assert len(events) == 1

        event = events[0]
        assert isinstance(event, WorkflowStarted)
        assert event.aggregate_id == execution_context.execution_id
        assert event.correlation_id == "test-correlation-123"
        assert event.event_data["workflow_name"] == "test-workflow"
        assert event.event_data["execution_mode"] == "loop"
        assert event.event_data["max_iterations"] == 3
        assert event.event_data["max_duration_seconds"] == 120

    def test_start_iteration_raises_iteration_started_event(self, execution_context):
        """Test that starting iteration raises IterationStarted event."""
        execution_context.start_execution()
        execution_context.clear_domain_events()  # Clear workflow started event

        iteration_number = execution_context.start_iteration()

        events = execution_context.get_domain_events()
        assert len(events) == 1

        event = events[0]
        assert isinstance(event, IterationStarted)
        assert event.aggregate_id == execution_context.execution_id
        assert event.event_data["iteration_number"] == iteration_number
        assert event.event_data["total_steps"] == 2
        assert event.event_data["workflow_name"] == "test-workflow"

    def test_complete_iteration_success_raises_iteration_completed_event(self, execution_context):
        """Test that completing iteration successfully raises IterationCompleted event."""
        execution_context.start_execution()
        execution_context.start_iteration()
        execution_context.clear_domain_events()

        # Create successful step results with proper timing
        now = datetime.now(timezone.utc)
        step1_start = now
        step1_end = now + timedelta(seconds=5)
        step2_start = step1_end
        step2_end = step2_start + timedelta(seconds=3)

        step_results = [
            StepExecutionResult(
                step_id="step-1",
                status=ExecutionStatus.COMPLETED,
                output="Output 1",
                started_at=step1_start,
                completed_at=step1_end,
                duration_seconds=5.0
            ),
            StepExecutionResult(
                step_id="step-2",
                status=ExecutionStatus.COMPLETED,
                output="Output 2",
                started_at=step2_start,
                completed_at=step2_end,
                duration_seconds=3.0
            ),
        ]

        execution_context.complete_iteration(step_results)

        events = execution_context.get_domain_events()
        assert len(events) == 1

        event = events[0]
        assert isinstance(event, IterationCompleted)
        assert event.event_data["iteration_number"] == 1
        assert event.event_data["successful_steps"] == 2
        assert event.event_data["total_steps"] == 2
        assert "step_outputs" in event.event_data

    def test_complete_iteration_failure_raises_iteration_failed_event(self, execution_context):
        """Test that completing iteration with failures raises IterationFailed event."""
        execution_context.start_execution()
        execution_context.start_iteration()
        execution_context.clear_domain_events()

        # Create mixed step results (one success, one failure)
        now = datetime.now(timezone.utc)
        step1_start = now
        step1_end = now + timedelta(seconds=5)
        step2_start = step1_end
        step2_end = step2_start + timedelta(seconds=3)

        step_results = [
            StepExecutionResult(
                step_id="step-1",
                status=ExecutionStatus.COMPLETED,
                output="Output 1",
                started_at=step1_start,
                completed_at=step1_end,
                duration_seconds=5.0
            ),
            StepExecutionResult(
                step_id="step-2",
                status=ExecutionStatus.FAILED,
                error_message="Step failed",
                started_at=step2_start,
                completed_at=step2_end,
                duration_seconds=3.0
            ),
        ]

        execution_context.complete_iteration(step_results)

        events = execution_context.get_domain_events()
        # Should have IterationFailed and WorkflowFailed events
        assert len(events) == 2

        iteration_failed_event = next(e for e in events if isinstance(e, IterationFailed))
        assert iteration_failed_event.event_data["successful_steps"] == 1
        assert iteration_failed_event.event_data["failed_steps"] == 1
        assert len(iteration_failed_event.event_data["failed_step_details"]) == 1

        workflow_failed_event = next(e for e in events if isinstance(e, WorkflowFailed))
        assert workflow_failed_event.event_data["error_message"] == "One or more steps failed in iteration"

    def test_complete_execution_raises_workflow_completed_event(self, execution_context):
        """Test that completing execution raises WorkflowCompleted event."""
        execution_context.start_execution()
        execution_context.start_iteration()

        # Complete iteration first
        now = datetime.now(timezone.utc)
        step1_start = now
        step1_end = now + timedelta(seconds=5)
        step2_start = step1_end
        step2_end = step2_start + timedelta(seconds=3)

        step_results = [
            StepExecutionResult(
                step_id="step-1",
                status=ExecutionStatus.COMPLETED,
                output="Output 1",
                started_at=step1_start,
                completed_at=step1_end,
                duration_seconds=5.0
            ),
            StepExecutionResult(
                step_id="step-2",
                status=ExecutionStatus.COMPLETED,
                output="Output 2",
                started_at=step2_start,
                completed_at=step2_end,
                duration_seconds=3.0
            ),
        ]
        execution_context.complete_iteration(step_results)
        execution_context.clear_domain_events()

        execution_context.complete_execution()

        events = execution_context.get_domain_events()
        assert len(events) == 1

        event = events[0]
        assert isinstance(event, WorkflowCompleted)
        assert event.event_data["workflow_name"] == "test-workflow"
        assert event.event_data["total_iterations"] == 1
        assert event.event_data["successful_iterations"] == 1
        assert event.event_data["total_steps_executed"] == 2

    def test_fail_execution_raises_workflow_failed_event(self, execution_context):
        """Test that failing execution raises WorkflowFailed event."""
        execution_context.start_execution()
        execution_context.clear_domain_events()

        error_message = "Critical system error"
        execution_context.fail_execution(error_message)

        events = execution_context.get_domain_events()
        assert len(events) == 1

        event = events[0]
        assert isinstance(event, WorkflowFailed)
        assert event.event_data["error_message"] == error_message
        assert event.event_data["failure_reason"] == "execution_failed"
        assert event.event_data["current_iteration"] == 0
        assert event.event_data["completed_iterations"] == 0

    def test_cancel_execution_raises_workflow_cancelled_event(self, execution_context):
        """Test that cancelling execution raises WorkflowCancelled event."""
        execution_context.start_execution()
        execution_context.clear_domain_events()

        execution_context.cancel_execution()

        events = execution_context.get_domain_events()
        assert len(events) == 1

        event = events[0]
        assert isinstance(event, WorkflowCancelled)
        assert event.event_data["workflow_name"] == "test-workflow"
        assert event.event_data["cancellation_reason"] == "user_cancelled"
        assert event.event_data["current_iteration"] == 0

    def test_raise_step_started_event(self, execution_context):
        """Test raising step started event."""
        execution_context.start_execution()
        execution_context.start_iteration()
        execution_context.clear_domain_events()

        execution_context.raise_step_started_event(
            step_id="step-1",
            step_name="Test Step",
            step_type="agent_call",
            step_inputs={"prompt": "test prompt"}
        )

        events = execution_context.get_domain_events()
        assert len(events) == 1

        event = events[0]
        assert isinstance(event, StepStarted)
        assert event.event_data["step_id"] == "step-1"
        assert event.event_data["step_name"] == "Test Step"
        assert event.event_data["step_type"] == "agent_call"
        assert event.event_data["step_inputs"] == {"prompt": "test prompt"}

    def test_raise_step_completed_event(self, execution_context):
        """Test raising step completed event."""
        execution_context.start_execution()
        execution_context.start_iteration()
        execution_context.clear_domain_events()

        execution_context.raise_step_completed_event(
            step_id="step-1",
            step_name="Test Step",
            duration_seconds=10.5,
            step_output="Step output"
        )

        events = execution_context.get_domain_events()
        assert len(events) == 1

        event = events[0]
        assert isinstance(event, StepCompleted)
        assert event.event_data["step_id"] == "step-1"
        assert event.event_data["duration_seconds"] == 10.5
        assert event.event_data["step_output"] == "Step output"

    def test_raise_step_failed_event(self, execution_context):
        """Test raising step failed event."""
        execution_context.start_execution()
        execution_context.start_iteration()
        execution_context.clear_domain_events()

        execution_context.raise_step_failed_event(
            step_id="step-1",
            step_name="Test Step",
            error_message="API timeout",
            error_type="TimeoutError",
            duration_seconds=30.0,
            error_context={"api_endpoint": "/test"}
        )

        events = execution_context.get_domain_events()
        assert len(events) == 1

        event = events[0]
        assert isinstance(event, StepFailed)
        assert event.event_data["step_id"] == "step-1"
        assert event.event_data["error_message"] == "API timeout"
        assert event.event_data["error_type"] == "TimeoutError"
        assert event.event_data["error_context"] == {"api_endpoint": "/test"}

    def test_raise_timeout_event(self, execution_context):
        """Test raising execution timeout event."""
        execution_context.start_execution()
        execution_context.clear_domain_events()

        execution_context.raise_timeout_event(
            timeout_context={"max_duration": 120, "actual_duration": 125}
        )

        events = execution_context.get_domain_events()
        assert len(events) == 1

        event = events[0]
        assert isinstance(event, ExecutionTimedOut)
        assert event.event_data["max_duration_seconds"] == 120
        assert event.event_data["timeout_context"] == {"max_duration": 120, "actual_duration": 125}

    def test_update_context_variable_raises_event(self, execution_context):
        """Test that updating context variable raises ContextVariableUpdated event."""
        execution_context.start_execution()
        execution_context.start_iteration()
        execution_context.clear_domain_events()

        # Set initial value
        execution_context.global_context["test_var"] = "old_value"

        # Update variable
        execution_context.update_context_variable(
            variable_name="test_var",
            new_value="new_value",
            update_source="step_output"
        )

        events = execution_context.get_domain_events()
        assert len(events) == 1

        event = events[0]
        assert isinstance(event, ContextVariableUpdated)
        assert event.event_data["variable_name"] == "test_var"
        assert event.event_data["old_value"] == "old_value"
        assert event.event_data["new_value"] == "new_value"
        assert event.event_data["update_source"] == "step_output"

        # Verify the context was actually updated
        assert execution_context.global_context["test_var"] == "new_value"

    def test_event_correlation_id_propagation(self, execution_context):
        """Test that correlation ID is properly propagated to all events."""
        correlation_id = "test-correlation-456"
        execution_context.set_correlation_id(correlation_id)

        execution_context.start_execution()
        execution_context.start_iteration()
        execution_context.raise_step_started_event("step-1", "Test Step", "agent_call")

        events = execution_context.get_domain_events()
        assert len(events) == 3  # WorkflowStarted, IterationStarted, StepStarted

        for event in events:
            assert event.correlation_id == correlation_id

    def test_aggregate_version_increments(self, execution_context):
        """Test that aggregate version increments as events are committed."""
        initial_version = execution_context.version
        assert initial_version == 1

        execution_context.start_execution()
        execution_context.start_iteration()

        # Events are raised but not committed yet
        assert execution_context.version == 1

        # Commit events
        execution_context.mark_events_as_committed()

        # Version should increment by number of events committed
        assert execution_context.version == 3  # 1 + 2 events (WorkflowStarted, IterationStarted)

    def test_clear_domain_events(self, execution_context):
        """Test clearing domain events."""
        execution_context.start_execution()
        assert len(execution_context.get_domain_events()) == 1

        execution_context.clear_domain_events()
        assert len(execution_context.get_domain_events()) == 0

    def test_event_immutability(self, execution_context):
        """Test that raised events are immutable."""
        execution_context.start_execution()

        events = execution_context.get_domain_events()
        event = events[0]

        # Attempt to modify event should fail
        with pytest.raises(Exception):  # Pydantic frozen model error
            event.aggregate_id = "modified-id"


class TestEventPublisherIntegration:
    """Test integration between WorkflowExecutionContext and event publisher."""

    def test_publish_aggregate_events(self, execution_context):
        """Test publishing all events from an aggregate."""
        service = create_event_publisher_service()

        # Generate some events
        execution_context.start_execution()
        execution_context.start_iteration()

        # Verify events exist
        assert len(execution_context.get_domain_events()) == 2

        # Publish events
        service.publish_aggregate_events(execution_context)

        # Verify events were committed and cleared
        assert len(execution_context.get_domain_events()) == 0
        assert execution_context.version == 3  # 1 + 2 events

        # Verify events were processed by handlers
        audit_records = service.get_audit_records()
        assert len(audit_records) == 2

        metrics = service.get_metrics()
        assert len(metrics) > 0

    def test_full_workflow_lifecycle_with_events(self, execution_context):
        """Test complete workflow lifecycle with event publishing."""
        service = create_event_publisher_service()

        # Start workflow
        execution_context.start_execution()
        service.publish_aggregate_events(execution_context)

        # Start iteration
        execution_context.start_iteration()
        service.publish_aggregate_events(execution_context)

        # Simulate step execution with events
        execution_context.raise_step_started_event("step-1", "First Step", "agent_call")
        service.publish_aggregate_events(execution_context)

        execution_context.raise_step_completed_event("step-1", "First Step", 5.0, "output1")
        service.publish_aggregate_events(execution_context)

        execution_context.raise_step_started_event("step-2", "Second Step", "agent_call")
        service.publish_aggregate_events(execution_context)

        execution_context.raise_step_completed_event("step-2", "Second Step", 3.0, "output2")
        service.publish_aggregate_events(execution_context)

        # Complete iteration
        now = datetime.now(timezone.utc)
        step1_start = now
        step1_end = now + timedelta(seconds=5)
        step2_start = step1_end
        step2_end = step2_start + timedelta(seconds=3)

        step_results = [
            StepExecutionResult(
                step_id="step-1",
                status=ExecutionStatus.COMPLETED,
                output="output1",
                started_at=step1_start,
                completed_at=step1_end,
                duration_seconds=5.0
            ),
            StepExecutionResult(
                step_id="step-2",
                status=ExecutionStatus.COMPLETED,
                output="output2",
                started_at=step2_start,
                completed_at=step2_end,
                duration_seconds=3.0
            ),
        ]
        execution_context.complete_iteration(step_results)
        service.publish_aggregate_events(execution_context)

        # Complete workflow
        execution_context.complete_execution()
        service.publish_aggregate_events(execution_context)

        # Verify all events were published and processed
        audit_records = service.get_audit_records()
        expected_events = [
            "WorkflowStarted",
            "IterationStarted",
            "StepStarted",  # step-1
            "StepCompleted",  # step-1
            "StepStarted",  # step-2
            "StepCompleted",  # step-2
            "IterationCompleted",
            "WorkflowCompleted",
        ]

        assert len(audit_records) == len(expected_events)

        event_types = [record["event_type"] for record in audit_records]
        for expected_event in expected_events:
            assert expected_event in event_types

        # Verify notifications for critical events
        notifications = service.get_notifications()
        success_notifications = [n for n in notifications if n["level"] == "success"]
        assert len(success_notifications) == 1  # WorkflowCompleted

        # Verify metrics were captured
        metrics = service.get_metrics()
        assert len(metrics) > 0