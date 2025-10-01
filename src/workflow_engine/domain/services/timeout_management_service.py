"""
TimeoutManagementService domain service for managing execution duration control and timeout enforcement.

This service encapsulates the business logic for managing timeouts at workflow and step levels,
providing real-time timeout monitoring, enforcement, and graceful termination capabilities.
It supports different time units, escalation strategies, and cleanup actions while integrating
with the WorkflowExecutionContext aggregate root and domain events system.

The service follows Domain-Driven Design principles and provides a stateless interface
for timeout management operations, making it thread-safe and suitable for concurrent
workflow execution scenarios.
"""

import asyncio
import logging
import threading
from datetime import datetime, timezone, timedelta
from typing import Dict, Any, Optional, List, Callable, Union
from enum import Enum
from uuid import uuid4
from pydantic import BaseModel, Field, field_validator, ConfigDict

from ..models.execution_context import WorkflowExecutionContext, ExecutionStatus
from ..models.workflow import Workflow, DurationType
from ..models.step import Step
from ..exceptions import (
    WorkflowDomainError,
    TimeoutError,
    StepTimeoutError,
    WorkflowTimeoutError,
    ExecutionTimeoutError
)


# Configure logger for timeout management
logger = logging.getLogger(__name__)


class TimeoutType(str, Enum):
    """Enumeration of timeout types for different execution scopes."""

    WORKFLOW = "workflow"
    STEP = "step"
    ITERATION = "iteration"


class TimeoutStatus(str, Enum):
    """Enumeration of timeout monitor statuses."""

    ACTIVE = "active"
    TIMED_OUT = "timed_out"
    STOPPED = "stopped"
    CANCELLED = "cancelled"
    ERROR = "error"


class TimeoutEscalationLevel(str, Enum):
    """Enumeration of timeout escalation levels."""

    WARNING = "warning"
    CRITICAL = "critical"
    EMERGENCY = "emergency"


class TimeoutConfiguration(BaseModel):
    """Configuration for timeout monitoring and enforcement."""

    workflow_timeout_seconds: float = Field(default=7200, gt=0, description="Maximum workflow execution time in seconds")
    step_timeout_seconds: float = Field(default=300, gt=0, description="Maximum step execution time in seconds")
    grace_period_seconds: float = Field(default=30, ge=0, description="Grace period before forced termination")
    check_interval_seconds: float = Field(default=1.0, gt=0, description="Interval between timeout checks")
    escalation_enabled: bool = Field(default=True, description="Whether to enable timeout escalation")
    warning_threshold_percent: float = Field(default=80.0, ge=0, le=100, description="Percentage of timeout at which to issue warning")

    @field_validator('grace_period_seconds')
    @classmethod
    def validate_grace_period(cls, v, info):
        """Ensure grace period doesn't exceed workflow timeout."""
        if 'workflow_timeout_seconds' in info.data and v > info.data['workflow_timeout_seconds']:
            raise ValueError("grace_period_seconds cannot exceed workflow_timeout_seconds")
        return v

    model_config = ConfigDict(
        json_encoders={datetime: lambda v: v.isoformat()},
        arbitrary_types_allowed=True
    )


class TimeoutResult(BaseModel):
    """Result of a timeout check operation."""

    timed_out: bool = Field(..., description="Whether timeout has occurred")
    timeout_type: TimeoutType = Field(..., description="Type of timeout")
    elapsed_seconds: float = Field(..., description="Elapsed time in seconds")
    remaining_seconds: float = Field(..., description="Remaining time in seconds")
    timeout_threshold_seconds: float = Field(..., description="Timeout threshold in seconds")
    escalation_level: Optional[TimeoutEscalationLevel] = Field(None, description="Current escalation level")
    additional_context: Dict[str, Any] = Field(default_factory=dict, description="Additional context information")

    model_config = ConfigDict(
        arbitrary_types_allowed=True
    )


class StepTimeoutContext(BaseModel):
    """Context information for step-level timeout monitoring."""

    step_id: str = Field(..., description="ID of the step being monitored")
    step_name: str = Field(..., description="Name of the step")
    step_inputs: Optional[Dict[str, Any]] = Field(None, description="Input data for the step")
    execution_state: Optional[str] = Field(None, description="Current execution state")
    started_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc), description="Step start time")

    model_config = ConfigDict(
        json_encoders={datetime: lambda v: v.isoformat()},
        arbitrary_types_allowed=True
    )


class WorkflowTimeoutContext(BaseModel):
    """Context information for workflow-level timeout monitoring."""

    workflow_name: str = Field(..., description="Name of the workflow")
    execution_mode: str = Field(..., description="Execution mode")
    current_iteration: int = Field(..., description="Current iteration number")
    total_iterations: int = Field(..., description="Total planned iterations")
    started_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc), description="Workflow start time")

    model_config = ConfigDict(
        json_encoders={datetime: lambda v: v.isoformat()},
        arbitrary_types_allowed=True
    )


class TimeoutCleanupAction(BaseModel):
    """Represents a cleanup action to be executed on timeout."""

    name: str = Field(..., description="Name of the cleanup action")
    cleanup_function: Callable[[], None] = Field(..., description="Function to execute for cleanup")
    priority: int = Field(default=1, description="Priority of the cleanup action (higher number = higher priority)")
    context_id: Optional[str] = Field(None, description="Context ID this action belongs to")

    model_config = ConfigDict(
        arbitrary_types_allowed=True
    )

    def execute(self) -> bool:
        """
        Execute the cleanup action.

        Returns:
            True if cleanup was successful, False otherwise
        """
        try:
            self.cleanup_function()
            logger.info(f"Cleanup action '{self.name}' executed successfully")
            return True
        except Exception as e:
            logger.error(f"Cleanup action '{self.name}' failed: {str(e)}")
            return False


class TimeoutMonitor(BaseModel):
    """Monitor for tracking timeout status and providing timeout checking capabilities."""

    monitor_id: str = Field(default_factory=lambda: str(uuid4()), description="Unique monitor identifier")
    timeout_type: TimeoutType = Field(..., description="Type of timeout being monitored")
    timeout_config: TimeoutConfiguration = Field(..., description="Timeout configuration")
    started_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc), description="Monitor start time")
    status: TimeoutStatus = Field(default=TimeoutStatus.ACTIVE, description="Current monitor status")
    context_data: Optional[Dict[str, Any]] = Field(None, description="Additional context data")

    model_config = ConfigDict(
        json_encoders={datetime: lambda v: v.isoformat()},
        arbitrary_types_allowed=True
    )

    def get_elapsed_seconds(self) -> float:
        """
        Get the elapsed time since monitoring started.

        Returns:
            Elapsed time in seconds
        """
        return (datetime.now(timezone.utc) - self.started_at).total_seconds()

    def get_remaining_seconds(self) -> float:
        """
        Get the remaining time before timeout.

        Returns:
            Remaining time in seconds (can be negative if timed out)
        """
        elapsed = self.get_elapsed_seconds()
        if self.timeout_type == TimeoutType.WORKFLOW:
            return self.timeout_config.workflow_timeout_seconds - elapsed
        elif self.timeout_type == TimeoutType.STEP:
            return self.timeout_config.step_timeout_seconds - elapsed
        else:
            return 0.0

    def check_timeout(self) -> TimeoutResult:
        """
        Check if timeout has occurred.

        Returns:
            TimeoutResult with timeout status and details
        """
        try:
            elapsed = self.get_elapsed_seconds()
            remaining = self.get_remaining_seconds()

            # Determine timeout threshold based on type
            if self.timeout_type == TimeoutType.WORKFLOW:
                threshold = self.timeout_config.workflow_timeout_seconds
            elif self.timeout_type == TimeoutType.STEP:
                threshold = self.timeout_config.step_timeout_seconds
            else:
                threshold = 0.0

            timed_out = remaining <= 0

            # Update status if timed out
            if timed_out and self.status == TimeoutStatus.ACTIVE:
                self.status = TimeoutStatus.TIMED_OUT

            # Determine escalation level
            escalation_level = None
            if self.timeout_config.escalation_enabled and not timed_out:
                progress_percent = (elapsed / threshold) * 100 if threshold > 0 else 100
                if progress_percent >= 95:
                    escalation_level = TimeoutEscalationLevel.EMERGENCY
                elif progress_percent >= self.timeout_config.warning_threshold_percent:
                    escalation_level = TimeoutEscalationLevel.WARNING

            return TimeoutResult(
                timed_out=timed_out,
                timeout_type=self.timeout_type,
                elapsed_seconds=elapsed,
                remaining_seconds=remaining,
                timeout_threshold_seconds=threshold,
                escalation_level=escalation_level,
                additional_context={
                    "monitor_id": self.monitor_id,
                    "status": self.status.value,
                    "context_data": self.context_data or {}
                }
            )

        except Exception as e:
            logger.error(f"Error checking timeout for monitor {self.monitor_id}: {str(e)}")
            return TimeoutResult(
                timed_out=False,
                timeout_type=self.timeout_type,
                elapsed_seconds=0.0,
                remaining_seconds=0.0,
                timeout_threshold_seconds=0.0,
                additional_context={"error": str(e)}
            )

    def stop(self) -> None:
        """Stop the timeout monitor."""
        if self.status == TimeoutStatus.ACTIVE:
            self.status = TimeoutStatus.STOPPED
            logger.debug(f"Timeout monitor {self.monitor_id} stopped")

    def cancel(self) -> None:
        """Cancel the timeout monitor."""
        self.status = TimeoutStatus.CANCELLED
        logger.debug(f"Timeout monitor {self.monitor_id} cancelled")


class TimeoutManagementService:
    """
    Domain service for managing workflow and step-level timeout control and enforcement.

    This service provides comprehensive timeout management capabilities including:
    - Workflow-level timeout monitoring and enforcement
    - Step-level timeout monitoring and enforcement
    - Real-time timeout checking and escalation
    - Graceful termination with cleanup actions
    - Integration with WorkflowExecutionContext and domain events
    - Support for different time units (seconds, minutes, hours)
    - Asynchronous timeout monitoring support

    The service is stateless except for active monitors and cleanup actions,
    making it suitable for concurrent execution scenarios.
    """

    def __init__(self) -> None:
        """Initialize the timeout management service."""
        # Active monitors by context/step ID
        self._active_monitors: Dict[str, TimeoutMonitor] = {}

        # Cleanup actions by context ID
        self._cleanup_actions: List[TimeoutCleanupAction] = []

        # Thread lock for thread-safe operations
        self._lock = threading.RLock()

        logger.info("TimeoutManagementService initialized")

    def calculate_timeout_seconds(self, duration: int, duration_type: DurationType) -> float:
        """
        Convert duration with type to seconds.

        Args:
            duration: Duration value
            duration_type: Type of duration (SECONDS, MINUTES, HOURS)

        Returns:
            Duration in seconds
        """
        duration_multipliers = {
            DurationType.SECONDS: 1,
            DurationType.MINUTES: 60,
            DurationType.HOURS: 3600
        }

        multiplier = duration_multipliers.get(duration_type, 1)
        return duration * multiplier

    def create_workflow_timeout_configuration(
        self,
        workflow: Workflow,
        custom_config: Optional[TimeoutConfiguration] = None
    ) -> TimeoutConfiguration:
        """
        Create timeout configuration from workflow settings.

        Args:
            workflow: Workflow to create configuration for
            custom_config: Optional custom configuration to override defaults

        Returns:
            TimeoutConfiguration with workflow-specific settings
        """
        # Calculate workflow timeout from workflow settings
        workflow_timeout_seconds = self.calculate_timeout_seconds(
            workflow.settings.max_duration,
            workflow.settings.max_duration_type
        )

        # Use custom config as base or create default
        if custom_config:
            config = custom_config.model_copy()
            config.workflow_timeout_seconds = workflow_timeout_seconds
        else:
            config = TimeoutConfiguration(
                workflow_timeout_seconds=workflow_timeout_seconds
            )

        return config

    def create_step_timeout_configuration(
        self,
        step: Step,
        custom_config: Optional[TimeoutConfiguration] = None
    ) -> TimeoutConfiguration:
        """
        Create timeout configuration from step settings.

        Args:
            step: Step to create configuration for
            custom_config: Optional custom configuration to override defaults

        Returns:
            TimeoutConfiguration with step-specific settings
        """
        step_timeout_seconds = step.timeout or 300  # Default 5 minutes

        # Use custom config as base or create default
        if custom_config:
            config = custom_config.model_copy()
            config.step_timeout_seconds = step_timeout_seconds
        else:
            config = TimeoutConfiguration(
                step_timeout_seconds=step_timeout_seconds
            )

        return config

    def start_workflow_timeout_monitoring(
        self,
        context: WorkflowExecutionContext,
        timeout_config: TimeoutConfiguration,
        workflow_context: Optional[WorkflowTimeoutContext] = None
    ) -> TimeoutMonitor:
        """
        Start timeout monitoring for a workflow execution.

        Args:
            context: Workflow execution context
            timeout_config: Timeout configuration
            workflow_context: Optional workflow-specific context

        Returns:
            TimeoutMonitor instance for the workflow
        """
        with self._lock:
            monitor = TimeoutMonitor(
                timeout_type=TimeoutType.WORKFLOW,
                timeout_config=timeout_config,
                context_data={
                    "execution_id": context.execution_id,
                    "workflow_name": context.workflow.name,
                    "workflow_context": workflow_context.model_dump() if workflow_context else None
                }
            )

            self._active_monitors[context.execution_id] = monitor

            logger.info(
                f"Started workflow timeout monitoring for execution {context.execution_id} "
                f"with {timeout_config.workflow_timeout_seconds}s timeout"
            )

            return monitor

    def start_step_timeout_monitoring(
        self,
        context: WorkflowExecutionContext,
        step: Step,
        timeout_config: TimeoutConfiguration,
        step_context: Optional[Dict[str, Any]] = None
    ) -> TimeoutMonitor:
        """
        Start timeout monitoring for a step execution.

        Args:
            context: Workflow execution context
            step: Step being monitored
            timeout_config: Timeout configuration
            step_context: Optional step-specific context

        Returns:
            TimeoutMonitor instance for the step
        """
        with self._lock:
            monitor_id = f"{context.execution_id}:step:{step.id}"

            monitor = TimeoutMonitor(
                monitor_id=monitor_id,
                timeout_type=TimeoutType.STEP,
                timeout_config=timeout_config,
                context_data={
                    "execution_id": context.execution_id,
                    "step_id": step.id,
                    "step_name": step.name,
                    "step_context": step_context or {}
                }
            )

            self._active_monitors[monitor_id] = monitor

            logger.info(
                f"Started step timeout monitoring for step {step.id} in execution {context.execution_id} "
                f"with {timeout_config.step_timeout_seconds}s timeout"
            )

            return monitor

    def check_workflow_timeout(self, context: WorkflowExecutionContext) -> TimeoutResult:
        """
        Check if workflow execution has timed out.

        Args:
            context: Workflow execution context

        Returns:
            TimeoutResult with timeout status
        """
        with self._lock:
            monitor = self._active_monitors.get(context.execution_id)
            if not monitor:
                # No active monitor - assume no timeout
                return TimeoutResult(
                    timed_out=False,
                    timeout_type=TimeoutType.WORKFLOW,
                    elapsed_seconds=0.0,
                    remaining_seconds=0.0,
                    timeout_threshold_seconds=0.0,
                    additional_context={"error": "No active monitor found"}
                )

            return monitor.check_timeout()

    def check_step_timeout(self, context: WorkflowExecutionContext, step: Step) -> TimeoutResult:
        """
        Check if step execution has timed out.

        Args:
            context: Workflow execution context
            step: Step being checked

        Returns:
            TimeoutResult with timeout status
        """
        with self._lock:
            monitor_id = f"{context.execution_id}:step:{step.id}"
            monitor = self._active_monitors.get(monitor_id)
            if not monitor:
                # No active monitor - assume no timeout
                return TimeoutResult(
                    timed_out=False,
                    timeout_type=TimeoutType.STEP,
                    elapsed_seconds=0.0,
                    remaining_seconds=0.0,
                    timeout_threshold_seconds=0.0,
                    additional_context={"error": "No active monitor found"}
                )

            return monitor.check_timeout()

    def handle_workflow_timeout(
        self,
        context: WorkflowExecutionContext,
        timeout_config: TimeoutConfiguration,
        timeout_context: Optional[Dict[str, Any]] = None
    ) -> None:
        """
        Handle workflow timeout by updating context and raising events.

        Args:
            context: Workflow execution context
            timeout_config: Timeout configuration
            timeout_context: Additional timeout context
        """
        # Update execution context status
        context.status = ExecutionStatus.TIMEOUT
        context.completed_at = datetime.now(timezone.utc)
        if context.started_at:
            context.duration_seconds = (context.completed_at - context.started_at).total_seconds()

        # Prepare timeout context for event
        event_context = {
            "timeout_config": {
                "workflow_timeout_seconds": timeout_config.workflow_timeout_seconds,
                "grace_period_seconds": timeout_config.grace_period_seconds
            }
        }
        if timeout_context:
            event_context.update(timeout_context)

        # Raise timeout event through the context
        context.raise_timeout_event(event_context)

        logger.warning(
            f"Workflow execution {context.execution_id} timed out after "
            f"{context.duration_seconds:.2f}s (max: {timeout_config.workflow_timeout_seconds}s)"
        )

    def handle_step_timeout(
        self,
        context: WorkflowExecutionContext,
        step: Step,
        timeout_config: TimeoutConfiguration,
        step_context: Optional[Dict[str, Any]] = None
    ) -> None:
        """
        Handle step timeout by raising step failed event.

        Args:
            context: Workflow execution context
            step: Step that timed out
            timeout_config: Timeout configuration
            step_context: Additional step context
        """
        error_message = (
            f"Step '{step.name}' (ID: {step.id}) timed out after "
            f"{timeout_config.step_timeout_seconds} seconds"
        )

        # Calculate duration if possible
        duration_seconds = None
        if step_context and "started_at" in step_context:
            try:
                started_at = step_context["started_at"]
                if isinstance(started_at, str):
                    started_at = datetime.fromisoformat(started_at.replace('Z', '+00:00'))
                duration_seconds = (datetime.now(timezone.utc) - started_at).total_seconds()
            except Exception:
                pass

        # Raise step failed event
        context.raise_step_failed_event(
            step_id=step.id,
            step_name=step.name,
            error_message=error_message,
            error_type="step_timeout",
            duration_seconds=duration_seconds,
            error_context={
                "timeout_config": {
                    "step_timeout_seconds": timeout_config.step_timeout_seconds,
                    "grace_period_seconds": timeout_config.grace_period_seconds
                },
                "step_context": step_context or {}
            }
        )

        logger.warning(f"Step {step.id} in execution {context.execution_id} timed out")

    def escalate_timeout(
        self,
        context: WorkflowExecutionContext,
        escalation_level: TimeoutEscalationLevel,
        timeout_config: TimeoutConfiguration
    ) -> bool:
        """
        Escalate timeout based on escalation level.

        Args:
            context: Workflow execution context
            escalation_level: Level of escalation
            timeout_config: Timeout configuration

        Returns:
            True if escalation was successful, False otherwise
        """
        try:
            if escalation_level == TimeoutEscalationLevel.WARNING:
                # Issue warning but continue execution
                logger.warning(
                    f"Timeout warning for execution {context.execution_id}: "
                    f"approaching timeout limit"
                )
                return True

            elif escalation_level == TimeoutEscalationLevel.CRITICAL:
                # Mark as timed out and raise events
                self.handle_workflow_timeout(
                    context=context,
                    timeout_config=timeout_config,
                    timeout_context={"escalation_level": escalation_level.value}
                )
                return True

            elif escalation_level == TimeoutEscalationLevel.EMERGENCY:
                # Immediate termination with cleanup
                return self.perform_graceful_termination(context, timeout_config)

            return False

        except Exception as e:
            logger.error(f"Error during timeout escalation: {str(e)}")
            return False

    def perform_graceful_termination(
        self,
        context: WorkflowExecutionContext,
        timeout_config: TimeoutConfiguration
    ) -> bool:
        """
        Perform graceful termination with cleanup actions.

        Args:
            context: Workflow execution context
            timeout_config: Timeout configuration

        Returns:
            True if termination was successful, False otherwise
        """
        try:
            logger.info(f"Starting graceful termination for execution {context.execution_id}")

            # Execute cleanup actions
            cleanup_success = self.execute_cleanup_actions(context.execution_id)

            # Wait for grace period
            if timeout_config.grace_period_seconds > 0:
                import time
                time.sleep(timeout_config.grace_period_seconds)

            # Update context status
            if context.status == ExecutionStatus.RUNNING:
                context.status = ExecutionStatus.TIMEOUT
                context.completed_at = datetime.now(timezone.utc)
                if context.started_at:
                    context.duration_seconds = (context.completed_at - context.started_at).total_seconds()

                # Raise timeout event
                context.raise_timeout_event({
                    "termination_type": "graceful",
                    "cleanup_success": cleanup_success
                })

            logger.info(f"Graceful termination completed for execution {context.execution_id}")
            return True

        except Exception as e:
            logger.error(f"Error during graceful termination: {str(e)}")
            return False

    def add_cleanup_action(
        self,
        context_id: str,
        action: TimeoutCleanupAction
    ) -> None:
        """
        Add a cleanup action for a specific context.

        Args:
            context_id: Context ID the action belongs to
            action: Cleanup action to add
        """
        with self._lock:
            action.context_id = context_id
            self._cleanup_actions.append(action)
            logger.debug(f"Added cleanup action '{action.name}' for context {context_id}")

    def execute_cleanup_actions(self, context_id: str) -> bool:
        """
        Execute all cleanup actions for a specific context.

        Args:
            context_id: Context ID to execute cleanup for

        Returns:
            True if all cleanup actions succeeded, False otherwise
        """
        with self._lock:
            # Find cleanup actions for this context
            context_actions = [
                action for action in self._cleanup_actions
                if action.context_id == context_id
            ]

            if not context_actions:
                logger.debug(f"No cleanup actions found for context {context_id}")
                return True

            # Sort by priority (higher number = higher priority)
            context_actions.sort(key=lambda x: x.priority, reverse=True)

            # Execute actions
            success_count = 0
            for action in context_actions:
                try:
                    if action.execute():
                        success_count += 1
                except Exception as e:
                    logger.error(f"Error executing cleanup action '{action.name}': {str(e)}")

            # Remove executed actions
            self._cleanup_actions = [
                action for action in self._cleanup_actions
                if action.context_id != context_id
            ]

            success = success_count == len(context_actions)
            logger.info(
                f"Executed {success_count}/{len(context_actions)} cleanup actions "
                f"for context {context_id}"
            )

            return success

    def stop_timeout_monitoring(self, context_id: str) -> bool:
        """
        Stop timeout monitoring for a specific context.

        Args:
            context_id: Context ID to stop monitoring for

        Returns:
            True if monitoring was stopped, False otherwise
        """
        with self._lock:
            stopped_count = 0
            keys_to_remove = []

            for monitor_id, monitor in self._active_monitors.items():
                if monitor_id == context_id or monitor_id.startswith(f"{context_id}:"):
                    monitor.stop()
                    keys_to_remove.append(monitor_id)
                    stopped_count += 1

            # Remove stopped monitors
            for key in keys_to_remove:
                del self._active_monitors[key]

            if stopped_count > 0:
                logger.info(f"Stopped {stopped_count} timeout monitors for context {context_id}")

            return stopped_count > 0

    def get_all_timeout_results(self, context_id: str) -> List[TimeoutResult]:
        """
        Get timeout results for all monitors related to a context.

        Args:
            context_id: Context ID to get results for

        Returns:
            List of timeout results
        """
        with self._lock:
            results = []
            for monitor_id, monitor in self._active_monitors.items():
                if monitor_id == context_id or monitor_id.startswith(f"{context_id}:"):
                    results.append(monitor.check_timeout())

            return results

    async def monitor_timeout_async(
        self,
        context: WorkflowExecutionContext,
        timeout_config: TimeoutConfiguration,
        callback: Optional[Callable[[TimeoutResult], None]] = None
    ) -> TimeoutResult:
        """
        Asynchronously monitor timeout for a workflow execution.

        Args:
            context: Workflow execution context
            timeout_config: Timeout configuration
            callback: Optional callback function for timeout events

        Returns:
            Final timeout result
        """
        monitor = self.start_workflow_timeout_monitoring(context, timeout_config)

        try:
            while monitor.status == TimeoutStatus.ACTIVE:
                result = monitor.check_timeout()

                if callback:
                    callback(result)

                if result.timed_out:
                    return result

                # Wait for check interval
                await asyncio.sleep(timeout_config.check_interval_seconds)

        except asyncio.CancelledError:
            monitor.cancel()
            raise

        # Return final result
        return monitor.check_timeout()