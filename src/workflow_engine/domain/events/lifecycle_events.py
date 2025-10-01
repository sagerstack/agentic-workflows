"""
Domain events for workflow execution lifecycle.

This module contains all the specific domain events that can occur during
workflow execution, following the Domain-Driven Design principles.
"""

from datetime import datetime
from typing import Any, Dict, Optional, List
from .base import DomainEvent, create_event_data


class WorkflowStarted(DomainEvent):
    """
    Event raised when a workflow execution starts.

    This event marks the beginning of workflow execution and contains
    initial context and configuration information.
    """

    def __init__(
        self,
        aggregate_id: str,
        workflow_name: str,
        execution_mode: str,
        max_iterations: int,
        max_duration_seconds: int,
        started_at: datetime,
        global_context: Optional[Dict[str, Any]] = None,
        correlation_id: Optional[str] = None,
        **kwargs
    ):
        event_data = create_event_data(
            workflow_name=workflow_name,
            execution_mode=execution_mode,
            max_iterations=max_iterations,
            max_duration_seconds=max_duration_seconds,
            started_at=started_at.isoformat(),
            global_context=global_context or {},
        )

        super().__init__(
            aggregate_id=aggregate_id,
            event_data=event_data,
            correlation_id=correlation_id,
            **kwargs
        )


class WorkflowCompleted(DomainEvent):
    """
    Event raised when a workflow execution completes successfully.

    This event contains summary information about the completed execution
    including timing, iterations, and final results.
    """

    def __init__(
        self,
        aggregate_id: str,
        workflow_name: str,
        completed_at: datetime,
        duration_seconds: float,
        total_iterations: int,
        successful_iterations: int,
        total_steps_executed: int,
        final_context: Optional[Dict[str, Any]] = None,
        correlation_id: Optional[str] = None,
        **kwargs
    ):
        event_data = create_event_data(
            workflow_name=workflow_name,
            completed_at=completed_at.isoformat(),
            duration_seconds=duration_seconds,
            total_iterations=total_iterations,
            successful_iterations=successful_iterations,
            total_steps_executed=total_steps_executed,
            final_context=final_context or {},
        )

        super().__init__(
            aggregate_id=aggregate_id,
            event_data=event_data,
            correlation_id=correlation_id,
            **kwargs
        )


class WorkflowFailed(DomainEvent):
    """
    Event raised when a workflow execution fails.

    This event contains information about the failure including error details,
    execution state at time of failure, and context for debugging.
    """

    def __init__(
        self,
        aggregate_id: str,
        workflow_name: str,
        failed_at: datetime,
        error_message: str,
        failure_reason: str,
        current_iteration: int,
        completed_iterations: int,
        failed_step_id: Optional[str] = None,
        error_context: Optional[Dict[str, Any]] = None,
        correlation_id: Optional[str] = None,
        **kwargs
    ):
        event_data = create_event_data(
            workflow_name=workflow_name,
            failed_at=failed_at.isoformat(),
            error_message=error_message,
            failure_reason=failure_reason,
            current_iteration=current_iteration,
            completed_iterations=completed_iterations,
            failed_step_id=failed_step_id,
            error_context=error_context or {},
        )

        super().__init__(
            aggregate_id=aggregate_id,
            event_data=event_data,
            correlation_id=correlation_id,
            **kwargs
        )


class WorkflowCancelled(DomainEvent):
    """
    Event raised when a workflow execution is cancelled.

    This event contains information about the cancellation including
    the state at the time of cancellation.
    """

    def __init__(
        self,
        aggregate_id: str,
        workflow_name: str,
        cancelled_at: datetime,
        cancellation_reason: str,
        current_iteration: int,
        completed_iterations: int,
        correlation_id: Optional[str] = None,
        **kwargs
    ):
        event_data = create_event_data(
            workflow_name=workflow_name,
            cancelled_at=cancelled_at.isoformat(),
            cancellation_reason=cancellation_reason,
            current_iteration=current_iteration,
            completed_iterations=completed_iterations,
        )

        super().__init__(
            aggregate_id=aggregate_id,
            event_data=event_data,
            correlation_id=correlation_id,
            **kwargs
        )


class IterationStarted(DomainEvent):
    """
    Event raised when a new workflow iteration starts.

    This event marks the beginning of an iteration and contains
    iteration-specific context and configuration.
    """

    def __init__(
        self,
        aggregate_id: str,
        workflow_name: str,
        iteration_number: int,
        started_at: datetime,
        total_steps: int,
        iteration_context: Optional[Dict[str, Any]] = None,
        correlation_id: Optional[str] = None,
        **kwargs
    ):
        event_data = create_event_data(
            workflow_name=workflow_name,
            iteration_number=iteration_number,
            started_at=started_at.isoformat(),
            total_steps=total_steps,
            iteration_context=iteration_context or {},
        )

        super().__init__(
            aggregate_id=aggregate_id,
            event_data=event_data,
            correlation_id=correlation_id,
            **kwargs
        )


class IterationCompleted(DomainEvent):
    """
    Event raised when a workflow iteration completes successfully.

    This event contains summary information about the completed iteration
    including step results and timing information.
    """

    def __init__(
        self,
        aggregate_id: str,
        workflow_name: str,
        iteration_number: int,
        completed_at: datetime,
        duration_seconds: float,
        successful_steps: int,
        total_steps: int,
        step_outputs: Optional[Dict[str, Any]] = None,
        correlation_id: Optional[str] = None,
        **kwargs
    ):
        event_data = create_event_data(
            workflow_name=workflow_name,
            iteration_number=iteration_number,
            completed_at=completed_at.isoformat(),
            duration_seconds=duration_seconds,
            successful_steps=successful_steps,
            total_steps=total_steps,
            step_outputs=step_outputs or {},
        )

        super().__init__(
            aggregate_id=aggregate_id,
            event_data=event_data,
            correlation_id=correlation_id,
            **kwargs
        )


class IterationFailed(DomainEvent):
    """
    Event raised when a workflow iteration fails.

    This event contains information about the iteration failure including
    which steps succeeded/failed and error details.
    """

    def __init__(
        self,
        aggregate_id: str,
        workflow_name: str,
        iteration_number: int,
        failed_at: datetime,
        error_message: str,
        successful_steps: int,
        failed_steps: int,
        failed_step_details: Optional[List[Dict[str, Any]]] = None,
        correlation_id: Optional[str] = None,
        **kwargs
    ):
        event_data = create_event_data(
            workflow_name=workflow_name,
            iteration_number=iteration_number,
            failed_at=failed_at.isoformat(),
            error_message=error_message,
            successful_steps=successful_steps,
            failed_steps=failed_steps,
            failed_step_details=failed_step_details or [],
        )

        super().__init__(
            aggregate_id=aggregate_id,
            event_data=event_data,
            correlation_id=correlation_id,
            **kwargs
        )


class StepStarted(DomainEvent):
    """
    Event raised when a workflow step starts execution.

    This event provides fine-grained tracking of individual step execution
    within an iteration.
    """

    def __init__(
        self,
        aggregate_id: str,
        workflow_name: str,
        iteration_number: int,
        step_id: str,
        step_name: str,
        step_type: str,
        started_at: datetime,
        step_inputs: Optional[Dict[str, Any]] = None,
        correlation_id: Optional[str] = None,
        **kwargs
    ):
        event_data = create_event_data(
            workflow_name=workflow_name,
            iteration_number=iteration_number,
            step_id=step_id,
            step_name=step_name,
            step_type=step_type,
            started_at=started_at.isoformat(),
            step_inputs=step_inputs or {},
        )

        super().__init__(
            aggregate_id=aggregate_id,
            event_data=event_data,
            correlation_id=correlation_id,
            **kwargs
        )


class StepCompleted(DomainEvent):
    """
    Event raised when a workflow step completes successfully.

    This event contains the step output and execution timing information.
    """

    def __init__(
        self,
        aggregate_id: str,
        workflow_name: str,
        iteration_number: int,
        step_id: str,
        step_name: str,
        completed_at: datetime,
        duration_seconds: float,
        step_output: Any = None,
        correlation_id: Optional[str] = None,
        **kwargs
    ):
        event_data = create_event_data(
            workflow_name=workflow_name,
            iteration_number=iteration_number,
            step_id=step_id,
            step_name=step_name,
            completed_at=completed_at.isoformat(),
            duration_seconds=duration_seconds,
            step_output=step_output,
        )

        super().__init__(
            aggregate_id=aggregate_id,
            event_data=event_data,
            correlation_id=correlation_id,
            **kwargs
        )


class StepFailed(DomainEvent):
    """
    Event raised when a workflow step fails execution.

    This event contains error details and context for debugging step failures.
    """

    def __init__(
        self,
        aggregate_id: str,
        workflow_name: str,
        iteration_number: int,
        step_id: str,
        step_name: str,
        failed_at: datetime,
        error_message: str,
        error_type: str,
        duration_seconds: Optional[float] = None,
        error_context: Optional[Dict[str, Any]] = None,
        correlation_id: Optional[str] = None,
        **kwargs
    ):
        event_data = create_event_data(
            workflow_name=workflow_name,
            iteration_number=iteration_number,
            step_id=step_id,
            step_name=step_name,
            failed_at=failed_at.isoformat(),
            error_message=error_message,
            error_type=error_type,
            duration_seconds=duration_seconds,
            error_context=error_context or {},
        )

        super().__init__(
            aggregate_id=aggregate_id,
            event_data=event_data,
            correlation_id=correlation_id,
            **kwargs
        )


class ExecutionTimedOut(DomainEvent):
    """
    Event raised when a workflow execution times out.

    This event indicates that the workflow exceeded the maximum allowed
    execution time and was terminated.
    """

    def __init__(
        self,
        aggregate_id: str,
        workflow_name: str,
        timed_out_at: datetime,
        duration_seconds: float,
        max_duration_seconds: int,
        current_iteration: int,
        timeout_context: Optional[Dict[str, Any]] = None,
        correlation_id: Optional[str] = None,
        **kwargs
    ):
        event_data = create_event_data(
            workflow_name=workflow_name,
            timed_out_at=timed_out_at.isoformat(),
            duration_seconds=duration_seconds,
            max_duration_seconds=max_duration_seconds,
            current_iteration=current_iteration,
            timeout_context=timeout_context or {},
        )

        super().__init__(
            aggregate_id=aggregate_id,
            event_data=event_data,
            correlation_id=correlation_id,
            **kwargs
        )


class ContextVariableUpdated(DomainEvent):
    """
    Event raised when a context variable is updated during execution.

    This event provides audit trail for context variable changes
    throughout workflow execution.
    """

    def __init__(
        self,
        aggregate_id: str,
        workflow_name: str,
        iteration_number: int,
        variable_name: str,
        old_value: Any,
        new_value: Any,
        updated_at: datetime,
        update_source: str,  # e.g., "step_output", "user_input", "system"
        correlation_id: Optional[str] = None,
        **kwargs
    ):
        event_data = create_event_data(
            workflow_name=workflow_name,
            iteration_number=iteration_number,
            variable_name=variable_name,
            old_value=old_value,
            new_value=new_value,
            updated_at=updated_at.isoformat(),
            update_source=update_source,
        )

        super().__init__(
            aggregate_id=aggregate_id,
            event_data=event_data,
            correlation_id=correlation_id,
            **kwargs
        )