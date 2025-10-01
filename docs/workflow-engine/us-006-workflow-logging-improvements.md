# US-006: Workflow Logging Improvements

## User Story
**As a** workflow developer
**I want** comprehensive and actionable logging for workflow execution
**So that** I can quickly diagnose and resolve workflow issues without extensive manual investigation

## Background
During troubleshooting of the POB (Product Opportunity Brief) workflow, significant gaps in logging capability were identified that hindered efficient problem resolution. The current logging system provides basic execution tracking but lacks the detail, structure, and error handling needed for effective debugging of complex workflow issues.

## Problem Statement
The current workflow logging system has several critical limitations:

1. **Silent Failures**: Workflows fail without error logging, making diagnosis impossible
2. **Insufficient Detail**: Log entries lack contextual information needed for troubleshooting
3. **Poor Error Visibility**: No comprehensive error handling or catch-all logging
4. **Inconsistent Structure**: Redundant fields and unclear naming conventions
5. **Limited Agent Visibility**: No pre-execution logging, only post-completion entries
6. **Variable Resolution Issues**: No logging of variable substitution failures

## Current State Analysis

### Existing Log Structure Issues
- **Redundant fields**: `msg` duplicates `message`, `levelno` redundant with `level`
- **Unclear naming**: `name` vs `module`, `taskName` with sequential numbering
- **Poor field ordering**: Important correlation fields buried in structure
- **Inconsistent formatting**: Mix of single-line JSON and multi-line structures

### Critical Debugging Gaps Identified
1. **Silent Workflow Failures**: POB workflow stops at "Starting iteration 1" with no error logs
2. **Variable Resolution Failures**: Bad syntax `{pob_reviewer.output}` causes silent failure
3. **Agent Execution Black Box**: 17+ second gaps with no visibility during execution
4. **Missing Error Context**: No catch-all exception handling at any level
5. **No Pre-Execution Logging**: Can't distinguish setup vs execution failures

### Comparison Analysis
- **Working workflows** (bidirectional chat): Complete execution trace with all steps visible
- **Failing workflows** (POB): Silent termination after initialization with no error indication
- **Error detection**: Currently impossible to identify failure points or root causes

## Requirements

### Functional Requirements

#### FR-1: Enhanced Log Structure
- **Description**: Improve log entry structure for ELK stack compatibility and clarity
- **Details**:
  - Rename `name` → `logger` for ELK standard compliance
  - Rename `module` → `module_name` and position after logger
  - Remove duplicate `msg` field (keeping `message`)
  - Remove redundant `levelno` field (keeping `level` string)
  - **Remove `taskName` field completely** - replaced by `execution_id` with GUID format
  - Add `service` field (always "workflow-engine")
  - Add `host` field with machine hostname
  - **Move `workflow_name` and `execution_id` to be the first fields** in all log entries
  - **Prettify JSON formatting** with proper indentation for readability

#### FR-2: Agent Execution Lifecycle Logging
- **Description**: Comprehensive logging of agent execution phases
- **Details**:
  - **Pre-execution log**: Command to be executed, timeout, parameters
  - **Post-execution log**: Results, timing, exit codes, output
  - **Single output field**: Truncated at 500 characters with "(truncated)" suffix
  - **Remove redundancy**: Eliminate `output_preview` and `full_output` fields
  - **Timing visibility**: Clear execution start and completion timestamps
  - **Context variables explanation**: `context_variables` field contains available variable names for substitution tracking (execution_id, iteration, step outputs, workflow inputs)

#### FR-3: Comprehensive Error Handling and Logging
- **Description**: Catch-all exception handling with rich error context in ELK-compliant format
- **Details**:
  - **Workflow-level exception handler**: Top-level try/catch around entire execution
  - **Iteration-level exception handler**: Catch iteration-specific failures
  - **Step-level exception handler**: Individual step execution failures
  - **Agent-level exception handler**: Command execution and communication errors
  - **Service-level exception handler**: Variable substitution, file validation errors
  - **Structured error object**: Include `error.type`, `error.message`, `error.code` fields
  - **Error context**: Add `available_variables`, `prompt_template`, `workflow_state`
  - **Stack traces**: Full Python stack traces in `error.stack_trace` field
  - **Error categorization**: Structured error types for automated handling

#### FR-4: Variable Resolution Error Logging
- **Description**: Detailed logging of variable substitution processes
- **Details**:
  - Log all variable resolution attempts with success/failure status
  - Failed resolutions include available variables and missing variable names
  - Variable scope tracking (step, iteration, workflow level)
  - Prompt template context showing where resolution failed
  - Before/after values for successful substitutions (sanitized)

#### FR-5: Agent Command Construction and Execution Logging
- **Description**: Complete visibility into agent command lifecycle
- **Details**:
  - Command construction logging with full command string
  - Pre-execution environment and parameter logging
  - Exit code and error output capture for failed commands
  - Timeout detection and logging
  - Command execution timing and resource usage

#### FR-6: Workflow State Context in Error Logs
- **Description**: Rich context capture for all error conditions
- **Details**:
  - Current workflow state (iteration, step, completion status)
  - Available variables and their values at time of error
  - Execution phase (initialization, variable resolution, agent execution)
  - Previous step outputs and success/failure status
  - Resource utilization and timing context

#### FR-7: ELK Stack Format Compliance
- **Description**: Ensure complete compatibility with ELK stack and industry logging standards
- **Details**:
  - **File Format**: Change extension from `.log` to `.ndjson` (JSON Lines format)
  - **Timestamp Format**: Use `@timestamp` field with ISO 8601 UTC format (`2025-09-21T16:09:40.123Z`)
  - **Character Encoding**: Enforce UTF-8 encoding for all log files
  - **Standard Fields**: Include ELK-standard fields (`service`, `host`, `logger`)
  - **JSON Lines Structure**: One JSON object per line with newline separators
  - **Field Mapping**: Map existing fields to ELK conventions (`name` → `logger`, `timestamp` → `@timestamp`)
  - **Data Types**: Ensure consistent data types (numbers as numbers, not strings)
  - **Error Structure**: Structured `error` object with `type`, `message`, and context fields
  - **JSON Prettification**: Format JSON with proper indentation for enhanced human readability while maintaining .ndjson compliance

### Non-Functional Requirements

#### NFR-1: Performance Impact
- Logging overhead must not exceed 5% of workflow execution time
- Asynchronous logging implementation where possible
- Configurable log levels to control verbosity and performance impact

#### NFR-2: Security and Privacy
- Automatic sanitization of sensitive data in all log outputs
- Configurable data masking rules for different data types
- No credential, API key, or PII logging in any circumstances
- Secure handling of error context that may contain sensitive information

#### NFR-3: Maintainability and Operations
- Structured JSON logging for machine readability and parsing
- Log rotation and retention policies for production environments
- Integration capabilities with monitoring and alerting systems
- Configurable log destinations (file, console, remote aggregation)

## Acceptance Criteria

### AC-1: ELK Stack Compliance and JSON Formatting
- [ ] All log files use `.ndjson` extension instead of `.log`
- [ ] All log entries use `@timestamp` field with ISO 8601 UTC format
- [ ] All log files enforce UTF-8 encoding
- [ ] All log entries include ELK-standard fields (`service`, `host`, `logger`)
- [ ] Field mapping correctly transforms `name` → `logger`, `timestamp` → `@timestamp`
- [ ] **`workflow_name` and `execution_id` appear as the first two fields** in every log entry
- [ ] `execution_id` uses GUID format for global uniqueness
- [ ] Duplicate fields (`msg`, `levelno`) are removed from all entries
- [ ] **`taskName` field completely removed** from all log entries
- [ ] **JSON formatting is prettified** with proper indentation for readability
- [ ] Log entries maintain consistent JSON Lines structure across all modules

### AC-2: Agent Execution Visibility and Context Variables
- [ ] Pre-execution log entry shows command before execution starts
- [ ] Post-execution log entry shows results and timing after completion
- [ ] Output field truncated at 500 characters with clear truncation indicator
- [ ] Execution gaps eliminated - no silent periods during agent execution
- [ ] Command construction failures logged with full context
- [ ] **`context_variables` field contains available variable names** for substitution tracking (execution_id, iteration, step outputs, workflow inputs)

### AC-3: Comprehensive Error Handling
- [ ] All workflow failures produce error log entries with ELK-compliant structure
- [ ] Exception handlers implemented at workflow, iteration, step, and agent levels
- [ ] Structured `error` object includes `type`, `message`, `code`, and `stack_trace` fields
- [ ] Error context includes `available_variables`, `prompt_template`, and `workflow_state`
- [ ] Error categorization enables automated issue identification
- [ ] Silent failures eliminated - every failure generates diagnostic logs

### AC-4: Variable Resolution Transparency
- [ ] All variable substitution attempts logged with success/failure status
- [ ] Failed variable resolutions include available variables list
- [ ] Variable resolution errors include prompt template context
- [ ] Cross-iteration variable tracking for loop workflows
- [ ] Variable value sanitization prevents sensitive data exposure

### AC-5: Agent Command Execution Tracking
- [ ] Full command strings logged before execution
- [ ] Exit codes and error output captured for all command executions
- [ ] Timeout scenarios detected and logged with execution context
- [ ] Command execution timing tracked for performance analysis
- [ ] Agent communication failures logged with retry context

### AC-6: Error Context and Debugging
- [ ] Workflow state captured at time of all errors
- [ ] Error logs include available variables and their values
- [ ] Execution phase clearly identified for all failures
- [ ] Previous step context available for debugging step dependencies
- [ ] Resource and timing context included in error reports

## Implementation Approach

### Phase 1: ELK Stack Compliance Foundation (1-2 weeks)
1. **Implement ELK-compliant logging framework**
   - Change file extension from `.log` to `.ndjson`
   - Implement ISO 8601 UTC timestamp format (`@timestamp` field)
   - Enforce UTF-8 encoding for all log files
   - Create base log entry structure with ELK-standard fields
   - Implement GUID-based execution_id generation
   - Add `service` and `host` fields to all log entries

2. **Update field mapping and structure**
   - Map `name` → `logger`, `timestamp` → `@timestamp`
   - Remove redundant fields (`msg`, `levelno`)
   - Establish ELK-compliant field ordering and naming conventions
   - Ensure consistent data types (numbers as numbers, not strings)
   - Update all existing log statements to new structure

### Phase 2: Agent Execution Enhancement (1-2 weeks)
1. **Add pre-execution logging**
   - Log command construction and parameters
   - Capture execution environment and timeout settings
   - Implement command validation and error logging

2. **Enhance post-execution logging**
   - Implement output truncation with clear indicators
   - Add timing and performance metrics
   - Capture exit codes and error output

### Phase 3: Error Handling Implementation (2-3 weeks)
1. **Implement catch-all exception handlers**
   - Workflow-level exception handling
   - Step and agent-level error capture
   - Service-level error logging (variable resolution, file operations)

2. **Add error context capture**
   - Workflow state serialization for error contexts
   - Variable availability tracking and logging
   - Execution phase identification and logging

### Phase 4: Variable Resolution and Advanced Features (1-2 weeks)
1. **Variable resolution logging**
   - Track all substitution attempts and results
   - Log available variables for failed resolutions
   - Implement sanitization for sensitive variable values

2. **Performance and monitoring integration**
   - Add performance metrics collection
   - Implement configurable log levels
   - Create monitoring system integration points

## Testing Strategy

### Unit Tests
- Test log message generation and structure validation
- Verify sanitization rules for sensitive data
- Test exception handler invocation and context capture
- Validate performance impact measurement

### Integration Tests
- Test logging across complete workflow execution lifecycles
- Verify log correlation and sequencing across components
- Test error scenario logging with various failure types
- Validate variable resolution logging in complex scenarios

### Performance Tests
- Measure logging overhead impact on workflow execution
- Test log volume and performance under concurrent workflow execution
- Verify asynchronous logging performance characteristics
- Test memory usage impact of error context capture

### Debugging Validation Tests
- Reproduce POB workflow issues and verify error logging
- Test debugging efficiency with enhanced logs
- Validate error context usefulness for issue resolution
- Test log analysis tools and procedures

## Success Metrics

### Troubleshooting Efficiency
- **Target**: 70% reduction in time to identify workflow issues
- **Measurement**: Time from issue report to root cause identification
- **Baseline**: Current POB workflow issue (multiple hours of investigation)

### Log Diagnostic Capability
- **Target**: 95% of workflow issues diagnosable from logs alone
- **Measurement**: Percentage of issues resolved without additional debugging tools
- **Baseline**: Current capability (~30% for complex issues)

### Error Detection Coverage
- **Target**: 100% of workflow failures produce diagnostic error logs
- **Measurement**: Percentage of failed workflows with error log entries
- **Baseline**: Current silent failure rate (~60% for initialization issues)

### ELK Stack Compatibility
- **Target**: 100% successful ingestion into ELK stack without transformation
- **Measurement**: Log parsing success rate in Elasticsearch
- **Baseline**: Current logs require transformation before ingestion

### Performance Impact
- **Target**: <3% overhead from enhanced logging
- **Measurement**: Workflow execution time with/without enhanced logging
- **Baseline**: Current minimal logging overhead

### Developer Experience
- **Target**: Improved developer satisfaction with debugging capabilities
- **Measurement**: Developer survey on logging usefulness and efficiency
- **Baseline**: Current frustration with silent failures and debugging difficulty

## Dependencies and Integration

### Technical Dependencies
- Workflow engine core infrastructure and execution framework
- Agent execution and communication systems
- Variable substitution and template processing services
- File validation and I/O operation systems
- Error handling and exception management infrastructure

### External System Integration
- Log aggregation systems (ELK stack, Splunk, etc.)
- Monitoring and alerting platforms (Prometheus, Grafana, etc.)
- APM (Application Performance Monitoring) tools
- CI/CD pipeline integration for automated log analysis

### Configuration Requirements
- Environment-based log level configuration
- Sensitive data sanitization rule configuration
- Log rotation and retention policy settings
- Remote logging destination configuration
- Performance monitoring threshold settings

## Risk Assessment and Mitigation

### High-Risk Areas
1. **Performance Impact**: Enhanced logging could impact workflow execution times
   - **Mitigation**: Asynchronous logging, configurable levels, performance testing
2. **Log Volume**: Comprehensive logging could generate excessive log data
   - **Mitigation**: Intelligent truncation, rotation policies, selective verbosity
3. **Sensitive Data Exposure**: Error contexts might contain sensitive information
   - **Mitigation**: Comprehensive sanitization rules, security review processes

### Medium-Risk Areas
1. **Implementation Complexity**: Cross-cutting changes across multiple system components
   - **Mitigation**: Phased implementation, comprehensive testing, gradual rollout
2. **Backward Compatibility**: Changes might affect existing log analysis tools
   - **Mitigation**: Compatibility layer, migration tools, documentation updates

## Priority: High

This user story addresses critical infrastructure needs that directly impact:
- Development velocity and efficiency
- System reliability and observability
- Production readiness and operational capability
- Developer experience and satisfaction

The POB workflow debugging challenges demonstrate the urgent need for these improvements to enable effective workflow development and maintenance.

## Estimated Effort: 12 Story Points

Complex infrastructure enhancement requiring:
- Cross-cutting changes across multiple system components
- Comprehensive error handling implementation
- Performance optimization and testing
- Security and privacy considerations
- Integration with monitoring and operational systems

## Acceptance Definition of Done

- [ ] All acceptance criteria validated through automated tests
- [ ] Performance impact measured and within acceptable limits
- [ ] Security review completed for sensitive data handling
- [ ] Documentation updated for new logging structure and capabilities
- [ ] Migration guide created for existing log analysis tools
- [ ] Monitoring integration tested and validated
- [ ] Developer training materials created and delivered
- [ ] Production rollout plan approved and tested