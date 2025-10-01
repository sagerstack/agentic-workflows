"""
WorkflowExecutionContext aggregate root for managing workflow execution state.

This module provides the core aggregate root for tracking and managing the execution
state of workflows across multiple iterations, following Domain-Driven Design principles.
"""

from datetime import datetime, timezone
from typing import Dict, List, Any, Optional, Union
from uuid import uuid4
from enum import Enum
from pydantic import BaseModel, Field, field_validator, model_validator, ConfigDict

from .workflow import Workflow, ExecutionMode
from .step import Step
from ..exceptions import WorkflowDomainError
from ..events.base import DomainEvent
from ..events.lifecycle_events import (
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


class ExecutionStatus(str, Enum):
    """Enumeration of possible workflow execution statuses."""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    TIMEOUT = "timeout"


class StepExecutionResult(BaseModel):
    """Represents the result of executing a single step."""

    step_id: str = Field(..., description="ID of the executed step")
    status: ExecutionStatus = Field(..., description="Execution status of the step")
    output: Any = Field(None, description="Output data from step execution")
    error_message: Optional[str] = Field(None, description="Error message if step failed")
    started_at: datetime = Field(..., description="Step execution start time")
    completed_at: Optional[datetime] = Field(None, description="Step execution completion time")
    duration_seconds: Optional[float] = Field(None, description="Step execution duration in seconds")
    resolved_prompt: Optional[str] = Field(None, description="The actual resolved prompt sent to the agent after variable substitution")

    @field_validator('completed_at')
    @classmethod
    def validate_completed_at(cls, v, info):
        """Ensure completed_at is after started_at when provided."""
        if v is not None and info.data.get('started_at'):
            if v < info.data['started_at']:
                raise ValueError("completed_at must be after started_at")
        return v

    @model_validator(mode='after')
    def validate_duration_consistency(self):
        """Calculate duration when both timestamps are available."""
        if self.started_at and self.completed_at:
            calculated_duration = (self.completed_at - self.started_at).total_seconds()
            if self.duration_seconds is None:
                self.duration_seconds = calculated_duration
            elif abs(self.duration_seconds - calculated_duration) > 0.1:  # Allow small floating point differences
                raise ValueError("duration_seconds must match the difference between timestamps")
        return self


class IterationResult(BaseModel):
    """Represents the result of executing all steps in a single iteration."""

    iteration_number: int = Field(..., ge=1, description="Iteration number (1-based)")
    status: ExecutionStatus = Field(..., description="Overall iteration status")
    step_results: List[StepExecutionResult] = Field(default_factory=list, description="Results of individual steps")
    started_at: datetime = Field(..., description="Iteration start time")
    completed_at: Optional[datetime] = Field(None, description="Iteration completion time")
    duration_seconds: Optional[float] = Field(None, description="Iteration duration in seconds")

    @field_validator('step_results')
    @classmethod
    def validate_step_results_order(cls, v):
        """Ensure step results maintain chronological order."""
        if len(v) > 1:
            for i in range(1, len(v)):
                if v[i].started_at < v[i-1].started_at:
                    raise ValueError("Step results must be in chronological order")
        return v

    def get_step_output(self, step_id: str) -> Any:
        """
        Retrieve the output of a specific step by its ID.

        Args:
            step_id: The ID of the step to retrieve output for

        Returns:
            The output data from the step, or None if not found

        Raises:
            StepExecutionError: If step was not executed or failed
        """
        for result in self.step_results:
            if result.step_id == step_id:
                if result.status == ExecutionStatus.COMPLETED:
                    return result.output
                elif result.status == ExecutionStatus.FAILED:
                    from ..exceptions import StepExecutionError
                    raise StepExecutionError(f"Step '{step_id}' failed: {result.error_message}")
                else:
                    from ..exceptions import StepExecutionError
                    raise StepExecutionError(f"Step '{step_id}' has not completed successfully (status: {result.status})")

        from ..exceptions import StepExecutionError
        raise StepExecutionError(f"Step '{step_id}' not found in iteration {self.iteration_number}")

    def is_successful(self) -> bool:
        """Check if the iteration completed successfully."""
        return (self.status == ExecutionStatus.COMPLETED and
                all(result.status == ExecutionStatus.COMPLETED for result in self.step_results))


class WorkflowExecutionContext(BaseModel):
    """
    Aggregate root for managing workflow execution state across multiple iterations.

    This class encapsulates all state related to workflow execution, including
    iteration tracking, step outputs, timing information, and status management.
    It follows DDD principles by maintaining consistency boundaries and providing
    a clear interface for workflow execution operations.

    As an aggregate root, it also manages domain events for the workflow execution lifecycle.
    """

    execution_id: str = Field(default_factory=lambda: str(uuid4()), description="Unique execution identifier")
    workflow: Workflow = Field(..., description="The workflow being executed")
    status: ExecutionStatus = Field(default=ExecutionStatus.PENDING, description="Current execution status")
    current_iteration: int = Field(default=0, ge=0, description="Current iteration number (0-based)")
    max_iterations: Optional[int] = Field(default=None, description="Maximum allowed iterations")
    execution_mode: Optional[ExecutionMode] = Field(default=None, description="Execution mode (SINGLE or LOOP)")

    # Timing information
    started_at: Optional[datetime] = Field(None, description="Execution start time")
    completed_at: Optional[datetime] = Field(None, description="Execution completion time")
    duration_seconds: Optional[float] = Field(None, description="Total execution duration in seconds")
    max_duration_seconds: int = Field(default=7200, gt=0, description="Maximum allowed duration in seconds")

    # Execution results
    iteration_results: List[IterationResult] = Field(default_factory=list, description="Results from each iteration")
    global_context: Dict[str, Any] = Field(default_factory=dict, description="Global context shared across iterations")

    # Error tracking
    error_message: Optional[str] = Field(None, description="Error message if execution failed")

    # Note: Private attributes in Pydantic v2 should be declared as model_config private_attributes

    model_config = ConfigDict(
        json_encoders={datetime: lambda v: v.isoformat()},
        arbitrary_types_allowed=True,
        validate_assignment=True
    )

    def __init__(self, **data):
        super().__init__(**data)
        # Initialize domain events collection
        self._domain_events: List[DomainEvent] = []
        self._version: int = 1
        self._correlation_id: Optional[str] = data.get('correlation_id')

    # Domain Event Management Methods

    def set_correlation_id(self, correlation_id: str) -> None:
        """Set the correlation ID for event tracing."""
        self._correlation_id = correlation_id

    def raise_event(self, event: DomainEvent) -> None:
        """
        Raise a domain event from this aggregate.

        Args:
            event: The domain event to raise
        """
        self._domain_events.append(event)

    def get_domain_events(self) -> List[DomainEvent]:
        """Get all domain events raised by this aggregate."""
        return self._domain_events.copy()

    def clear_domain_events(self) -> None:
        """Clear all domain events (typically called after publishing)."""
        self._domain_events.clear()

    def mark_events_as_committed(self) -> None:
        """Mark events as committed and increment version."""
        self._version += len(self._domain_events)
        self.clear_domain_events()

    @property
    def version(self) -> int:
        """Get the current version of this aggregate."""
        return self._version

    # Helper methods for raising step-level events

    def raise_step_started_event(self, step_id: str, step_name: str, step_type: str, step_inputs: Optional[Dict[str, Any]] = None) -> None:
        """
        Raise a StepStarted domain event.

        Args:
            step_id: ID of the step that started
            step_name: Name of the step
            step_type: Type of the step
            step_inputs: Input data for the step
        """
        event = StepStarted(
            aggregate_id=self.execution_id,
            workflow_name=self.workflow.name,
            iteration_number=self.current_iteration,
            step_id=step_id,
            step_name=step_name,
            step_type=step_type,
            started_at=datetime.now(timezone.utc),
            step_inputs=step_inputs,
            correlation_id=self._correlation_id,
        )
        self.raise_event(event)

    def raise_step_completed_event(self, step_id: str, step_name: str, duration_seconds: float, step_output: Any = None) -> None:
        """
        Raise a StepCompleted domain event.

        Args:
            step_id: ID of the step that completed
            step_name: Name of the step
            duration_seconds: Duration of step execution
            step_output: Output data from the step
        """
        event = StepCompleted(
            aggregate_id=self.execution_id,
            workflow_name=self.workflow.name,
            iteration_number=self.current_iteration,
            step_id=step_id,
            step_name=step_name,
            completed_at=datetime.now(timezone.utc),
            duration_seconds=duration_seconds,
            step_output=step_output,
            correlation_id=self._correlation_id,
        )
        self.raise_event(event)

    def raise_step_failed_event(
        self,
        step_id: str,
        step_name: str,
        error_message: str,
        error_type: str,
        duration_seconds: Optional[float] = None,
        error_context: Optional[Dict[str, Any]] = None
    ) -> None:
        """
        Raise a StepFailed domain event.

        Args:
            step_id: ID of the step that failed
            step_name: Name of the step
            error_message: Error message from the failure
            error_type: Type of error that occurred
            duration_seconds: Duration before failure
            error_context: Additional error context
        """
        event = StepFailed(
            aggregate_id=self.execution_id,
            workflow_name=self.workflow.name,
            iteration_number=self.current_iteration,
            step_id=step_id,
            step_name=step_name,
            failed_at=datetime.now(timezone.utc),
            error_message=error_message,
            error_type=error_type,
            duration_seconds=duration_seconds,
            error_context=error_context,
            correlation_id=self._correlation_id,
        )
        self.raise_event(event)

    def raise_timeout_event(self, timeout_context: Optional[Dict[str, Any]] = None) -> None:
        """
        Raise an ExecutionTimedOut domain event.

        Args:
            timeout_context: Additional context about the timeout
        """
        timed_out_at = datetime.now(timezone.utc)
        duration_seconds = (timed_out_at - self.started_at).total_seconds() if self.started_at else 0

        event = ExecutionTimedOut(
            aggregate_id=self.execution_id,
            workflow_name=self.workflow.name,
            timed_out_at=timed_out_at,
            duration_seconds=duration_seconds,
            max_duration_seconds=self.max_duration_seconds,
            current_iteration=self.current_iteration,
            timeout_context=timeout_context,
            correlation_id=self._correlation_id,
        )
        self.raise_event(event)

    def update_context_variable(self, variable_name: str, new_value: Any, update_source: str = "system") -> None:
        """
        Update a context variable and raise a ContextVariableUpdated event.

        Args:
            variable_name: Name of the variable to update
            new_value: New value for the variable
            update_source: Source of the update (e.g., "step_output", "user_input", "system")
        """
        old_value = self.global_context.get(variable_name)
        self.global_context[variable_name] = new_value

        # Raise ContextVariableUpdated domain event
        event = ContextVariableUpdated(
            aggregate_id=self.execution_id,
            workflow_name=self.workflow.name,
            iteration_number=self.current_iteration,
            variable_name=variable_name,
            old_value=old_value,
            new_value=new_value,
            updated_at=datetime.now(timezone.utc),
            update_source=update_source,
            correlation_id=self._correlation_id,
        )
        self.raise_event(event)


    @model_validator(mode='after')
    def validate_and_initialize_workflow_settings(self):
        """Initialize and validate workflow settings consistency."""
        if self.workflow:
            # Initialize from workflow settings if not provided
            if self.execution_mode is None:
                # Use __dict__ to bypass validation and prevent recursion
                self.__dict__['execution_mode'] = self.workflow.settings.execution_mode
            if self.max_iterations is None:
                # Use __dict__ to bypass validation and prevent recursion
                self.__dict__['max_iterations'] = self.workflow.settings.max_iterations

            # Validate execution mode and max_iterations consistency
            if self.execution_mode == ExecutionMode.SINGLE and self.max_iterations != 1:
                raise ValueError("max_iterations must be 1 for SINGLE execution mode")

            # Convert workflow duration to seconds if using default
            if self.max_duration_seconds == 7200:  # Default value
                duration_multipliers = {
                    'seconds': 1,
                    'minutes': 60,
                    'hours': 3600
                }
                multiplier = duration_multipliers.get(self.workflow.settings.max_duration_type.value, 1)
                # Use __dict__ to bypass validation and prevent recursion
                self.__dict__['max_duration_seconds'] = self.workflow.settings.max_duration * multiplier

        # Ensure required fields are set
        if self.execution_mode is None:
            raise ValueError("execution_mode is required")
        if self.max_iterations is None:
            raise ValueError("max_iterations is required")

        return self

    def start_execution(self) -> None:
        """
        Start the workflow execution.

        Raises:
            ExecutionStateError: If execution is already in progress or completed
        """
        if self.status != ExecutionStatus.PENDING:
            from ..exceptions import ExecutionStateError
            raise ExecutionStateError(f"Cannot start execution in status: {self.status.value}")

        self.status = ExecutionStatus.RUNNING
        self.started_at = datetime.now(timezone.utc)
        self.current_iteration = 0

        # Raise WorkflowStarted domain event
        event = WorkflowStarted(
            aggregate_id=self.execution_id,
            workflow_name=self.workflow.name,
            execution_mode=self.execution_mode.value,
            max_iterations=self.max_iterations,
            max_duration_seconds=self.max_duration_seconds,
            started_at=self.started_at,
            global_context=self.global_context.copy(),
            correlation_id=self._correlation_id,
        )
        self.raise_event(event)

    def start_iteration(self) -> int:
        """
        Start a new iteration.

        Returns:
            The iteration number (1-based) that was started

        Raises:
            ExecutionStateError: If execution is not running or max iterations exceeded
        """
        if self.status != ExecutionStatus.RUNNING:
            from ..exceptions import ExecutionStateError
            raise ExecutionStateError(f"Cannot start iteration when execution status is: {self.status.value}")

        if self.current_iteration >= self.max_iterations:
            from ..exceptions import ExecutionStateError
            raise ExecutionStateError(f"Maximum iterations ({self.max_iterations}) exceeded")

        self.current_iteration += 1

        # Create new iteration result
        iteration_started_at = datetime.now(timezone.utc)
        iteration_result = IterationResult(
            iteration_number=self.current_iteration,
            status=ExecutionStatus.RUNNING,
            started_at=iteration_started_at
        )
        self.iteration_results.append(iteration_result)

        # Raise IterationStarted domain event
        event = IterationStarted(
            aggregate_id=self.execution_id,
            workflow_name=self.workflow.name,
            iteration_number=self.current_iteration,
            started_at=iteration_started_at,
            total_steps=len(self.workflow.steps),
            iteration_context=self.global_context.copy(),
            correlation_id=self._correlation_id,
        )
        self.raise_event(event)

        return self.current_iteration

    def complete_iteration(self, step_results: List[StepExecutionResult]) -> None:
        """
        Complete the current iteration with step results.

        Args:
            step_results: List of step execution results for this iteration

        Raises:
            ExecutionStateError: If no iteration is in progress
            ValueError: If step results are invalid
        """
        if not self.iteration_results or self.iteration_results[-1].status != ExecutionStatus.RUNNING:
            from ..exceptions import ExecutionStateError
            raise ExecutionStateError("No iteration in progress to complete")

        current_iteration_result = self.iteration_results[-1]

        # Validate step results match workflow steps
        workflow_step_ids = {step.id for step in self.workflow.steps}
        result_step_ids = {result.step_id for result in step_results}

        if workflow_step_ids != result_step_ids:
            missing_steps = workflow_step_ids - result_step_ids
            extra_steps = result_step_ids - workflow_step_ids
            error_msg = []
            if missing_steps:
                error_msg.append(f"Missing step results: {missing_steps}")
            if extra_steps:
                error_msg.append(f"Unexpected step results: {extra_steps}")
            raise ValueError("; ".join(error_msg))

        # Update iteration result
        current_iteration_result.step_results = step_results
        current_iteration_result.completed_at = datetime.now(timezone.utc)
        current_iteration_result.duration_seconds = (
            current_iteration_result.completed_at - current_iteration_result.started_at
        ).total_seconds()

        # Determine iteration status and raise appropriate events
        successful_steps = sum(1 for result in step_results if result.status == ExecutionStatus.COMPLETED)
        failed_steps = len(step_results) - successful_steps

        if all(result.status == ExecutionStatus.COMPLETED for result in step_results):
            current_iteration_result.status = ExecutionStatus.COMPLETED

            # Raise IterationCompleted domain event
            step_outputs = {result.step_id: result.output for result in step_results
                          if result.status == ExecutionStatus.COMPLETED}
            event = IterationCompleted(
                aggregate_id=self.execution_id,
                workflow_name=self.workflow.name,
                iteration_number=current_iteration_result.iteration_number,
                completed_at=current_iteration_result.completed_at,
                duration_seconds=current_iteration_result.duration_seconds,
                successful_steps=successful_steps,
                total_steps=len(step_results),
                step_outputs=step_outputs,
                correlation_id=self._correlation_id,
            )
            self.raise_event(event)
        else:
            current_iteration_result.status = ExecutionStatus.FAILED

            # Raise IterationFailed domain event
            failed_step_details = [
                {
                    "step_id": result.step_id,
                    "error_message": result.error_message,
                    "status": result.status.value
                }
                for result in step_results
                if result.status != ExecutionStatus.COMPLETED
            ]

            event = IterationFailed(
                aggregate_id=self.execution_id,
                workflow_name=self.workflow.name,
                iteration_number=current_iteration_result.iteration_number,
                failed_at=current_iteration_result.completed_at,
                error_message="One or more steps failed in iteration",
                successful_steps=successful_steps,
                failed_steps=failed_steps,
                failed_step_details=failed_step_details,
                correlation_id=self._correlation_id,
            )
            self.raise_event(event)

            # For failed iterations, mark execution as failed
            self.fail_execution("One or more steps failed in iteration")

    def complete_execution(self) -> None:
        """
        Complete the workflow execution successfully.

        Raises:
            ExecutionStateError: If execution is not running or has incomplete iterations
        """
        if self.status != ExecutionStatus.RUNNING:
            from ..exceptions import ExecutionStateError
            raise ExecutionStateError(f"Cannot complete execution in status: {self.status.value}")

        # Ensure current iteration is completed
        if (self.iteration_results and
            self.iteration_results[-1].status == ExecutionStatus.RUNNING):
            from ..exceptions import ExecutionStateError
            raise ExecutionStateError("Cannot complete execution with incomplete iteration")

        self.status = ExecutionStatus.COMPLETED
        self.completed_at = datetime.now(timezone.utc)
        if self.started_at:
            self.duration_seconds = (self.completed_at - self.started_at).total_seconds()

        # Raise WorkflowCompleted domain event
        successful_iterations = len([ir for ir in self.iteration_results if ir.status == ExecutionStatus.COMPLETED])
        total_steps_executed = sum(len(ir.step_results) for ir in self.iteration_results)

        event = WorkflowCompleted(
            aggregate_id=self.execution_id,
            workflow_name=self.workflow.name,
            completed_at=self.completed_at,
            duration_seconds=self.duration_seconds,
            total_iterations=len(self.iteration_results),
            successful_iterations=successful_iterations,
            total_steps_executed=total_steps_executed,
            final_context=self.global_context.copy(),
            correlation_id=self._correlation_id,
        )
        self.raise_event(event)

    def fail_execution(self, error_message: str) -> None:
        """
        Mark the execution as failed with an error message.

        Args:
            error_message: Description of the failure
        """
        self.status = ExecutionStatus.FAILED
        self.error_message = error_message
        self.completed_at = datetime.now(timezone.utc)
        if self.started_at:
            self.duration_seconds = (self.completed_at - self.started_at).total_seconds()

        # Mark current iteration as failed if it's running
        failed_step_id = None
        if (self.iteration_results and
            self.iteration_results[-1].status == ExecutionStatus.RUNNING):
            self.iteration_results[-1].status = ExecutionStatus.FAILED
            self.iteration_results[-1].completed_at = self.completed_at

            # Try to identify the failed step
            current_iteration = self.iteration_results[-1]
            for step_result in current_iteration.step_results:
                if step_result.status == ExecutionStatus.FAILED:
                    failed_step_id = step_result.step_id
                    break

        # Raise WorkflowFailed domain event
        completed_iterations = len([ir for ir in self.iteration_results if ir.status == ExecutionStatus.COMPLETED])

        event = WorkflowFailed(
            aggregate_id=self.execution_id,
            workflow_name=self.workflow.name,
            failed_at=self.completed_at,
            error_message=error_message,
            failure_reason="execution_failed",
            current_iteration=self.current_iteration,
            completed_iterations=completed_iterations,
            failed_step_id=failed_step_id,
            error_context={"global_context": self.global_context.copy()},
            correlation_id=self._correlation_id,
        )
        self.raise_event(event)

    def cancel_execution(self) -> None:
        """Cancel the workflow execution."""
        if self.status in [ExecutionStatus.COMPLETED, ExecutionStatus.FAILED]:
            from ..exceptions import ExecutionStateError
            raise ExecutionStateError(f"Cannot cancel execution in status: {self.status.value}")

        self.status = ExecutionStatus.CANCELLED
        self.completed_at = datetime.now(timezone.utc)
        if self.started_at:
            self.duration_seconds = (self.completed_at - self.started_at).total_seconds()

        # Mark current iteration as cancelled if it's running
        if (self.iteration_results and
            self.iteration_results[-1].status == ExecutionStatus.RUNNING):
            self.iteration_results[-1].status = ExecutionStatus.CANCELLED
            self.iteration_results[-1].completed_at = self.completed_at

        # Raise WorkflowCancelled domain event
        completed_iterations = len([ir for ir in self.iteration_results if ir.status == ExecutionStatus.COMPLETED])

        event = WorkflowCancelled(
            aggregate_id=self.execution_id,
            workflow_name=self.workflow.name,
            cancelled_at=self.completed_at,
            cancellation_reason="user_cancelled",
            current_iteration=self.current_iteration,
            completed_iterations=completed_iterations,
            correlation_id=self._correlation_id,
        )
        self.raise_event(event)

    def get_step_output(self, step_id: str, iteration: Optional[int] = None) -> Any:
        """
        Retrieve step output from a specific iteration or the latest iteration.

        Args:
            step_id: The ID of the step to retrieve output for
            iteration: Specific iteration number (1-based). If None, uses latest iteration.

        Returns:
            The output data from the step

        Raises:
            StepExecutionError: If step was not found or failed
            ValueError: If iteration number is invalid
        """
        if not self.iteration_results:
            from ..exceptions import StepExecutionError
            raise StepExecutionError("No iterations have been executed")

        if iteration is None:
            # Use the latest iteration
            target_iteration = self.iteration_results[-1]
        else:
            # Find specific iteration
            target_iteration = None
            for iter_result in self.iteration_results:
                if iter_result.iteration_number == iteration:
                    target_iteration = iter_result
                    break

            if target_iteration is None:
                raise ValueError(f"Iteration {iteration} not found")

        return target_iteration.get_step_output(step_id)

    def get_all_step_outputs(self, iteration: Optional[int] = None) -> Dict[str, Any]:
        """
        Retrieve all step outputs from a specific iteration or the latest iteration.

        Args:
            iteration: Specific iteration number (1-based). If None, uses latest iteration.

        Returns:
            Dictionary mapping step IDs to their outputs

        Raises:
            ValueError: If iteration number is invalid
        """
        if not self.iteration_results:
            return {}

        if iteration is None:
            target_iteration = self.iteration_results[-1]
        else:
            target_iteration = None
            for iter_result in self.iteration_results:
                if iter_result.iteration_number == iteration:
                    target_iteration = iter_result
                    break

            if target_iteration is None:
                raise ValueError(f"Iteration {iteration} not found")

        outputs = {}
        for result in target_iteration.step_results:
            if result.status == ExecutionStatus.COMPLETED:
                outputs[result.step_id] = result.output

        return outputs

    def should_continue_iterations(self) -> bool:
        """
        Determine if more iterations should be executed based on execution mode and current state.

        Returns:
            True if more iterations should be executed, False otherwise
        """
        if self.status != ExecutionStatus.RUNNING:
            return False

        if self.execution_mode == ExecutionMode.SINGLE:
            return self.current_iteration == 0

        # For LOOP mode, continue until max iterations or failure
        return (self.current_iteration < self.max_iterations and
                (not self.iteration_results or self.iteration_results[-1].is_successful()))

    def is_execution_complete(self) -> bool:
        """Check if the execution has reached a terminal state."""
        return self.status in [
            ExecutionStatus.COMPLETED,
            ExecutionStatus.FAILED,
            ExecutionStatus.CANCELLED,
            ExecutionStatus.TIMEOUT
        ]

    def get_execution_summary(self) -> Dict[str, Any]:
        """
        Get a comprehensive summary of the execution state.

        Returns:
            Dictionary containing execution summary information
        """
        summary = {
            "execution_id": self.execution_id,
            "workflow_name": self.workflow.name,
            "status": self.status,
            "execution_mode": self.execution_mode,
            "current_iteration": self.current_iteration,
            "max_iterations": self.max_iterations,
            "completed_iterations": len([ir for ir in self.iteration_results if ir.status == ExecutionStatus.COMPLETED]),
            "total_steps_executed": sum(len(ir.step_results) for ir in self.iteration_results),
            "started_at": self.started_at,
            "completed_at": self.completed_at,
            "duration_seconds": self.duration_seconds,
            "has_errors": bool(self.error_message or
                             any(ir.status == ExecutionStatus.FAILED for ir in self.iteration_results))
        }

        if self.error_message:
            summary["error_message"] = self.error_message

        return summary

    def to_debug_string(self) -> str:
        """Generates a human-readable string for debugging."""
        lines = [
            f"Execution ID: {self.execution_id}",
            f"Workflow: {self.workflow.name}",
            f"Status: {self.status.value}",
            f"Iteration: {self.current_iteration}/{self.max_iterations}",
            f"Duration: {self.duration_seconds or 0:.2f}s",
        ]

        if self.iteration_results:
            last_iteration = self.iteration_results[-1]
            lines.append(f"Last Iteration ({last_iteration.iteration_number}):")
            for step_result in last_iteration.step_results:
                lines.append(
                    f"  - Step: {step_result.step_id} ({step_result.status.value})"
                )
                if step_result.status == ExecutionStatus.COMPLETED:
                    output_str = str(step_result.output)
                    lines.append(f"    Output: {output_str[:100]}...")
                elif step_result.error_message:
                    lines.append(f"    Error: {step_result.error_message}")
        
        return "\n".join(lines)