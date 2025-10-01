"""
Test suite for TimeoutManagementService domain service.

This module contains comprehensive tests for the TimeoutManagementService,
following TDD principles and covering all timeout scenarios including
workflow-level timeouts, step-level timeouts, time unit conversions,
and timeout enforcement with graceful termination.
"""

import pytest
import asyncio
from datetime import datetime, timezone, timedelta
from unittest.mock import Mock, patch, AsyncMock
from typing import Dict, Any, Optional

from workflow_engine.domain.services.timeout_management_service import (
    TimeoutManagementService,
    TimeoutConfiguration,
    TimeoutMonitor,
    TimeoutResult,
    TimeoutType,
    TimeoutStatus,
    StepTimeoutContext,
    WorkflowTimeoutContext,
    TimeoutEscalationLevel,
    TimeoutCleanupAction
)
from workflow_engine.domain.models.execution_context import (
    WorkflowExecutionContext,
    ExecutionStatus,
    StepExecutionResult
)
from workflow_engine.domain.models.workflow import (
    Workflow,
    WorkflowSettings,
    ExecutionMode,
    DurationType,
    WorkflowInput
)
from workflow_engine.domain.models.step import Step, AgentType
from workflow_engine.domain.exceptions import (
    TimeoutError,
    StepTimeoutError,
    WorkflowTimeoutError,
    ExecutionTimeoutError
)


class TestTimeoutConfiguration:
    """Test suite for TimeoutConfiguration model."""

    def test_timeout_configuration_creation(self):
        """Test basic timeout configuration creation."""
        config = TimeoutConfiguration(
            workflow_timeout_seconds=7200,
            step_timeout_seconds=300,
            grace_period_seconds=30,
            check_interval_seconds=1.0
        )

        assert config.workflow_timeout_seconds == 7200
        assert config.step_timeout_seconds == 300
        assert config.grace_period_seconds == 30
        assert config.check_interval_seconds == 1.0

    def test_timeout_configuration_validation(self):
        """Test timeout configuration validation."""
        # Test positive values required
        with pytest.raises(ValueError):
            TimeoutConfiguration(workflow_timeout_seconds=-1)

        with pytest.raises(ValueError):
            TimeoutConfiguration(step_timeout_seconds=0)

        # Test grace period cannot exceed workflow timeout
        with pytest.raises(ValueError):
            TimeoutConfiguration(
                workflow_timeout_seconds=60,
                grace_period_seconds=120
            )

    def test_timeout_configuration_defaults(self):
        """Test timeout configuration with default values."""
        config = TimeoutConfiguration()

        assert config.workflow_timeout_seconds == 7200  # 2 hours
        assert config.step_timeout_seconds == 300  # 5 minutes
        assert config.grace_period_seconds == 30
        assert config.check_interval_seconds == 1.0
        assert config.escalation_enabled is True


class TestTimeoutMonitor:
    """Test suite for TimeoutMonitor class."""

    @pytest.fixture
    def timeout_config(self):
        """Provide timeout configuration for tests."""
        return TimeoutConfiguration(
            workflow_timeout_seconds=60,
            step_timeout_seconds=10,
            grace_period_seconds=5
        )

    @pytest.fixture
    def sample_context(self):
        """Provide sample workflow execution context."""
        workflow = Workflow(
            name="test_workflow",
            inputs=[],
            settings=WorkflowSettings(
                execution_mode=ExecutionMode.SINGLE,
                max_duration=60,
                max_duration_type=DurationType.SECONDS
            ),
            steps=[
                Step(
                    id="step1",
                    name="Test Step",
                    prompt="Test prompt",
                    agent=AgentType.CLAUDE_CODE,
                    model="claude-3-sonnet",
                    timeout=10
                )
            ]
        )

        context = WorkflowExecutionContext(workflow=workflow)
        context.start_execution()
        return context

    def test_timeout_monitor_creation(self, timeout_config):
        """Test timeout monitor creation."""
        monitor = TimeoutMonitor(
            monitor_id="test_monitor",
            timeout_type=TimeoutType.WORKFLOW,
            timeout_config=timeout_config
        )

        assert monitor.monitor_id == "test_monitor"
        assert monitor.timeout_type == TimeoutType.WORKFLOW
        assert monitor.status == TimeoutStatus.ACTIVE
        assert monitor.started_at is not None

    def test_timeout_monitor_calculation(self, timeout_config):
        """Test timeout calculation methods."""
        monitor = TimeoutMonitor(
            monitor_id="test_monitor",
            timeout_type=TimeoutType.WORKFLOW,
            timeout_config=timeout_config
        )

        # Test time calculations
        elapsed = monitor.get_elapsed_seconds()
        remaining = monitor.get_remaining_seconds()

        assert elapsed >= 0
        assert remaining <= timeout_config.workflow_timeout_seconds
        assert elapsed + remaining <= timeout_config.workflow_timeout_seconds + 1  # Allow for timing variance

    def test_timeout_monitor_check_timeout(self, timeout_config):
        """Test timeout check functionality."""
        # Create monitor with very short timeout for testing
        short_config = TimeoutConfiguration(workflow_timeout_seconds=0.1)
        monitor = TimeoutMonitor(
            monitor_id="test_monitor",
            timeout_type=TimeoutType.WORKFLOW,
            timeout_config=short_config
        )

        # Wait for timeout
        import time
        time.sleep(0.2)

        result = monitor.check_timeout()
        assert result.timed_out is True
        assert result.timeout_type == TimeoutType.WORKFLOW
        assert monitor.status == TimeoutStatus.TIMED_OUT

    def test_timeout_monitor_graceful_stop(self, timeout_config):
        """Test graceful timeout monitor stopping."""
        monitor = TimeoutMonitor(
            monitor_id="test_monitor",
            timeout_type=TimeoutType.WORKFLOW,
            timeout_config=timeout_config
        )

        monitor.stop()
        assert monitor.status == TimeoutStatus.STOPPED


class TestTimeoutManagementService:
    """Test suite for TimeoutManagementService domain service."""

    @pytest.fixture
    def service(self):
        """Provide timeout management service instance."""
        return TimeoutManagementService()

    @pytest.fixture
    def timeout_config(self):
        """Provide timeout configuration for tests."""
        return TimeoutConfiguration(
            workflow_timeout_seconds=120,
            step_timeout_seconds=30,
            grace_period_seconds=10
        )

    @pytest.fixture
    def sample_workflow(self):
        """Provide sample workflow for tests."""
        return Workflow(
            name="test_workflow",
            inputs=[],
            settings=WorkflowSettings(
                execution_mode=ExecutionMode.SINGLE,
                max_iterations=1,
                max_duration=2,
                max_duration_type=DurationType.MINUTES
            ),
            steps=[
                Step(
                    id="step1",
                    name="Test Step 1",
                    prompt="Test prompt 1",
                    agent=AgentType.CLAUDE_CODE,
                    model="claude-3-sonnet",
                    timeout=30
                ),
                Step(
                    id="step2",
                    name="Test Step 2",
                    prompt="Test prompt 2",
                    agent=AgentType.CLAUDE_CODE,
                    model="claude-3-sonnet",
                    timeout=45
                )
            ]
        )

    @pytest.fixture
    def sample_context(self, sample_workflow):
        """Provide sample execution context."""
        context = WorkflowExecutionContext(workflow=sample_workflow)
        context.start_execution()
        return context

    def test_service_creation(self, service):
        """Test timeout management service creation."""
        assert isinstance(service, TimeoutManagementService)
        assert service._active_monitors == {}
        assert service._cleanup_actions == []

    def test_calculate_timeout_from_duration_type(self, service):
        """Test duration type to seconds conversion."""
        # Test seconds
        result = service.calculate_timeout_seconds(60, DurationType.SECONDS)
        assert result == 60

        # Test minutes
        result = service.calculate_timeout_seconds(5, DurationType.MINUTES)
        assert result == 300

        # Test hours
        result = service.calculate_timeout_seconds(2, DurationType.HOURS)
        assert result == 7200

    def test_create_workflow_timeout_configuration(self, service, sample_workflow):
        """Test workflow timeout configuration creation."""
        config = service.create_workflow_timeout_configuration(sample_workflow)

        assert config.workflow_timeout_seconds == 120  # 2 minutes
        assert config.step_timeout_seconds == 300  # Default 5 minutes

    def test_create_step_timeout_configuration(self, service):
        """Test step timeout configuration creation."""
        step = Step(
            id="test_step",
            name="Test Step",
            prompt="Test",
            agent=AgentType.CLAUDE_CODE,
            model="claude-3-sonnet",
            timeout=45
        )

        config = service.create_step_timeout_configuration(step)
        assert config.step_timeout_seconds == 45

    def test_start_workflow_timeout_monitoring(self, service, sample_context, timeout_config):
        """Test starting workflow timeout monitoring."""
        monitor = service.start_workflow_timeout_monitoring(
            context=sample_context,
            timeout_config=timeout_config
        )

        assert monitor.timeout_type == TimeoutType.WORKFLOW
        assert monitor.status == TimeoutStatus.ACTIVE
        assert sample_context.execution_id in service._active_monitors

    def test_start_step_timeout_monitoring(self, service, sample_context, timeout_config):
        """Test starting step timeout monitoring."""
        step = sample_context.workflow.steps[0]

        monitor = service.start_step_timeout_monitoring(
            context=sample_context,
            step=step,
            timeout_config=timeout_config
        )

        assert monitor.timeout_type == TimeoutType.STEP
        assert monitor.status == TimeoutStatus.ACTIVE
        assert f"{sample_context.execution_id}:step:{step.id}" in service._active_monitors

    def test_check_workflow_timeout(self, service, sample_context):
        """Test workflow timeout checking."""
        # Create short timeout configuration
        config = TimeoutConfiguration(workflow_timeout_seconds=0.1)

        # Start monitoring
        service.start_workflow_timeout_monitoring(sample_context, config)

        # Wait for timeout
        import time
        time.sleep(0.2)

        # Check timeout
        result = service.check_workflow_timeout(sample_context)
        assert result.timed_out is True
        assert result.timeout_type == TimeoutType.WORKFLOW

    def test_check_step_timeout(self, service, sample_context):
        """Test step timeout checking."""
        step = sample_context.workflow.steps[0]
        config = TimeoutConfiguration(step_timeout_seconds=0.1)

        # Start monitoring
        service.start_step_timeout_monitoring(sample_context, step, config)

        # Wait for timeout
        import time
        time.sleep(0.2)

        # Check timeout
        result = service.check_step_timeout(sample_context, step)
        assert result.timed_out is True
        assert result.timeout_type == TimeoutType.STEP

    def test_handle_workflow_timeout(self, service, sample_context):
        """Test workflow timeout handling."""
        config = TimeoutConfiguration(workflow_timeout_seconds=60)

        # Mock the context to simulate timeout
        with patch.object(sample_context, 'raise_timeout_event') as mock_event:
            service.handle_workflow_timeout(
                context=sample_context,
                timeout_config=config,
                timeout_context={}
            )

            # Verify timeout event was raised
            mock_event.assert_called_once()

            # Verify context status updated
            assert sample_context.status == ExecutionStatus.TIMEOUT

    def test_handle_step_timeout(self, service, sample_context):
        """Test step timeout handling."""
        step = sample_context.workflow.steps[0]
        config = TimeoutConfiguration(step_timeout_seconds=30)

        # Mock the context to track events
        with patch.object(sample_context, 'raise_step_failed_event') as mock_event:
            service.handle_step_timeout(
                context=sample_context,
                step=step,
                timeout_config=config,
                step_context={}
            )

            # Verify step failed event was raised
            mock_event.assert_called_once()

    def test_escalate_timeout_warning(self, service, sample_context):
        """Test timeout escalation at warning level."""
        config = TimeoutConfiguration(workflow_timeout_seconds=60)

        result = service.escalate_timeout(
            context=sample_context,
            escalation_level=TimeoutEscalationLevel.WARNING,
            timeout_config=config
        )

        assert result is True
        # Warning level should not change execution status
        assert sample_context.status == ExecutionStatus.RUNNING

    def test_escalate_timeout_critical(self, service, sample_context):
        """Test timeout escalation at critical level."""
        config = TimeoutConfiguration(workflow_timeout_seconds=60)

        with patch.object(sample_context, 'raise_timeout_event'):
            result = service.escalate_timeout(
                context=sample_context,
                escalation_level=TimeoutEscalationLevel.CRITICAL,
                timeout_config=config
            )

            assert result is True
            assert sample_context.status == ExecutionStatus.TIMEOUT

    def test_graceful_termination(self, service, sample_context):
        """Test graceful termination process."""
        config = TimeoutConfiguration(
            workflow_timeout_seconds=60,
            grace_period_seconds=10
        )

        cleanup_called = False

        def mock_cleanup():
            nonlocal cleanup_called
            cleanup_called = True

        # Add cleanup action
        service.add_cleanup_action(
            context_id=sample_context.execution_id,
            action=TimeoutCleanupAction(
                name="test_cleanup",
                cleanup_function=mock_cleanup,
                priority=1
            )
        )

        # Perform graceful termination
        result = service.perform_graceful_termination(
            context=sample_context,
            timeout_config=config
        )

        assert result is True
        assert cleanup_called is True

    def test_cleanup_action_management(self, service, sample_context):
        """Test cleanup action management."""
        action = TimeoutCleanupAction(
            name="test_cleanup",
            cleanup_function=lambda: None,
            priority=1
        )

        # Add cleanup action
        service.add_cleanup_action(sample_context.execution_id, action)
        assert len(service._cleanup_actions) == 1

        # Execute cleanup actions
        service.execute_cleanup_actions(sample_context.execution_id)

        # Cleanup actions should be removed after execution
        remaining_actions = [
            a for a in service._cleanup_actions
            if a.context_id == sample_context.execution_id
        ]
        assert len(remaining_actions) == 0

    def test_monitor_lifecycle(self, service, sample_context, timeout_config):
        """Test complete monitor lifecycle."""
        # Start monitoring
        monitor = service.start_workflow_timeout_monitoring(
            sample_context, timeout_config
        )

        assert monitor.status == TimeoutStatus.ACTIVE

        # Stop monitoring
        service.stop_timeout_monitoring(sample_context.execution_id)

        # Monitor should be stopped and removed
        assert sample_context.execution_id not in service._active_monitors

    def test_multiple_step_monitoring(self, service, sample_context, timeout_config):
        """Test monitoring multiple steps simultaneously."""
        step1 = sample_context.workflow.steps[0]
        step2 = sample_context.workflow.steps[1]

        # Start monitoring both steps
        monitor1 = service.start_step_timeout_monitoring(
            sample_context, step1, timeout_config
        )
        monitor2 = service.start_step_timeout_monitoring(
            sample_context, step2, timeout_config
        )

        assert monitor1.monitor_id != monitor2.monitor_id
        assert len(service._active_monitors) == 2

    def test_timeout_result_aggregation(self, service, sample_context):
        """Test aggregating timeout results from multiple monitors."""
        config = TimeoutConfiguration(
            workflow_timeout_seconds=1,
            step_timeout_seconds=1
        )

        step = sample_context.workflow.steps[0]

        # Start both workflow and step monitoring
        service.start_workflow_timeout_monitoring(sample_context, config)
        service.start_step_timeout_monitoring(sample_context, step, config)

        # Wait for timeout
        import time
        time.sleep(1.2)

        # Get all timeout results
        results = service.get_all_timeout_results(sample_context.execution_id)

        # Should have results for both monitors
        assert len(results) >= 1  # At least workflow timeout

        # Check if any timed out
        timed_out_results = [r for r in results if r.timed_out]
        assert len(timed_out_results) > 0

    @pytest.mark.asyncio
    async def test_async_timeout_monitoring(self, service, sample_context):
        """Test asynchronous timeout monitoring."""
        config = TimeoutConfiguration(workflow_timeout_seconds=0.5)

        # Start monitoring
        monitor = service.start_workflow_timeout_monitoring(sample_context, config)

        # Create async monitoring task
        async def monitor_task():
            while monitor.status == TimeoutStatus.ACTIVE:
                result = monitor.check_timeout()
                if result.timed_out:
                    return result
                await asyncio.sleep(0.1)
            return None

        # Wait for timeout
        result = await monitor_task()

        assert result is not None
        assert result.timed_out is True

    def test_timeout_configuration_inheritance(self, service, sample_workflow):
        """Test timeout configuration inheritance from workflow settings."""
        # Test with hours duration type
        workflow_hours = Workflow(
            name="test_workflow_hours",
            inputs=[],
            settings=WorkflowSettings(
                execution_mode=ExecutionMode.SINGLE,
                max_duration=1,
                max_duration_type=DurationType.HOURS
            ),
            steps=[]
        )

        config = service.create_workflow_timeout_configuration(workflow_hours)
        assert config.workflow_timeout_seconds == 3600  # 1 hour

    def test_timeout_event_integration(self, service, sample_context):
        """Test integration with domain events system."""
        config = TimeoutConfiguration(workflow_timeout_seconds=60)

        # Track events raised
        events_raised = []
        original_raise_event = sample_context.raise_event

        def mock_raise_event(event):
            events_raised.append(event)
            original_raise_event(event)

        sample_context.raise_event = mock_raise_event

        # Handle timeout
        service.handle_workflow_timeout(
            context=sample_context,
            timeout_config=config,
            timeout_context={"test": "context"}
        )

        # Verify timeout event was raised
        timeout_events = [e for e in events_raised if e.__class__.__name__ == 'ExecutionTimedOut']
        assert len(timeout_events) == 1

    def test_error_handling_in_timeout_checks(self, service, sample_context):
        """Test error handling during timeout checks."""
        config = TimeoutConfiguration(workflow_timeout_seconds=60)

        # Start monitoring
        service.start_workflow_timeout_monitoring(sample_context, config)

        # Simulate error in monitor
        monitor_id = sample_context.execution_id
        monitor = service._active_monitors[monitor_id]

        # Mock check_timeout to raise exception
        def failing_check():
            raise Exception("Monitor failure")

        monitor.check_timeout = failing_check

        # Service should handle the error gracefully
        result = service.check_workflow_timeout(sample_context)

        # Should return non-timed-out result when error occurs
        assert result.timed_out is False
        assert "error" in result.additional_context

    def test_timeout_context_preservation(self, service, sample_context):
        """Test preservation of timeout context information."""
        step = sample_context.workflow.steps[0]
        config = TimeoutConfiguration(step_timeout_seconds=30)

        step_context = {
            "step_inputs": {"param1": "value1"},
            "execution_state": "processing"
        }

        # Start monitoring with context
        monitor = service.start_step_timeout_monitoring(
            context=sample_context,
            step=step,
            timeout_config=config,
            step_context=step_context
        )

        # Context should be preserved in monitor
        assert monitor.context_data == step_context

    def test_timeout_escalation_sequence(self, service, sample_context):
        """Test complete timeout escalation sequence."""
        config = TimeoutConfiguration(
            workflow_timeout_seconds=10,
            grace_period_seconds=3
        )

        escalations_performed = []

        # Mock escalation to track calls
        original_escalate = service.escalate_timeout

        def mock_escalate(context, level, timeout_config):
            escalations_performed.append(level)
            return original_escalate(context, level, timeout_config)

        service.escalate_timeout = mock_escalate

        # Simulate escalation sequence
        service.escalate_timeout(sample_context, TimeoutEscalationLevel.WARNING, config)
        service.escalate_timeout(sample_context, TimeoutEscalationLevel.CRITICAL, config)

        assert TimeoutEscalationLevel.WARNING in escalations_performed
        assert TimeoutEscalationLevel.CRITICAL in escalations_performed