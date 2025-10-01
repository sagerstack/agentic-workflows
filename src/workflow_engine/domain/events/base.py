"""
Base domain event infrastructure following DDD principles.

This module provides the foundational classes for domain events, including
the base event class, publisher interface, and handler protocol.
"""

from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Any, Dict, Type, Protocol, List, Callable, Optional
from uuid import uuid4

from pydantic import BaseModel, Field, ConfigDict


class DomainEvent(BaseModel):
    """
    Base class for all domain events.

    Domain events represent significant business occurrences that have happened
    in the domain. They are immutable and contain all necessary context for
    downstream processing.
    """

    # Event metadata
    event_id: str = Field(default_factory=lambda: str(uuid4()), description="Unique event identifier")
    event_type: str = Field(..., description="Type of the domain event")
    occurred_on: datetime = Field(default_factory=lambda: datetime.now(timezone.utc), description="When the event occurred")
    aggregate_id: str = Field(..., description="ID of the aggregate that raised the event")
    aggregate_version: int = Field(default=1, ge=1, description="Version of the aggregate when event occurred")

    # Event payload
    event_data: Dict[str, Any] = Field(default_factory=dict, description="Event-specific data payload")

    # Correlation and tracing
    correlation_id: Optional[str] = Field(None, description="Correlation ID for tracing related events")
    causation_id: Optional[str] = Field(None, description="ID of the command/event that caused this event")

    model_config = ConfigDict(
        frozen=True,  # Events are immutable
        json_encoders={datetime: lambda v: v.isoformat()},
        arbitrary_types_allowed=True
    )

    def __init__(self, **data):
        # Automatically set event_type from class name if not provided
        if 'event_type' not in data:
            data['event_type'] = self.__class__.__name__
        super().__init__(**data)

    def to_dict(self) -> Dict[str, Any]:
        """Convert event to dictionary for serialization."""
        return self.model_dump(mode='json')

    def get_event_headers(self) -> Dict[str, Any]:
        """Get event headers for message bus integration."""
        headers = {
            'event_id': self.event_id,
            'event_type': self.event_type,
            'occurred_on': self.occurred_on.isoformat(),
            'aggregate_id': self.aggregate_id,
            'aggregate_version': self.aggregate_version,
        }

        if self.correlation_id:
            headers['correlation_id'] = self.correlation_id
        if self.causation_id:
            headers['causation_id'] = self.causation_id

        return headers


class DomainEventHandler(Protocol):
    """Protocol for domain event handlers."""

    def handle(self, event: DomainEvent) -> None:
        """
        Handle a domain event.

        Args:
            event: The domain event to handle
        """
        ...

    def can_handle(self, event_type: str) -> bool:
        """
        Check if this handler can handle the given event type.

        Args:
            event_type: The type of event to check

        Returns:
            True if this handler can handle the event type
        """
        ...


class DomainEventPublisher(ABC):
    """
    Abstract base class for domain event publishers.

    Publishers are responsible for dispatching domain events to registered
    handlers and external systems.
    """

    @abstractmethod
    def publish(self, event: DomainEvent) -> None:
        """
        Publish a domain event.

        Args:
            event: The domain event to publish
        """
        pass

    @abstractmethod
    def publish_batch(self, events: List[DomainEvent]) -> None:
        """
        Publish multiple domain events as a batch.

        Args:
            events: List of domain events to publish
        """
        pass

    @abstractmethod
    def subscribe(self, event_type: str, handler: DomainEventHandler) -> None:
        """
        Subscribe a handler to a specific event type.

        Args:
            event_type: The type of event to subscribe to
            handler: The handler to subscribe
        """
        pass

    @abstractmethod
    def unsubscribe(self, event_type: str, handler: DomainEventHandler) -> None:
        """
        Unsubscribe a handler from a specific event type.

        Args:
            event_type: The type of event to unsubscribe from
            handler: The handler to unsubscribe
        """
        pass


class InMemoryEventPublisher(DomainEventPublisher):
    """
    In-memory implementation of domain event publisher.

    This publisher maintains event handlers in memory and publishes events
    synchronously. Suitable for single-process applications and testing.
    """

    def __init__(self):
        self._handlers: Dict[str, List[DomainEventHandler]] = {}
        self._global_handlers: List[DomainEventHandler] = []

    def publish(self, event: DomainEvent) -> None:
        """Publish a single domain event to all registered handlers."""
        # Send to specific handlers for this event type
        event_handlers = self._handlers.get(event.event_type, [])
        for handler in event_handlers:
            try:
                handler.handle(event)
            except Exception as e:
                # Log error but don't stop other handlers
                # In production, this should use proper logging
                print(f"Error handling event {event.event_type} with handler {handler}: {e}")

        # Send to global handlers (handlers that want all events)
        for handler in self._global_handlers:
            if handler.can_handle(event.event_type):
                try:
                    handler.handle(event)
                except Exception as e:
                    print(f"Error handling event {event.event_type} with global handler {handler}: {e}")

    def publish_batch(self, events: List[DomainEvent]) -> None:
        """Publish multiple events in order."""
        for event in events:
            self.publish(event)

    def subscribe(self, event_type: str, handler: DomainEventHandler) -> None:
        """Subscribe a handler to a specific event type."""
        if event_type not in self._handlers:
            self._handlers[event_type] = []

        if handler not in self._handlers[event_type]:
            self._handlers[event_type].append(handler)

    def unsubscribe(self, event_type: str, handler: DomainEventHandler) -> None:
        """Unsubscribe a handler from a specific event type."""
        if event_type in self._handlers:
            self._handlers[event_type] = [h for h in self._handlers[event_type] if h != handler]

    def subscribe_global(self, handler: DomainEventHandler) -> None:
        """Subscribe a handler to receive all events."""
        if handler not in self._global_handlers:
            self._global_handlers.append(handler)

    def unsubscribe_global(self, handler: DomainEventHandler) -> None:
        """Unsubscribe a global handler."""
        self._global_handlers = [h for h in self._global_handlers if h != handler]

    def clear_handlers(self) -> None:
        """Clear all registered handlers (useful for testing)."""
        self._handlers.clear()
        self._global_handlers.clear()


class AggregateRoot(ABC):
    """
    Base class for aggregate roots that can raise domain events.

    This mixin provides event collection and publishing capabilities
    for domain aggregates.
    """

    def __init__(self):
        self._domain_events: List[DomainEvent] = []
        self._version: int = 1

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


# Utility function for creating event data
def create_event_data(**kwargs) -> Dict[str, Any]:
    """
    Create event data dictionary, filtering out None values.

    Args:
        **kwargs: Key-value pairs for event data

    Returns:
        Dictionary with non-None values only
    """
    return {k: v for k, v in kwargs.items() if v is not None}