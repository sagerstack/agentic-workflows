"""
IterationManagementService domain service for managing workflow iteration lifecycle.

This service encapsulates the business logic for determining when to start, continue,
or terminate workflow iterations based on various conditions including timeouts,
resource constraints, early termination conditions, and failure recovery strategies.

The service is stateless and operates purely on domain objects, making decisions
based on business rules while integrating with the WorkflowExecutionContext
aggregate root and domain events system.
"""

import math
import psutil
from datetime import datetime, timezone, timedelta
from typing import List, Optional, Dict, Any, Tuple
from enum import Enum
from pydantic import BaseModel, Field

from ..models.execution_context import WorkflowExecutionContext, ExecutionStatus, IterationResult
from ..models.workflow import ExecutionMode
from ..exceptions import WorkflowDomainError, ExecutionTimeoutError, ExecutionStateError


class IterationDecisionReason(str, Enum):
    """Enumeration of reasons for iteration continuation decisions."""

    FIRST_ITERATION = "first_iteration"
    CONTINUE_LOOP = "continue_loop"
    MAX_ITERATIONS_REACHED = "max_iterations_reached"
    TIMEOUT_EXCEEDED = "timeout_exceeded"
    PREVIOUS_ITERATION_FAILED = "previous_iteration_failed"
    EXECUTION_NOT_RUNNING = "execution_not_running"
    RESOURCE_CONSTRAINTS_VIOLATED = "resource_constraints_violated"
    EARLY_TERMINATION_CONDITION_MET = "early_termination_condition_met"


class IterationDecision(BaseModel):
    """Decision result for whether to start the next iteration."""

    should_continue: bool = Field(..., description="Whether to start the next iteration")
    reason: IterationDecisionReason = Field(..., description="Reason for the decision")
    next_iteration_number: Optional[int] = Field(None, description="Next iteration number if continuing")
    additional_context: Optional[Dict[str, Any]] = Field(None, description="Additional context for the decision")


class ResourceConstraints(BaseModel):
    """Resource constraints for workflow execution."""

    max_memory_mb: int = Field(default=1024, gt=0, description="Maximum memory usage in MB")
    max_cpu_percent: float = Field(default=80.0, gt=0, le=100, description="Maximum CPU usage percentage")
    max_concurrent_steps: int = Field(default=10, gt=0, description="Maximum concurrent steps")


class ResourceUsage(BaseModel):
    """Current resource usage information."""

    constraints_met: bool = Field(..., description="Whether resource constraints are met")
    memory_usage_mb: float = Field(..., description="Current memory usage in MB")
    cpu_usage_percent: float = Field(..., description="Current CPU usage percentage")
    violation_reason: Optional[str] = Field(None, description="Reason for constraint violation")


class TerminationCondition(BaseModel):
    """Configuration for early termination conditions."""

    type: str = Field(..., description="Type of termination condition")
    parameters: Dict[str, Any] = Field(default_factory=dict, description="Parameters for the condition")


class FailureAnalysis(BaseModel):
    """Analysis of iteration failure for recovery decisions."""

    failure_type: str = Field(..., description="Type of failure (step_failure, timeout, resource_limit, etc.)")
    failed_step_id: Optional[str] = Field(None, description="ID of the failed step if applicable")
    error_message: str = Field(..., description="Error message from the failure")
    is_recoverable: bool = Field(..., description="Whether the failure is potentially recoverable")
    recovery_suggestions: List[str] = Field(default_factory=list, description="Suggestions for recovery")


class RecoveryStrategy(BaseModel):
    """Strategy for recovering from iteration failures."""

    should_retry: bool = Field(..., description="Whether to attempt retry")
    retry_count: int = Field(default=0, description="Number of retries attempted")
    max_retries: int = Field(default=3, description="Maximum number of retries allowed")
    backoff_seconds: float = Field(default=1.0, description="Backoff time before retry")
    reason: Optional[str] = Field(None, description="Reason for the recovery decision")


class IterationManagementService:
    """
    Domain service for managing workflow iteration lifecycle.

    This service encapsulates the complex business logic for determining when to
    start, continue, or terminate workflow iterations. It provides stateless
    operations that work with WorkflowExecutionContext and other domain objects
    to make iteration management decisions based on business rules.

    Key responsibilities:
    - Iteration lifecycle management (start/continue/terminate decisions)
    - Timeout and duration constraint handling
    - Resource constraint evaluation
    - Early termination condition evaluation
    - Failure analysis and recovery strategy determination
    - Integration with domain events through WorkflowExecutionContext
    """

    def __init__(self) -> None:
        """Initialize the iteration management service."""
        # Service is stateless - no instance variables needed
        pass

    def should_start_next_iteration(
        self,
        context: WorkflowExecutionContext,
        resource_constraints: Optional[ResourceConstraints] = None,
        termination_conditions: Optional[List[TerminationCondition]] = None
    ) -> IterationDecision:
        """
        Determine whether the next iteration should start based on business rules.

        Args:
            context: The workflow execution context
            resource_constraints: Optional resource constraints to check
            termination_conditions: Optional early termination conditions

        Returns:
            Decision object indicating whether to continue and the reason
        """
        # Check if execution is in a running state
        if context.status != ExecutionStatus.RUNNING:
            return IterationDecision(
                should_continue=False,
                reason=IterationDecisionReason.EXECUTION_NOT_RUNNING
            )

        # Check for timeout
        if self.is_execution_timed_out(context):
            return IterationDecision(
                should_continue=False,
                reason=IterationDecisionReason.TIMEOUT_EXCEEDED,
                additional_context={
                    "elapsed_seconds": (datetime.now(timezone.utc) - context.started_at).total_seconds(),
                    "max_duration_seconds": context.max_duration_seconds
                }
            )

        # Check resource constraints if provided
        if resource_constraints:
            resource_usage = self.check_resource_constraints(resource_constraints)
            if not resource_usage.constraints_met:
                return IterationDecision(
                    should_continue=False,
                    reason=IterationDecisionReason.RESOURCE_CONSTRAINTS_VIOLATED,
                    additional_context={
                        "resource_usage": resource_usage.model_dump(),
                        "violation_reason": resource_usage.violation_reason
                    }
                )

        # Check early termination conditions if provided
        if termination_conditions:
            should_terminate, termination_reason = self.evaluate_termination_conditions(
                context, termination_conditions
            )
            if should_terminate:
                return IterationDecision(
                    should_continue=False,
                    reason=IterationDecisionReason.EARLY_TERMINATION_CONDITION_MET,
                    additional_context={"termination_reason": termination_reason}
                )

        # Check execution mode and iteration limits
        if context.execution_mode == ExecutionMode.SINGLE:
            if context.current_iteration == 0:
                return IterationDecision(
                    should_continue=True,
                    reason=IterationDecisionReason.FIRST_ITERATION,
                    next_iteration_number=1
                )
            else:
                return IterationDecision(
                    should_continue=False,
                    reason=IterationDecisionReason.MAX_ITERATIONS_REACHED
                )

        # For LOOP mode
        if context.current_iteration == 0:
            return IterationDecision(
                should_continue=True,
                reason=IterationDecisionReason.FIRST_ITERATION,
                next_iteration_number=1
            )

        # Check if max iterations reached
        if context.current_iteration >= context.max_iterations:
            return IterationDecision(
                should_continue=False,
                reason=IterationDecisionReason.MAX_ITERATIONS_REACHED
            )

        # Check if previous iteration failed
        if context.iteration_results:
            last_iteration = context.iteration_results[-1]
            if last_iteration.status == ExecutionStatus.FAILED:
                return IterationDecision(
                    should_continue=False,
                    reason=IterationDecisionReason.PREVIOUS_ITERATION_FAILED,
                    additional_context={
                        "failed_iteration": last_iteration.iteration_number,
                        "failure_details": self.analyze_iteration_failure(last_iteration).model_dump()
                    }
                )

        # Continue with next iteration
        return IterationDecision(
            should_continue=True,
            reason=IterationDecisionReason.CONTINUE_LOOP,
            next_iteration_number=context.current_iteration + 1
        )

    def is_execution_timed_out(self, context: WorkflowExecutionContext) -> bool:
        """
        Check if the execution has exceeded its maximum allowed duration.

        Args:
            context: The workflow execution context

        Returns:
            True if execution has timed out, False otherwise
        """
        if not context.started_at:
            return False

        elapsed_time = (datetime.now(timezone.utc) - context.started_at).total_seconds()
        return elapsed_time > context.max_duration_seconds

    def get_remaining_execution_time(self, context: WorkflowExecutionContext) -> float:
        """
        Calculate the remaining execution time in seconds.

        Args:
            context: The workflow execution context

        Returns:
            Remaining time in seconds (can be negative if timed out)
        """
        if not context.started_at:
            return context.max_duration_seconds

        elapsed_time = (datetime.now(timezone.utc) - context.started_at).total_seconds()
        return context.max_duration_seconds - elapsed_time

    def handle_execution_timeout(self, context: WorkflowExecutionContext) -> None:
        """
        Handle execution timeout by updating context and raising timeout event.

        Args:
            context: The workflow execution context

        Raises:
            ExecutionTimeoutError: Always raised to indicate timeout
        """
        # Mark execution as timed out
        context.status = ExecutionStatus.TIMEOUT
        context.completed_at = datetime.now(timezone.utc)
        if context.started_at:
            context.duration_seconds = (context.completed_at - context.started_at).total_seconds()

        # Raise timeout event through the context
        timeout_context = {
            "elapsed_seconds": context.duration_seconds,
            "max_duration_seconds": context.max_duration_seconds,
            "current_iteration": context.current_iteration
        }
        context.raise_timeout_event(timeout_context)

        raise ExecutionTimeoutError(
            f"Execution timed out after {context.duration_seconds:.2f} seconds "
            f"(max: {context.max_duration_seconds} seconds)"
        )

    def check_resource_constraints(self, constraints: ResourceConstraints) -> ResourceUsage:
        """
        Check current system resource usage against constraints.

        Args:
            constraints: The resource constraints to check against

        Returns:
            ResourceUsage object with current usage and constraint status
        """
        try:
            # Get current memory usage
            memory_info = psutil.virtual_memory()
            memory_usage_mb = memory_info.used / (1024 * 1024)

            # Get current CPU usage (averaged over 1 second)
            cpu_usage_percent = psutil.cpu_percent(interval=1)

            # Check constraints
            memory_violated = memory_usage_mb > constraints.max_memory_mb
            cpu_violated = cpu_usage_percent > constraints.max_cpu_percent

            constraints_met = not (memory_violated or cpu_violated)
            violation_reason = None

            if memory_violated:
                violation_reason = f"Memory usage ({memory_usage_mb:.1f} MB) exceeds limit ({constraints.max_memory_mb} MB)"
            elif cpu_violated:
                violation_reason = f"CPU usage ({cpu_usage_percent:.1f}%) exceeds limit ({constraints.max_cpu_percent}%)"

            return ResourceUsage(
                constraints_met=constraints_met,
                memory_usage_mb=memory_usage_mb,
                cpu_usage_percent=cpu_usage_percent,
                violation_reason=violation_reason
            )

        except Exception as e:
            # If we can't check resources, assume constraints are violated
            return ResourceUsage(
                constraints_met=False,
                memory_usage_mb=0.0,
                cpu_usage_percent=0.0,
                violation_reason=f"Unable to check resource usage: {str(e)}"
            )

    def evaluate_termination_conditions(
        self,
        context: WorkflowExecutionContext,
        conditions: List[TerminationCondition]
    ) -> Tuple[bool, Optional[str]]:
        """
        Evaluate early termination conditions against execution context.

        Args:
            context: The workflow execution context
            conditions: List of termination conditions to evaluate

        Returns:
            Tuple of (should_terminate, reason) where reason is provided if terminating
        """
        for condition in conditions:
            if condition.type == "success_threshold":
                should_terminate, reason = self._evaluate_success_threshold(context, condition)
                if should_terminate:
                    return True, reason

            elif condition.type == "error_rate_threshold":
                should_terminate, reason = self._evaluate_error_rate_threshold(context, condition)
                if should_terminate:
                    return True, reason

            elif condition.type == "custom_metric":
                should_terminate, reason = self._evaluate_custom_metric(context, condition)
                if should_terminate:
                    return True, reason

        return False, None

    def _evaluate_success_threshold(
        self,
        context: WorkflowExecutionContext,
        condition: TerminationCondition
    ) -> Tuple[bool, Optional[str]]:
        """Evaluate success threshold termination condition."""
        threshold = condition.parameters.get("threshold", 0.8)
        metric = condition.parameters.get("metric", "step_success_rate")

        if metric == "step_success_rate" and context.iteration_results:
            total_steps = 0
            successful_steps = 0

            for iteration in context.iteration_results:
                total_steps += len(iteration.step_results)
                successful_steps += sum(
                    1 for result in iteration.step_results
                    if result.status == ExecutionStatus.COMPLETED
                )

            if total_steps > 0:
                success_rate = successful_steps / total_steps
                if success_rate >= threshold:
                    return True, f"success_threshold met: {success_rate:.2f} >= {threshold}"

        return False, None

    def _evaluate_error_rate_threshold(
        self,
        context: WorkflowExecutionContext,
        condition: TerminationCondition
    ) -> Tuple[bool, Optional[str]]:
        """Evaluate error rate threshold termination condition."""
        threshold = condition.parameters.get("threshold", 0.2)
        window_size = condition.parameters.get("window_size", 5)

        if len(context.iteration_results) >= window_size:
            recent_iterations = context.iteration_results[-window_size:]
            failed_iterations = sum(
                1 for iteration in recent_iterations
                if iteration.status == ExecutionStatus.FAILED
            )
            error_rate = failed_iterations / len(recent_iterations)

            if error_rate >= threshold:
                return True, f"error_rate_threshold exceeded: {error_rate:.2f} >= {threshold}"

        return False, None

    def _evaluate_custom_metric(
        self,
        context: WorkflowExecutionContext,
        condition: TerminationCondition
    ) -> Tuple[bool, Optional[str]]:
        """Evaluate custom metric termination condition."""
        # This can be extended to support custom business logic
        # For now, return False as no custom metrics are implemented
        return False, None

    def analyze_iteration_failure(self, iteration_result: IterationResult) -> FailureAnalysis:
        """
        Analyze a failed iteration to determine failure type and recovery options.

        Args:
            iteration_result: The failed iteration result to analyze

        Returns:
            FailureAnalysis with failure details and recovery suggestions
        """
        failed_steps = [
            result for result in iteration_result.step_results
            if result.status == ExecutionStatus.FAILED
        ]

        if failed_steps:
            # Step failure - most common case
            failed_step = failed_steps[0]  # Focus on first failure
            error_message = failed_step.error_message or "Unknown step error"

            # Determine if recoverable based on error message patterns
            recoverable_patterns = [
                "timeout", "network", "temporary", "connection", "retry", "rate limit"
            ]
            is_recoverable = any(
                pattern in error_message.lower() for pattern in recoverable_patterns
            )

            recovery_suggestions = []
            if "timeout" in error_message.lower():
                recovery_suggestions.append("Increase step timeout")
                recovery_suggestions.append("Retry with exponential backoff")
            if "network" in error_message.lower():
                recovery_suggestions.append("Check network connectivity")
                recovery_suggestions.append("Retry with shorter timeout")
            if "rate limit" in error_message.lower():
                recovery_suggestions.append("Implement rate limiting backoff")
                recovery_suggestions.append("Reduce request frequency")

            return FailureAnalysis(
                failure_type="step_failure",
                failed_step_id=failed_step.step_id,
                error_message=error_message,
                is_recoverable=is_recoverable,
                recovery_suggestions=recovery_suggestions
            )

        else:
            # General iteration failure
            return FailureAnalysis(
                failure_type="iteration_failure",
                error_message="Iteration failed without specific step errors",
                is_recoverable=False,
                recovery_suggestions=["Review iteration configuration"]
            )

    def determine_recovery_strategy(self, context: WorkflowExecutionContext) -> RecoveryStrategy:
        """
        Determine recovery strategy based on execution history and failure patterns.

        Args:
            context: The workflow execution context

        Returns:
            RecoveryStrategy with retry decisions and parameters
        """
        if not context.iteration_results:
            return RecoveryStrategy(
                should_retry=False,
                reason="No iteration results to analyze"
            )

        # Count recent failures
        failed_iterations = [
            iteration for iteration in context.iteration_results
            if iteration.status == ExecutionStatus.FAILED
        ]

        retry_count = len(failed_iterations)
        max_retries = 3  # Business rule: maximum 3 retries

        if retry_count >= max_retries:
            return RecoveryStrategy(
                should_retry=False,
                retry_count=retry_count,
                max_retries=max_retries,
                reason="max_retries_exceeded"
            )

        # Analyze last failure for recoverability
        last_iteration = context.iteration_results[-1]
        if last_iteration.status == ExecutionStatus.FAILED:
            failure_analysis = self.analyze_iteration_failure(last_iteration)

            if failure_analysis.is_recoverable:
                # Calculate exponential backoff
                backoff_seconds = min(2 ** retry_count, 30)  # Max 30 seconds

                return RecoveryStrategy(
                    should_retry=True,
                    retry_count=retry_count,
                    max_retries=max_retries,
                    backoff_seconds=backoff_seconds,
                    reason="recoverable_failure_detected"
                )

        return RecoveryStrategy(
            should_retry=False,
            retry_count=retry_count,
            reason="failure_not_recoverable"
        )

    def calculate_iteration_performance_metrics(
        self,
        context: WorkflowExecutionContext
    ) -> Dict[str, Any]:
        """
        Calculate performance metrics for completed iterations.

        Args:
            context: The workflow execution context

        Returns:
            Dictionary with performance metrics and statistics
        """
        if not context.iteration_results:
            return {
                "total_iterations": 0,
                "successful_iterations": 0,
                "failed_iterations": 0,
                "success_rate": 0.0,
                "average_duration_seconds": 0.0,
                "total_steps_executed": 0,
                "step_success_rate": 0.0
            }

        total_iterations = len(context.iteration_results)
        successful_iterations = sum(
            1 for iteration in context.iteration_results
            if iteration.status == ExecutionStatus.COMPLETED
        )
        failed_iterations = total_iterations - successful_iterations

        # Calculate duration metrics
        completed_iterations = [
            iteration for iteration in context.iteration_results
            if iteration.completed_at and iteration.duration_seconds is not None
        ]

        average_duration = 0.0
        if completed_iterations:
            average_duration = sum(
                iteration.duration_seconds for iteration in completed_iterations
            ) / len(completed_iterations)

        # Calculate step metrics
        total_steps = sum(len(iteration.step_results) for iteration in context.iteration_results)
        successful_steps = sum(
            sum(1 for result in iteration.step_results if result.status == ExecutionStatus.COMPLETED)
            for iteration in context.iteration_results
        )

        step_success_rate = successful_steps / total_steps if total_steps > 0 else 0.0

        return {
            "total_iterations": total_iterations,
            "successful_iterations": successful_iterations,
            "failed_iterations": failed_iterations,
            "success_rate": successful_iterations / total_iterations,
            "average_duration_seconds": average_duration,
            "total_steps_executed": total_steps,
            "successful_steps": successful_steps,
            "step_success_rate": step_success_rate,
            "current_iteration": context.current_iteration,
            "max_iterations": context.max_iterations,
            "completion_percentage": (context.current_iteration / context.max_iterations) * 100
        }

    def validate_iteration_transition(
        self,
        context: WorkflowExecutionContext,
        target_iteration: int
    ) -> None:
        """
        Validate that an iteration transition is valid according to business rules.

        Args:
            context: The workflow execution context
            target_iteration: The target iteration number to validate

        Raises:
            ExecutionStateError: If the transition is invalid
        """
        if context.status != ExecutionStatus.RUNNING:
            raise ExecutionStateError(
                f"Cannot transition to iteration {target_iteration} when execution status is {context.status}"
            )

        if target_iteration <= 0:
            raise ExecutionStateError("Iteration number must be positive")

        if target_iteration > context.max_iterations:
            raise ExecutionStateError(
                f"Target iteration {target_iteration} exceeds max iterations {context.max_iterations}"
            )

        if target_iteration != context.current_iteration + 1:
            raise ExecutionStateError(
                f"Can only transition to next iteration. Current: {context.current_iteration}, Target: {target_iteration}"
            )

        # Check if previous iteration is properly completed
        if context.current_iteration > 0 and context.iteration_results:
            last_iteration = context.iteration_results[-1]
            if last_iteration.status == ExecutionStatus.RUNNING:
                raise ExecutionStateError(
                    f"Cannot start iteration {target_iteration} while iteration {last_iteration.iteration_number} is still running"
                )