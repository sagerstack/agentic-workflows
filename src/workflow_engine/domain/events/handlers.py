"""
Domain event handlers for workflow execution lifecycle.

This module contains event handlers that integrate domain events with
infrastructure concerns like logging, monitoring, and auditing.
"""

import logging
from typing import Dict, Any, Optional
from datetime import datetime, timezone

from .base import DomainEvent, DomainEventHandler
from .lifecycle_events import (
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


class StructuredLoggingEventHandler:
    """
    Event handler that logs domain events with structured data.

    This handler converts domain events into structured log entries
    for observability and debugging purposes.
    """

    def __init__(self, logger: Optional[logging.Logger] = None):
        self.logger = logger or logging.getLogger(__name__)

    def handle(self, event: DomainEvent) -> None:
        """Handle a domain event by logging it with structured data."""
        log_data = {
            "event_id": event.event_id,
            "event_type": event.event_type,
            "occurred_on": event.occurred_on.isoformat(),
            "aggregate_id": event.aggregate_id,
            "aggregate_version": event.aggregate_version,
            **event.event_data
        }

        if event.correlation_id:
            log_data["correlation_id"] = event.correlation_id
        if event.causation_id:
            log_data["causation_id"] = event.causation_id

        # Log at appropriate level based on event type
        if isinstance(event, (WorkflowFailed, IterationFailed, StepFailed, ExecutionTimedOut)):
            self.logger.error(f"Workflow event: {event.event_type}", extra=log_data)
        elif isinstance(event, (WorkflowCancelled,)):
            self.logger.warning(f"Workflow event: {event.event_type}", extra=log_data)
        else:
            self.logger.info(f"Workflow event: {event.event_type}", extra=log_data)

    def can_handle(self, event_type: str) -> bool:
        """This handler can handle all event types."""
        return True


class MetricsEventHandler:
    """
    Event handler that extracts metrics from domain events.

    This handler converts domain events into metrics for monitoring
    and alerting purposes.
    """

    def __init__(self):
        self._metrics: Dict[str, Any] = {}

    def handle(self, event: DomainEvent) -> None:
        """Handle a domain event by extracting metrics."""
        if isinstance(event, WorkflowStarted):
            self._increment_counter("workflow.started")
            self._set_gauge("workflow.active", 1, {"workflow_name": event.event_data["workflow_name"]})

        elif isinstance(event, WorkflowCompleted):
            self._increment_counter("workflow.completed")
            self._set_gauge("workflow.active", 0, {"workflow_name": event.event_data["workflow_name"]})
            self._observe_histogram("workflow.duration", event.event_data["duration_seconds"])
            self._observe_histogram("workflow.iterations", event.event_data["total_iterations"])

        elif isinstance(event, WorkflowFailed):
            self._increment_counter("workflow.failed")
            self._set_gauge("workflow.active", 0, {"workflow_name": event.event_data["workflow_name"]})

        elif isinstance(event, WorkflowCancelled):
            self._increment_counter("workflow.cancelled")
            self._set_gauge("workflow.active", 0, {"workflow_name": event.event_data["workflow_name"]})

        elif isinstance(event, IterationStarted):
            self._increment_counter("iteration.started")

        elif isinstance(event, IterationCompleted):
            self._increment_counter("iteration.completed")
            self._observe_histogram("iteration.duration", event.event_data["duration_seconds"])

        elif isinstance(event, IterationFailed):
            self._increment_counter("iteration.failed")

        elif isinstance(event, StepStarted):
            self._increment_counter("step.started")

        elif isinstance(event, StepCompleted):
            self._increment_counter("step.completed")
            self._observe_histogram("step.duration", event.event_data["duration_seconds"])

        elif isinstance(event, StepFailed):
            self._increment_counter("step.failed")

        elif isinstance(event, ExecutionTimedOut):
            self._increment_counter("workflow.timed_out")

    def can_handle(self, event_type: str) -> bool:
        """This handler can handle all event types."""
        return True

    def _increment_counter(self, metric_name: str, tags: Optional[Dict[str, str]] = None) -> None:
        """Increment a counter metric (mock implementation)."""
        # In a real implementation, this would integrate with a metrics library
        # like Prometheus, StatsD, or CloudWatch
        key = f"{metric_name}_{hash(str(sorted((tags or {}).items())))}"
        self._metrics[key] = self._metrics.get(key, 0) + 1

    def _set_gauge(self, metric_name: str, value: float, tags: Optional[Dict[str, str]] = None) -> None:
        """Set a gauge metric (mock implementation)."""
        key = f"{metric_name}_{hash(str(sorted((tags or {}).items())))}"
        self._metrics[key] = value

    def _observe_histogram(self, metric_name: str, value: float, tags: Optional[Dict[str, str]] = None) -> None:
        """Observe a histogram metric (mock implementation)."""
        key = f"{metric_name}_hist_{hash(str(sorted((tags or {}).items())))}"
        if key not in self._metrics:
            self._metrics[key] = []
        self._metrics[key].append(value)

    def get_metrics(self) -> Dict[str, Any]:
        """Get current metrics (for testing and monitoring)."""
        return self._metrics.copy()


class AuditEventHandler:
    """
    Event handler that creates audit records from domain events.

    This handler converts domain events into audit trail entries
    for compliance and debugging purposes.
    """

    def __init__(self):
        self._audit_records: list[Dict[str, Any]] = []

    def handle(self, event: DomainEvent) -> None:
        """Handle a domain event by creating an audit record."""
        audit_record = {
            "timestamp": event.occurred_on.isoformat(),
            "event_id": event.event_id,
            "event_type": event.event_type,
            "aggregate_id": event.aggregate_id,
            "aggregate_version": event.aggregate_version,
            "correlation_id": event.correlation_id,
            "causation_id": event.causation_id,
            "event_data": event.event_data.copy(),
            "audit_metadata": {
                "created_at": datetime.now(timezone.utc).isoformat(),
                "source": "workflow_engine",
            }
        }

        self._audit_records.append(audit_record)

        # In a real implementation, this would persist to an audit store
        # like a database, message queue, or external audit service

    def can_handle(self, event_type: str) -> bool:
        """This handler can handle all event types."""
        return True

    def get_audit_records(self) -> list[Dict[str, Any]]:
        """Get all audit records (for testing and compliance reporting)."""
        return self._audit_records.copy()

    def clear_audit_records(self) -> None:
        """Clear audit records (useful for testing)."""
        self._audit_records.clear()


class NotificationEventHandler:
    """
    Event handler that sends notifications for critical workflow events.

    This handler filters events and sends notifications for important
    state changes like failures, completions, and timeouts.
    """

    def __init__(self):
        self._notifications: list[Dict[str, Any]] = []

    def handle(self, event: DomainEvent) -> None:
        """Handle a domain event by sending appropriate notifications."""
        if isinstance(event, WorkflowCompleted):
            self._send_notification(
                "success",
                f"Workflow '{event.event_data['workflow_name']}' completed successfully",
                event
            )

        elif isinstance(event, WorkflowFailed):
            self._send_notification(
                "error",
                f"Workflow '{event.event_data['workflow_name']}' failed: {event.event_data['error_message']}",
                event
            )

        elif isinstance(event, ExecutionTimedOut):
            self._send_notification(
                "warning",
                f"Workflow '{event.event_data['workflow_name']}' timed out after {event.event_data['duration_seconds']} seconds",
                event
            )

        elif isinstance(event, WorkflowCancelled):
            self._send_notification(
                "info",
                f"Workflow '{event.event_data['workflow_name']}' was cancelled",
                event
            )

    def can_handle(self, event_type: str) -> bool:
        """This handler only handles specific critical events."""
        critical_events = {
            "WorkflowCompleted",
            "WorkflowFailed",
            "ExecutionTimedOut",
            "WorkflowCancelled"
        }
        return event_type in critical_events

    def _send_notification(self, level: str, message: str, event: DomainEvent) -> None:
        """Send a notification (mock implementation)."""
        notification = {
            "level": level,
            "message": message,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "event_id": event.event_id,
            "correlation_id": event.correlation_id,
            "aggregate_id": event.aggregate_id,
        }

        self._notifications.append(notification)

        # In a real implementation, this would send notifications via:
        # - Email
        # - Slack/Teams
        # - SMS
        # - Push notifications
        # - Webhooks

    def get_notifications(self) -> list[Dict[str, Any]]:
        """Get all notifications (for testing and verification)."""
        return self._notifications.copy()

    def clear_notifications(self) -> None:
        """Clear notifications (useful for testing)."""
        self._notifications.clear()


class CompositeEventHandler:
    """
    Composite event handler that delegates to multiple handlers.

    This allows registering multiple handlers and ensuring all
    are called for each event.
    """

    def __init__(self, handlers: Optional[list[DomainEventHandler]] = None):
        self._handlers = handlers or []

    def add_handler(self, handler: DomainEventHandler) -> None:
        """Add a handler to the composite."""
        if handler not in self._handlers:
            self._handlers.append(handler)

    def remove_handler(self, handler: DomainEventHandler) -> None:
        """Remove a handler from the composite."""
        if handler in self._handlers:
            self._handlers.remove(handler)

    def handle(self, event: DomainEvent) -> None:
        """Handle an event by delegating to all registered handlers."""
        for handler in self._handlers:
            if handler.can_handle(event.event_type):
                try:
                    handler.handle(event)
                except Exception as e:
                    # Log error but don't stop other handlers
                    logging.error(f"Error in event handler {handler}: {e}")

    def can_handle(self, event_type: str) -> bool:
        """Check if any registered handler can handle the event type."""
        return any(handler.can_handle(event_type) for handler in self._handlers)

    def get_handlers(self) -> list[DomainEventHandler]:
        """Get all registered handlers."""
        return self._handlers.copy()