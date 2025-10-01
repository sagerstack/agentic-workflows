# Domain Events System

This document provides a comprehensive guide to the domain events system implemented for the workflow execution lifecycle following Domain-Driven Design (DDD) principles.

## Overview

The domain events system enables observability, auditing, and integration with external systems by raising events during workflow execution lifecycle. Events are raised by the `WorkflowExecutionContext` aggregate root and can be handled by various handlers for logging, metrics, auditing, and notifications.

## Architecture

### Core Components

1. **DomainEvent** - Base class for all domain events
2. **DomainEventPublisher** - Interface for publishing events
3. **DomainEventHandler** - Protocol for handling events
4. **WorkflowExecutionContext** - Aggregate root that raises events
5. **Event Handlers** - Infrastructure handlers for logging, metrics, etc.
6. **Publisher Service** - Service layer for event publishing

### Design Principles

- **Immutability**: Events are immutable once created
- **Rich Context**: Events contain all necessary information for downstream processing
- **Correlation Tracing**: Events support correlation IDs for distributed tracing
- **Error Isolation**: Handler failures don't affect other handlers
- **Clean Architecture**: Clear separation between domain and infrastructure concerns

## Event Types

### Workflow Lifecycle Events

#### WorkflowStarted
Raised when a workflow execution begins.

```python
WorkflowStarted(
    aggregate_id="workflow-123",
    workflow_name="data-processing",
    execution_mode="LOOP",
    max_iterations=5,
    max_duration_seconds=3600,
    started_at=datetime.now(timezone.utc),
    global_context={"input_file": "data.csv"},
    correlation_id="corr-123"
)
```

#### WorkflowCompleted
Raised when a workflow execution completes successfully.

```python
WorkflowCompleted(
    aggregate_id="workflow-123",
    workflow_name="data-processing",
    completed_at=datetime.now(timezone.utc),
    duration_seconds=245.7,
    total_iterations=3,
    successful_iterations=3,
    total_steps_executed=9,
    final_context={"output_file": "result.csv"}
)
```

#### WorkflowFailed
Raised when a workflow execution fails.

```python
WorkflowFailed(
    aggregate_id="workflow-123",
    workflow_name="data-processing",
    failed_at=datetime.now(timezone.utc),
    error_message="Step execution timeout",
    failure_reason="step_timeout",
    current_iteration=2,
    completed_iterations=1,
    failed_step_id="step-3",
    error_context={"timeout_seconds": 300}
)
```

### Iteration Lifecycle Events

#### IterationStarted
Raised when a new workflow iteration begins.

#### IterationCompleted
Raised when an iteration completes successfully.

#### IterationFailed
Raised when an iteration fails.

### Step Lifecycle Events

#### StepStarted
Raised when a workflow step starts execution.

#### StepCompleted
Raised when a step completes successfully.

#### StepFailed
Raised when a step execution fails.

### System Events

#### ExecutionTimedOut
Raised when a workflow execution exceeds maximum allowed duration.

#### ContextVariableUpdated
Raised when a context variable is updated during execution.

## Usage Examples

### Basic Event Publishing

```python
from src.workflow_engine.domain.events.publisher_service import create_event_publisher_service

# Create event publisher service
service = create_event_publisher_service()

# Create and start workflow execution
execution_context = WorkflowExecutionContext(workflow=workflow)
execution_context.start_execution()

# Publish events from aggregate
service.publish_aggregate_events(execution_context)
```

### Manual Event Raising

```python
# Raise step events manually
execution_context.raise_step_started_event(
    step_id="step-1",
    step_name="Data Processing",
    step_type="agent_call",
    step_inputs={"prompt": "Process the data"}
)

execution_context.raise_step_completed_event(
    step_id="step-1",
    step_name="Data Processing",
    duration_seconds=15.3,
    step_output="Processed 1000 records"
)

# Publish all raised events
service.publish_aggregate_events(execution_context)
```

### Custom Event Handlers

```python
from src.workflow_engine.domain.events.base import DomainEventHandler

class CustomEventHandler:
    def handle(self, event: DomainEvent) -> None:
        # Custom event processing logic
        print(f"Handling event: {event.event_type}")

    def can_handle(self, event_type: str) -> bool:
        return event_type.startswith("Workflow")

# Register custom handler
service.subscribe_handler("WorkflowStarted", CustomEventHandler())
```

## Event Handlers

### Built-in Handlers

#### StructuredLoggingEventHandler
Logs events with structured data for observability.

```python
# Events are logged with structured data
{
    "event_id": "event-123",
    "event_type": "WorkflowStarted",
    "aggregate_id": "workflow-123",
    "correlation_id": "corr-123",
    "workflow_name": "data-processing",
    "execution_mode": "LOOP"
}
```

#### MetricsEventHandler
Extracts metrics from events for monitoring.

```python
# Get metrics from handler
metrics = service.get_metrics()
# Returns: {
#   "workflow.started_12345": 1,
#   "workflow.completed_12345": 1,
#   "workflow.duration_hist_12345": [245.7, 301.2]
# }
```

#### AuditEventHandler
Creates audit records for compliance tracking.

```python
# Get audit records
audit_records = service.get_audit_records()
# Returns comprehensive audit trail with metadata
```

#### NotificationEventHandler
Sends notifications for critical events.

```python
# Get notifications
notifications = service.get_notifications()
# Returns notifications for failures, completions, timeouts
```

## Configuration

### Creating Event Publisher Service

```python
# With default handlers
service = create_event_publisher_service()

# With custom configuration
service = create_event_publisher_service(
    enable_logging=True,
    enable_metrics=True,
    enable_audit=True,
    enable_notifications=False
)

# Using factory
from src.workflow_engine.domain.events.publisher_service import EventPublisherServiceFactory

config = {
    'enable_logging': True,
    'enable_metrics': False,
    'enable_audit': True,
    'enable_notifications': True
}

service = EventPublisherServiceFactory.create(config)
```

## Integration with Dependency Injection

```python
# In your container configuration
def configure_event_publisher(container):
    container.register(
        'event_publisher_service',
        lambda: create_event_publisher_service(
            enable_logging=True,
            enable_metrics=True,
            enable_audit=True,
            enable_notifications=True
        ),
        singleton=True
    )
```

## Testing

### Unit Tests

The system includes comprehensive unit tests covering:

- Event creation and immutability
- Event publishing and handler delegation
- Aggregate event raising
- Handler error isolation
- Integration scenarios

```bash
# Run domain events tests
poetry run python -m pytest tests/unit/test_domain_events.py -v

# Run execution context events tests
poetry run python -m pytest tests/unit/test_execution_context_events.py -v
```

### Test Coverage

The domain events system achieves high test coverage:

- Base event infrastructure: 81%
- Event handlers: 88%
- Lifecycle events: 100%
- Publisher service: 80%
- Execution context integration: 67%

## Best Practices

### Event Design

1. **Make events immutable** - Use Pydantic frozen models
2. **Include rich context** - Provide all necessary information
3. **Use correlation IDs** - Enable distributed tracing
4. **Version events** - Plan for schema evolution
5. **Keep events lightweight** - Avoid large payloads

### Handler Implementation

1. **Handle errors gracefully** - Don't let failures cascade
2. **Process events idempotently** - Handle duplicate events
3. **Keep handlers focused** - Single responsibility principle
4. **Use appropriate logging levels** - Error for failures, info for normal events
5. **Consider performance** - Avoid blocking operations

### Aggregate Integration

1. **Raise events during state transitions** - When business state changes
2. **Clear events after publishing** - Prevent memory leaks
3. **Use correlation IDs consistently** - For request tracing
4. **Publish events at transaction boundaries** - Ensure consistency

## Monitoring and Observability

### Structured Logging

Events are logged with structured data including:
- Event metadata (ID, type, timestamp)
- Aggregate information (ID, version)
- Correlation and causation IDs
- Event-specific payload data

### Metrics Collection

Key metrics collected:
- Workflow execution counts (started, completed, failed)
- Execution duration histograms
- Iteration and step metrics
- Error rates and patterns

### Audit Trail

Complete audit trail including:
- All lifecycle events with full context
- Correlation IDs for request tracing
- Timestamps for temporal analysis
- Immutable event history

## Future Enhancements

Potential future improvements:

1. **Event Store Integration** - Persist events for event sourcing
2. **External Message Bus** - Publish to Kafka, RabbitMQ, etc.
3. **Event Schema Registry** - Manage event schema versions
4. **Real-time Streaming** - Stream events to real-time processors
5. **Event Replay** - Support for replaying historical events
6. **Advanced Correlation** - Cross-service correlation tracking

## Error Handling

The system includes robust error handling:

- **Handler Isolation** - Handler failures don't affect other handlers
- **Graceful Degradation** - System continues if handlers fail
- **Error Logging** - Handler errors are logged but not propagated
- **Retry Mechanisms** - Can be added at handler level
- **Circuit Breakers** - Can be implemented for external integrations

## Performance Considerations

- **In-Memory Publishing** - Fast for single-process applications
- **Async Processing** - Can be extended for async handlers
- **Batch Publishing** - Support for publishing multiple events
- **Handler Optimization** - Lightweight handlers for performance
- **Memory Management** - Events cleared after publishing

This domain events system provides a solid foundation for observability, auditing, and system integration while maintaining clean architecture principles and high code quality standards.