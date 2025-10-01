"""
Event publishing service for domain events.

This module provides the service layer for publishing domain events
from aggregates to registered handlers and external systems.
"""

from typing import List, Optional, Dict, Any
import logging

from .base import DomainEvent, DomainEventPublisher, InMemoryEventPublisher
from .handlers import (
    StructuredLoggingEventHandler,
    MetricsEventHandler,
    AuditEventHandler,
    NotificationEventHandler,
    CompositeEventHandler,
)


class WorkflowEventPublisherService:
    """
    Service for publishing workflow domain events.

    This service manages event publishing, handler registration,
    and integration with infrastructure concerns.
    """

    def __init__(
        self,
        publisher: Optional[DomainEventPublisher] = None,
        enable_logging: bool = True,
        enable_metrics: bool = True,
        enable_audit: bool = True,
        enable_notifications: bool = True,
        logger: Optional[logging.Logger] = None,
    ):
        self._publisher = publisher or InMemoryEventPublisher()
        self._logger = logger or logging.getLogger(__name__)

        # Initialize default handlers
        self._handlers = {}
        if enable_logging:
            self._add_logging_handler()
        if enable_metrics:
            self._add_metrics_handler()
        if enable_audit:
            self._add_audit_handler()
        if enable_notifications:
            self._add_notification_handler()

    def _add_logging_handler(self) -> None:
        """Add structured logging event handler."""
        handler = StructuredLoggingEventHandler(self._logger)
        self._handlers['logging'] = handler
        self._publisher.subscribe_global(handler)

    def _add_metrics_handler(self) -> None:
        """Add metrics event handler."""
        handler = MetricsEventHandler()
        self._handlers['metrics'] = handler
        self._publisher.subscribe_global(handler)

    def _add_audit_handler(self) -> None:
        """Add audit event handler."""
        handler = AuditEventHandler()
        self._handlers['audit'] = handler
        self._publisher.subscribe_global(handler)

    def _add_notification_handler(self) -> None:
        """Add notification event handler."""
        handler = NotificationEventHandler()
        self._handlers['notifications'] = handler
        self._publisher.subscribe_global(handler)

    def publish_aggregate_events(self, aggregate) -> None:
        """
        Publish all domain events from an aggregate.

        Args:
            aggregate: Aggregate root with domain events to publish
        """
        events = aggregate.get_domain_events()
        if not events:
            return

        try:
            self._publisher.publish_batch(events)
            aggregate.mark_events_as_committed()
            self._logger.debug(f"Published {len(events)} events from aggregate {aggregate.execution_id}")
        except Exception as e:
            self._logger.error(f"Failed to publish events from aggregate {aggregate.execution_id}: {e}")
            raise

    def publish_event(self, event: DomainEvent) -> None:
        """
        Publish a single domain event.

        Args:
            event: The domain event to publish
        """
        try:
            self._publisher.publish(event)
            self._logger.debug(f"Published event {event.event_type} for aggregate {event.aggregate_id}")
        except Exception as e:
            self._logger.error(f"Failed to publish event {event.event_type}: {e}")
            raise

    def publish_events(self, events: List[DomainEvent]) -> None:
        """
        Publish multiple domain events.

        Args:
            events: List of domain events to publish
        """
        if not events:
            return

        try:
            self._publisher.publish_batch(events)
            self._logger.debug(f"Published {len(events)} events")
        except Exception as e:
            self._logger.error(f"Failed to publish {len(events)} events: {e}")
            raise

    def get_handler(self, handler_name: str):
        """
        Get a specific event handler by name.

        Args:
            handler_name: Name of the handler to retrieve

        Returns:
            The event handler instance, or None if not found
        """
        return self._handlers.get(handler_name)

    def get_metrics(self) -> Dict[str, Any]:
        """Get current metrics from the metrics handler."""
        metrics_handler = self.get_handler('metrics')
        if metrics_handler:
            return metrics_handler.get_metrics()
        return {}

    def get_audit_records(self) -> List[Dict[str, Any]]:
        """Get audit records from the audit handler."""
        audit_handler = self.get_handler('audit')
        if audit_handler:
            return audit_handler.get_audit_records()
        return []

    def get_notifications(self) -> List[Dict[str, Any]]:
        """Get notifications from the notification handler."""
        notification_handler = self.get_handler('notifications')
        if notification_handler:
            return notification_handler.get_notifications()
        return []

    def clear_handlers_state(self) -> None:
        """Clear state from all handlers (useful for testing)."""
        metrics_handler = self.get_handler('metrics')
        if metrics_handler:
            metrics_handler._metrics.clear()

        audit_handler = self.get_handler('audit')
        if audit_handler:
            audit_handler.clear_audit_records()

        notification_handler = self.get_handler('notifications')
        if notification_handler:
            notification_handler.clear_notifications()

    def subscribe_handler(self, event_type: str, handler) -> None:
        """
        Subscribe a custom handler to a specific event type.

        Args:
            event_type: The type of event to subscribe to
            handler: The handler to subscribe
        """
        self._publisher.subscribe(event_type, handler)

    def unsubscribe_handler(self, event_type: str, handler) -> None:
        """
        Unsubscribe a handler from a specific event type.

        Args:
            event_type: The type of event to unsubscribe from
            handler: The handler to unsubscribe
        """
        self._publisher.unsubscribe(event_type, handler)

    def get_publisher_stats(self) -> Dict[str, Any]:
        """Get statistics about the event publisher."""
        if hasattr(self._publisher, '_handlers'):
            handler_counts = {
                event_type: len(handlers)
                for event_type, handlers in self._publisher._handlers.items()
            }
            global_handler_count = len(getattr(self._publisher, '_global_handlers', []))

            return {
                "handler_counts_by_event_type": handler_counts,
                "global_handler_count": global_handler_count,
                "total_event_types": len(handler_counts),
            }
        return {}


# Factory function for creating the event publisher service
def create_event_publisher_service(
    enable_logging: bool = True,
    enable_metrics: bool = True,
    enable_audit: bool = True,
    enable_notifications: bool = True,
    logger: Optional[logging.Logger] = None,
) -> WorkflowEventPublisherService:
    """
    Factory function for creating a configured event publisher service.

    Args:
        enable_logging: Whether to enable structured logging handler
        enable_metrics: Whether to enable metrics handler
        enable_audit: Whether to enable audit handler
        enable_notifications: Whether to enable notification handler
        logger: Optional logger instance

    Returns:
        Configured event publisher service
    """
    return WorkflowEventPublisherService(
        enable_logging=enable_logging,
        enable_metrics=enable_metrics,
        enable_audit=enable_audit,
        enable_notifications=enable_notifications,
        logger=logger,
    )


# Dependency injection helper
class EventPublisherServiceFactory:
    """Factory for creating event publisher service instances."""

    @staticmethod
    def create(
        config: Optional[Dict[str, Any]] = None,
        logger: Optional[logging.Logger] = None,
    ) -> WorkflowEventPublisherService:
        """
        Create event publisher service from configuration.

        Args:
            config: Configuration dictionary
            logger: Optional logger instance

        Returns:
            Configured event publisher service
        """
        config = config or {}

        return WorkflowEventPublisherService(
            enable_logging=config.get('enable_logging', True),
            enable_metrics=config.get('enable_metrics', True),
            enable_audit=config.get('enable_audit', True),
            enable_notifications=config.get('enable_notifications', True),
            logger=logger,
        )