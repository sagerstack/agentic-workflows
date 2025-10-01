# US-005: Dynamic Bash Timeout Parameter

## Overview
As a developer using the workflow engine, I want the bash timeout parameter to be configurable so that I can control execution timeouts based on my specific workflow requirements without modifying code.

## User Story
**As a** workflow developer
**I want** to configure bash timeout values dynamically
**So that** I can control execution timeouts for different workflows without code changes

## Acceptance Criteria

### AC1: Default Timeout Configuration
- **Given** the workflow engine is configured
- **When** no timeout parameter is specified
- **Then** the system should use a default timeout value from the environment configuration
- **And** the default value should be configurable in the `.env` file

### AC2: Command Line Timeout Override
- **Given** a workflow is being executed
- **When** the `--timeout` command line argument is provided with a value in minutes
- **Then** the system should use the provided timeout value instead of the default
- **And** the timeout value should be converted from minutes to the appropriate internal format

### AC3: Timeout Value Validation
- **Given** a timeout value is provided
- **When** the value is not a valid positive number
- **Then** the system should display an appropriate error message
- **And** exit gracefully without executing the workflow

### AC4: Timeout Application
- **Given** a timeout value is configured (default or override)
- **When** bash commands are executed during workflow steps
- **Then** all bash operations should respect the configured timeout value
- **And** timeout errors should be handled appropriately

## Technical Requirements

### Environment Configuration
- Add `BASH_TIMEOUT_MINUTES` environment variable to `.env` file
- Default value: 30 minutes
- Configuration should be loaded in the config module

### Command Line Interface
- Add `--timeout` CLI argument to workflow execution command
- Accept timeout value in minutes (integer or float)
- Validate input and provide clear error messages for invalid values

### Implementation Areas
- `src/workflow_engine/config.py`: Add timeout configuration
- `src/workflow_engine/main.py`: Add CLI argument parsing
- Agent implementations: Apply timeout to bash operations
- Error handling: Proper timeout exception handling

## Definition of Done
- [ ] Environment variable `BASH_TIMEOUT_MINUTES` is configurable in `.env`
- [ ] CLI accepts `--timeout` parameter with validation
- [ ] Default timeout is loaded from configuration
- [ ] Command line timeout overrides default value
- [ ] All bash operations respect the configured timeout
- [ ] Unit tests cover timeout configuration and validation
- [ ] Integration tests verify timeout behavior
- [ ] Error handling is implemented for invalid timeout values
- [ ] Documentation is updated with usage examples

## Examples

### Default Usage
```bash
# Uses default timeout from .env file
poetry run workflow-engine run my-workflow.yaml
```

### Override Timeout
```bash
# Uses 60-minute timeout
poetry run workflow-engine run my-workflow.yaml --timeout 60

# Uses 2.5-minute timeout
poetry run workflow-engine run my-workflow.yaml --timeout 2.5
```

### Environment Configuration
```bash
# .env file
BASH_TIMEOUT_MINUTES=30
```

## Notes
- Timeout values should be specified in minutes for user convenience
- Internal conversion to seconds/milliseconds as needed by implementation
- Consider impact on existing workflows and backward compatibility
- Ensure timeout applies to all bash operations within the workflow engine