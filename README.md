# Generic Agentic Workflow Engine

[![Python](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![Poetry](https://img.shields.io/badge/poetry-dependency%20management-blue.svg)](https://python-poetry.org/)
[![Code Style](https://img.shields.io/badge/code%20style-black-black.svg)](https://github.com/psf/black)

A sophisticated, production-ready workflow engine for orchestrating multi-step AI agent conversations and collaborative task execution.

## Overview

The Generic Agentic Workflow Engine specializes in **bidirectional AI conversations** and **iterative multi-agent collaboration**. Define workflows where AI agents (Claude CLI, Cursor CLI, etc.) engage in dynamic conversations, building on each other's outputs across multiple iterations. Perfect for creative collaboration, research workflows, and complex problem-solving scenarios.

**Key Use Cases:**
- **Creative Storytelling**: Collaborative narrative creation between AI agents
- **Research & Analysis**: Multi-perspective analysis and iterative refinement
- **Product Development**: Market research, requirements gathering, and strategic planning
- **Code Reviews**: Multiple AI agents providing different perspectives on code quality

### Key Features

- 🤖 **Bidirectional AI Conversations**: Dynamic conversations between Claude CLI, Cursor CLI, and other AI agents
- 🔄 **Iterative Workflows**: LOOP mode for multi-iteration collaboration with cross-iteration context persistence
- 🔧 **Dynamic Variable Substitution**: Agents reference each other's outputs (`${agent_id.output}`) and workflow parameters
- 📝 **Conversation Tracking**: Real-time conversation logging and markdown documentation generation
- 🛡 **Fallback Mechanisms**: Automatic fallback between agents if one becomes unavailable
- 📊 **Rich Observability**: Comprehensive domain events, structured logging, and execution metrics
- 🏗 **Clean Architecture**: Production-ready with domain-driven design and dependency injection
- ⚡ **Easy Configuration**: YAML-based workflow definitions with parameter templating

## Requirements

- **Python**: 3.11 or higher
- **Poetry**: For dependency management and virtual environment
- **Environment Variables**:
  - `ANTHROPIC_API_KEY`: Required for Claude CLI agent
- **CLI Tools**:
  - Claude Code CLI (for claude_cli agent)
  - Cursor IDE (for cursor_cli agent)

## Quick Start

### 1. Installation

```bash
# Clone the repository
git clone <repository-url>
cd agentic-workflows

# Install dependencies
poetry install

# Set up environment variables
cp .env.example .env
# Edit .env with your API keys
```

### 2. Basic Usage

```bash
# Run a workflow with direct parameter format
poetry run workflow-engine run path/to/workflow.yaml --param_name=value

# Example with the bidirectional chat workflow
poetry run workflow-engine run src/examples/agentic-bidirectional-chat/agentic-bidirectional-chat.yaml \
  --story_theme="cyberpunk adventure" \
  --initial_prompt="Start a story about hackers in Neo Tokyo"
```

### 3. Bidirectional AI Chat Example

The workflow engine excels at multi-agent conversations. Here's the bidirectional chat workflow (`src/examples/agentic-bidirectional-chat/agentic-bidirectional-chat.yaml`):

```yaml
name: "Agentic Bidirectional Chat - Creative Storytelling"

inputs:
  - name: "story_theme"
    value: "space exploration"
  - name: "initial_prompt"
    value: "Start a collaborative story about brave explorers discovering something unexpected"

settings:
  execution_mode: "loop"
  max_iterations: 2
  max_duration: 600
  max_duration_type: "seconds"

steps:
  - id: "claude_storyteller"
    name: "Claude Creative Writer"
    prompt: |
      You are a creative storytelling AI focused exclusively on narrative creation.

      Story theme: ${story_theme}
      Initial prompt: ${initial_prompt}
      Previous contribution: "${cursor_storyteller.output}"

      Continue the story by adding 2-3 engaging sentences with vivid details.
    agent: "claude_cli"
    model: "sonnet"
    timeout: 120
    outputs:
      - type: "raw-text"
        required: true
        description: "Claude's creative story contribution"

  - id: "cursor_storyteller"
    name: "Cursor Creative Collaborator"
    prompt: |
      Continue this collaborative story about ${story_theme}.

      Claude's contribution: "${claude_storyteller.output}"

      Add 2-3 sentences building on Claude's story while introducing new elements.
    agent: "cursor_cli"
    model: "auto"
    timeout: 120
    outputs:
      - type: "raw-text"
        required: true
        description: "Cursor's collaborative story contribution"
```

Run it:
```bash
poetry run workflow-engine run src/examples/agentic-bidirectional-chat/agentic-bidirectional-chat.yaml \
  --story_theme="cyberpunk adventure" \
  --initial_prompt="Start a story about hackers in Neo Tokyo"
```

## Features

### Multi-Agent Support
- **Claude CLI Agent**: Integration with Claude Code CLI for advanced reasoning and analysis
- **Cursor CLI Agent**: Integration with Cursor AI for code understanding and collaboration
- **Agent Health Checks**: Automatic availability detection and intelligent fallback mechanisms
- **Bidirectional Communication**: Agents can reference each other's outputs in real-time
- **Extensible Architecture**: Plugin-based system for adding new AI providers

### Execution Modes
- **SINGLE**: Execute workflow once and complete
- **LOOP**: Execute multiple iterations with variable persistence across iterations

### Variable Substitution
- **Workflow Inputs**: `${input_name}`
- **Step Outputs**: `${step_id.output}`
- **Cross-Iteration Context**: Variables persist and build across iterations

### File Processing
- **Pattern Discovery**: Find files using glob patterns (`*.txt`, `**/*.md`)
- **Processing Chains**: Iteration-based file naming and archiving
- **Validation**: Comprehensive file output validation with configurable rules

### Domain Events System
Comprehensive event tracking for:
- Workflow lifecycle (started, completed, failed)
- Iteration management (started, completed, failed)
- Step execution (started, completed, failed)
- System events (timeouts, variable updates)

## Architecture

### Clean Architecture Layers

```
┌─────────────────────────────────────┐
│             Presentation            │
│         (CLI, Main Entry)          │
├─────────────────────────────────────┤
│            Application              │
│     (Use Cases, DTOs, Services)     │
├─────────────────────────────────────┤
│              Domain                 │
│  (Models, Services, Events, Rules)  │
├─────────────────────────────────────┤
│           Infrastructure            │
│    (Agents, File System, Parsers)   │
└─────────────────────────────────────┘
```

### Key Components

- **Workflow Execution Context**: Central aggregate managing workflow state
- **Agent Factory**: Creates and manages AI agent instances with health checks
- **Domain Services**: Business logic for iteration management, variable substitution, validation
- **Event Publisher**: Publishes domain events for observability and integration
- **Dependency Container**: IoC container for service resolution

### Domain-Driven Design

- **Aggregates**: `WorkflowExecutionContext`, `Step`, `Workflow`
- **Value Objects**: `ExecutionStatus`, `StepExecutionResult`
- **Domain Events**: Rich event hierarchy for workflow lifecycle
- **Domain Services**: Complex business logic encapsulation

## Configuration

### Environment Variables

```bash
# Required
ANTHROPIC_API_KEY=your_claude_api_key_here

# Optional Configuration
LOG_LEVEL=INFO
GENERATE_CONVERSATION_MARKDOWN=true
DEBUG_MODE=false
JSON_LOG_PRETTY=true
```

**Configuration Options:**
- `LOG_LEVEL`: Sets logging verbosity (DEBUG, INFO, WARNING, ERROR)
- `GENERATE_CONVERSATION_MARKDOWN`: Creates markdown files of workflow conversations
- `DEBUG_MODE`: Enables additional debugging output
- `JSON_LOG_PRETTY`: Formats JSON logs with indentation for better readability (useful for development)

### Workflow YAML Structure

```yaml
name: "Workflow Name"

# Input variables for the workflow
inputs:
  - name: "variable_name"
    value: "default_value"

# Execution configuration
settings:
  execution_mode: "loop"  # or "single"
  max_iterations: 5
  max_duration: 3600
  max_duration_type: "seconds"

# Workflow steps
steps:
  - id: "unique_step_id"
    name: "Human Readable Step Name"
    prompt: "Step prompt with ${variable_substitution}"
    agent: "claude_code"  # or "gemini_cli"
    model: "claude-3-5-haiku-20241022"
    timeout: 300
    fallback_agent: "gemini_cli"  # optional
    file_patterns: ["*.txt", "*.md"]  # optional
    outputs:
      - type: "raw-text"
        required: true
        description: "Output description"
```

### Agent Configuration

#### Claude CLI Agent
```yaml
agent: "claude_cli"
model: "sonnet"  # or "haiku", "opus"
timeout: 120
fallback_agent: "cursor_cli"
```

#### Cursor CLI Agent
```yaml
agent: "cursor_cli"
model: "auto"  # Uses Cursor's default model selection
timeout: 120
fallback_agent: "claude_cli"
```

## Usage

### Command Line Interface

```bash
# Basic workflow execution (uses default values from workflow)
poetry run workflow-engine run <workflow.yaml>

# With parameter overrides (direct parameter format)
poetry run workflow-engine run <workflow.yaml> \
  --param_name1=value1 \
  --param_name2=value2

# Example: Bidirectional chat with custom parameters
poetry run workflow-engine run src/examples/agentic-bidirectional-chat/agentic-bidirectional-chat.yaml \
  --story_theme="cyberpunk adventure" \
  --initial_prompt="Hackers discover a hidden AI in Neo Tokyo"

# Using Python module
PYTHONPATH=src poetry run python -m workflow_engine.main run <workflow.yaml>
```

### Variable Substitution Examples

```yaml
steps:
  - id: "step1"
    prompt: "Process this data: ${input_data}"

  - id: "step2"
    prompt: "Build upon the previous result: ${step1.output}"

  - id: "step3"
    prompt: "Combine inputs ${input_data} with ${step1.output} and ${step2.output}"
```

### File Processing

```yaml
steps:
  - id: "file_processor"
    prompt: "Process these files"
    file_patterns:
      - "data/*.csv"
      - "reports/**/*.md"
    file_search_dir: "./workspace"
```

### Multi-Iteration Workflows

The workflow engine excels at iterative, multi-agent conversations where agents build on each other's outputs across multiple iterations:

```yaml
name: "Bidirectional AI Collaboration"
settings:
  execution_mode: "loop"
  max_iterations: 3

steps:
  - id: "claude_step"
    prompt: |
      Story theme: ${story_theme}
      Previous contribution: "${cursor_step.output}"

      Continue the collaborative story with 2-3 engaging sentences.
    agent: "claude_cli"
    model: "sonnet"

  - id: "cursor_step"
    prompt: |
      Build on Claude's story: "${claude_step.output}"

      Add 2-3 sentences that advance the plot with new elements.
    agent: "cursor_cli"
    model: "auto"
```

This creates a dynamic conversation where each agent responds to the other across multiple iterations, building a collaborative narrative.

## Project Structure

```
agentic-workflows/
├── src/
│   └── workflow_engine/
│       ├── __init__.py
│       ├── main.py                 # CLI entry point
│       ├── config.py               # Application configuration
│       ├── container.py            # Dependency injection
│       ├── logging.py              # Logging configuration
│       ├── application/            # Application layer
│       │   ├── use_cases/          # Use case implementations
│       │   ├── services.py         # Application services
│       │   └── dtos.py             # Data transfer objects
│       ├── domain/                 # Domain layer
│       │   ├── models/             # Domain entities and value objects
│       │   ├── services/           # Domain services
│       │   ├── events/             # Domain events system
│       │   └── exceptions.py       # Domain exceptions
│       └── infrastructure/         # Infrastructure layer
│           ├── agents/             # AI agent implementations
│           ├── file_system/        # File system operations
│           ├── parsers/            # YAML workflow parsing
│           └── persistence/        # Data persistence
├── tests/
│   ├── unit/                       # Unit tests
│   ├── integration/                # Integration tests
│   └── e2e/                        # End-to-end tests
│       └── test-workflows/         # Sample workflows for testing
├── logs/                           # Application logs
├── CLAUDE.md                       # Claude Code specific documentation
├── pyproject.toml                  # Poetry configuration
└── README.md                       # This file
```

### Key Files

- **`src/workflow_engine/main.py`**: CLI entry point and workflow execution
- **`src/workflow_engine/application/use_cases/execute_workflow.py`**: Core workflow orchestration
- **`src/workflow_engine/domain/models/execution_context.py`**: Workflow state management
- **`src/workflow_engine/domain/events/`**: Complete domain events system
- **`src/workflow_engine/infrastructure/agents/`**: AI agent implementations

## Testing

### Running Tests

```bash
# Run all tests with coverage
poetry run pytest

# Run specific test file
poetry run pytest tests/unit/test_domain_models.py -v

# Run single test
poetry run pytest tests/unit/test_domain_models.py::TestWorkflow::test_workflow_creation -v

# Run E2E tests
poetry run pytest tests/e2e/ -v

# Generate coverage report
poetry run pytest --cov=src/workflow_engine --cov-report=html
```

### Test Categories

- **Unit Tests**: Test individual components in isolation
- **Integration Tests**: Test component interactions
- **E2E Tests**: Test complete workflow execution scenarios

### E2E Test Examples

```bash
# Run E2E tests
poetry run pytest tests/e2e/test_workflow_execution.py -v

# Test with actual bidirectional chat workflow
poetry run workflow-engine run src/examples/agentic-bidirectional-chat/agentic-bidirectional-chat.yaml \
  --story_theme="space exploration" \
  --initial_prompt="Astronauts discover an ancient alien artifact"

# Run a complex multi-step workflow
poetry run workflow-engine run product-development/workflows/wf-market-research.yaml \
  --product_name="myproduct" \
  --pob_reference="docs/myproduct/discovery/pob-myproduct.md"
```

### Code Quality

```bash
# Code formatting
poetry run black src tests

# Type checking
poetry run mypy src

# Linting
poetry run flake8 src tests
```

## Changelog

### Version 0.1.0 (Current)

#### Features
- ✅ Multi-agent workflow orchestration (Claude Code, Gemini CLI)
- ✅ LOOP and SINGLE execution modes
- ✅ Variable substitution with cross-iteration persistence
- ✅ File processing with pattern discovery and validation
- ✅ Comprehensive domain events system
- ✅ Clean Architecture implementation with DDD principles
- ✅ Structured exception handling with retry mechanisms
- ✅ JSON-structured logging with correlation IDs
- ✅ CLI interface with flexible input handling
- ✅ Health checks and agent fallback mechanisms

#### Architecture
- ✅ Clean Architecture layers (Domain, Application, Infrastructure)
- ✅ Dependency injection container with auto-resolution
- ✅ Domain events with structured logging, metrics, and audit trails
- ✅ Comprehensive error handling hierarchy
- ✅ Type-safe implementations with Pydantic models

#### Testing
- ✅ Unit tests with high coverage (67-100% across components)
- ✅ Integration tests for component interactions
- ✅ E2E tests with real AI agent workflows
- ✅ Automated test suite with pytest and coverage reporting

## Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Make your changes following the existing patterns
4. Run tests and ensure code quality (`poetry run pytest && poetry run black src`)
5. Commit your changes (`git commit -m 'Add amazing feature'`)
6. Push to the branch (`git push origin feature/amazing-feature`)
7. Open a Pull Request

## License

This project is licensed under the MIT License - see the LICENSE file for details.

## Support

For questions, issues, or contributions:
- Create an issue in the repository
- Follow the existing architecture patterns
- Maintain test coverage above 80%
- Use conventional commit messages