# Structured Logging Best Practices and Implementation Guide

## Executive Summary

Structured logging transforms traditional text-based logs into machine-readable, queryable data that enables efficient troubleshooting and observability at scale. This comprehensive guide provides industry-standard formats, platform requirements, essential attributes, and implementation patterns based on research from OpenTelemetry, major cloud providers, and leading observability platforms.

## Industry-Standard Formats and Specifications

### OpenTelemetry emerges as the unified standard

**OpenTelemetry's logging specification** has become the de facto standard for modern observability, providing a vendor-neutral approach that works across platforms. The specification defines a comprehensive data model with required fields like `ObservedTimestamp` (uint64 nanoseconds) and optional fields including `TraceId`, `SpanId`, and structured `Attributes` that enable correlation across logs, metrics, and traces.

The **JSON Lines (NDJSON) format** offers the optimal balance of simplicity and performance for high-volume logging. Each log entry occupies a single line as valid JSON, enabling stream processing with standard Unix tools while maintaining human readability. This format requires UTF-8 encoding, newline separators (`\n`), and supports efficient parsing at scale.

For specialized use cases, **Elastic Common Schema (ECS)** provides rich field definitions optimized for Elasticsearch deployments, while **CloudEvents** suits event-driven architectures. Security-focused environments benefit from **Common Event Format (CEF)** with its predefined security event fields, though newer implementations increasingly favor OpenTelemetry for its broader ecosystem support.

## Essential Attributes and Format Requirements

### Core fields form the foundation of every log entry

Every structured log must include three non-negotiable fields: **timestamp**, **level**, and **message**. The timestamp should use **ISO 8601 format with UTC timezone** (`2024-03-15T14:30:45.123Z`) to ensure consistency across distributed systems. For human-readable artifacts and documentation that require simpler datetime formats, use `YYYY-MM-DD HH:mm:ss` format as defined in the product development artifact standards. Log levels follow the hierarchical order of TRACE > DEBUG > INFO > WARN > ERROR > FATAL, with numeric mappings (0-7) from RFC 5424 for cross-platform compatibility.

**Correlation and tracing attributes** enable request tracking across services. The `correlation_id` field should use UUIDv4 format for global uniqueness, while distributed tracing requires `trace_id` (32 hex characters) and `span_id` (16 hex characters) following W3C Trace Context specifications. These identifiers must propagate through HTTP headers (`X-Correlation-ID`, `X-Request-ID`) and maintain consistency across all service boundaries.

### Performance tracking requires precision

Performance attributes demand careful attention to units and precision. Duration fields should explicitly indicate units in field names (`duration_ms`, `response_time_ns`) and use numeric types with appropriate precision. Database query times, API latencies, and resource utilization metrics should include both the measurement and relevant context:

```json
{
  "db_query_time_ms": 45.2,
  "db_operation": "SELECT",
  "api_endpoint": "/api/v1/users",
  "api_response_time_ms": 230.5,
  "cpu_usage_percent": 75.5,
  "memory_usage_mb": 512
}
```

## Platform-Specific Ingestion Requirements

### Each platform has unique requirements that impact implementation

**Seq** requires the Compact Log Event Format (CLEF) with specific field prefixes (`@t` for timestamp, `@m` for message, `@l` for level). The platform excels at message template analysis and supports OpenTelemetry trace correlation through `@tr` and `@sp` fields.

**Elasticsearch/ELK Stack** mandates ECS compliance with dot-notation field names (`host.name`, `service.version`). The `@timestamp` field is required, and fields should map to appropriate Elasticsearch data types for optimal query performance. Text fields require explicit designation for full-text search capabilities.

**Datadog** enforces strict size limits: 5MB per payload, 1MB per single log, and 256 attributes per event. Reserved attributes like `host`, `source`, and `service` receive automatic processing. The platform requires unified service tagging using `env`, `service`, and `version` tags for proper correlation.

**Splunk's** HTTP Event Collector (HEC) uses token-based authentication and requires explicit source type configuration for parsing rules. The Common Information Model (CIM) field naming conventions ensure cross-application compatibility, with underscores separating field components (`src_ip`, `dest_port`).

## Comprehensive DOs and DON'Ts

### Critical DOs for production systems

**DO implement asynchronous logging** with dedicated threads for I/O operations. Synchronous logging can reduce application throughput by 20-30% and create bottlenecks under load. Configure buffer sizes based on expected volume and implement time-based (every 5 seconds) or size-based (every 100 entries) flush policies.

**DO use canonical log lines** - single comprehensive log entries per request containing all essential information. This pattern reduces log volume while maintaining complete observability:

```json
{
  "timestamp": "2024-01-15T10:30:00.123Z",
  "level": "INFO",
  "correlation_id": "req-456",
  "service": "api-gateway",
  "http_method": "POST",
  "endpoint": "/api/v1/orders",
  "status_code": 201,
  "response_time_ms": 145,
  "user_id": "user-123"
}
```

**DO implement log sampling strategies** for high-volume scenarios. Adaptive sampling increases capture rates for errors while reducing redundant info-level logs. Rate-based sampling limits logs per service per second to prevent overwhelming storage systems.

### Critical DON'Ts that cause production issues

**DON'T log sensitive data** including passwords, API keys, credit card numbers, or personally identifiable information. Implement automatic redaction using field filtering and replace sensitive values with `[REDACTED]` or tokenized identifiers. Configure logging frameworks to exclude known sensitive field patterns.

**DON'T serialize large objects** directly into logs. Instead of logging entire database records or API responses, extract relevant fields:

```json
// BAD: Entire object with 100+ fields
{"user": {/* massive object */}}

// GOOD: Relevant fields only
{"user_id": "123", "action": "profile_update", "timestamp": 1710512445123}
```

**DON'T use inconsistent formats** across services. Mixed timestamp formats, varying field names for the same data, and inconsistent log levels create parsing failures and complicate analysis. Establish organization-wide logging standards and enforce them through shared libraries.

## Schema Validation and Documentation

### Formal schemas ensure consistency at scale

JSON Schema provides the foundation for log validation and documentation. Define schemas with required fields, data types, and format constraints:

```json
{
  "$schema": "http://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "required": ["timestamp", "level", "message"],
  "properties": {
    "timestamp": {"type": "string", "format": "date-time"},
    "level": {"enum": ["ERROR", "WARN", "INFO", "DEBUG"]},
    "correlation_id": {"type": "string", "pattern": "^[a-f0-9-]{36}$"},
    "duration_ms": {"type": "number", "minimum": 0}
  }
}
```

Schema versioning strategies should follow semantic versioning principles. Minor versions add optional fields while maintaining backward compatibility. Major versions indicate breaking changes requiring migration plans. Include `schema_version` fields in logs to track evolution over time.

## Common Pitfalls and Solutions

### Time zone confusion destroys log correlation

The most pervasive issue in distributed logging involves timestamp inconsistencies. Systems using local time zones create impossible-to-correlate event sequences. **Always use UTC with explicit timezone indicators** (the 'Z' suffix or '+00:00' offset). Configure all logging frameworks, databases, and analysis tools to expect and preserve UTC timestamps.

### Lost logs in distributed systems require defensive strategies

Network partitions and service failures can cause silent log loss. Implement **local buffering with persistent queues** before shipping logs to central collectors. Use exponential backoff for retry logic and circuit breakers to prevent cascade failures. Monitor log ingestion rates and alert on significant drops that indicate collection problems.

### Character encoding issues cause parsing failures

Mixed character encodings between log producers and consumers create corrupted entries and parsing errors. **Enforce UTF-8 encoding** consistently across all components. Test logging paths with international characters, emojis, and special symbols to verify end-to-end encoding preservation.

## Implementation Examples for Different Scenarios

### HTTP request logging with complete context

Production HTTP logs must balance completeness with security:

```json
{
  "timestamp": "2024-01-15T10:30:00.123Z",
  "trace_id": "5b8aa5a2d2c872e8321cf37308d69df2",
  "span_id": "051581bf3cb55c13",
  "method": "POST",
  "path": "/api/v1/users",
  "status": 201,
  "duration_ms": 145,
  "request_size": 256,
  "response_size": 512,
  "user_agent": "Mozilla/5.0...",
  "ip": "192.168.1.100",
  "auth_user": "user-123",
  "headers": {
    "content-type": "application/json",
    "authorization": "[REDACTED]"
  }
}
```

### Exception logging with actionable context

Error logs must provide sufficient detail for debugging without exposing sensitive data:

```json
{
  "timestamp": "2024-01-15T10:30:00.123Z",
  "level": "ERROR",
  "service": "payment-service",
  "error": {
    "type": "PaymentException",
    "message": "Payment processing failed",
    "code": "PAY_001",
    "stack": "PaymentException at PaymentService.java:142...",
    "cause": "Gateway timeout after 30 seconds"
  },
  "context": {
    "transaction_id": "txn-456",
    "amount": 99.99,
    "retry_attempt": 2,
    "user_id": "user-789"
  }
}
```

## Performance and Scalability Considerations

### Optimize for both ingestion and query performance

Log volume directly impacts infrastructure costs and query performance. Implement **dynamic log level adjustment** to increase verbosity only when debugging specific issues. Use INFO level in production, WARN in staging, and reserve DEBUG for development environments.

**Index strategy determines query speed**. Index low-cardinality fields (level, status codes, environment) for fast filtering. Avoid indexing high-cardinality fields (correlation IDs, timestamps) unless required for primary queries. Use dedicated fields for frequently searched values rather than parsing them from messages.

**Batch processing improves throughput** by reducing network overhead. Configure log shippers to batch events every 5 seconds or 100 entries, whichever comes first. Compress batches using GZIP to reduce bandwidth consumption by 70-90%.

## Conclusion

Structured logging represents a fundamental shift from human-readable text to machine-processable data streams. Success requires careful attention to format standards, field consistency, security considerations, and platform-specific requirements. Organizations that implement these practices gain powerful observability capabilities, faster incident resolution, and data-driven insights into system behavior.

The key to successful implementation lies in starting with core fields (timestamp, level, message), adding correlation IDs for distributed tracing, then gradually expanding to include performance metrics and business context. Enforce standards through shared libraries, automated validation, and continuous monitoring of log quality metrics. Most importantly, treat logs as a critical data product deserving the same rigor applied to customer-facing APIs and databases.