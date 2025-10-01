# Agent Infrastructure Documentation

This directory contains the AI agent implementations for the Generic Agentic Workflow Engine. Each agent provides a standardized interface while implementing different integration approaches based on the AI provider's architecture.

## Agent Architecture Overview

All agents implement the `BaseAgent` interface and follow the **Adapter Pattern** to provide consistent integration with different AI services. The workflow engine supports multiple integration approaches:

1. **SDK Integration** (Claude Code)
2. **CLI Subprocess** (Gemini)
3. **Direct HTTP API** (Future: OpenAI, Anthropic Direct)

## Agent Implementations

### 1. Claude Code Agent (`claude_code_agent.py`)

**Integration Method**: Python SDK

**Architecture**:
```
Workflow Engine → claude_code_sdk → Claude Code Desktop App → Anthropic API
```

**Key Characteristics**:
- **Connection**: Direct Python SDK integration
- **Communication**: Structured message objects via `ClaudeSDKClient`
- **Streaming**: Native async streaming support
- **Error Handling**: SDK exceptions (`ClaudeSDKError`, `CLIConnectionError`)
- **Response Processing**: Structured content blocks with text extraction

### 2. Claude CLI Agent (`claude_cli_agent.py`)

**Integration Method**: CLI Subprocess

**Architecture**:
```
Workflow Engine → AsyncIO Subprocess → Claude CLI → Claude Code Desktop App → Anthropic API
```

**Key Characteristics**:
- **Connection**: External process execution via `asyncio.create_subprocess_exec()`
- **Communication**: Text-based stdin/stdout/stderr pipes
- **Process Model**: Separate OS process with async/await coordination
- **Error Handling**: Enhanced error pattern detection and CLI return codes
- **Response Processing**: Text parsing with comprehensive error detection

**Implementation Details**:
```python
from claude_code_sdk import ClaudeSDKClient, ClaudeCodeOptions

async with ClaudeSDKClient(options=options) as client:
    await client.query(prompt)
    async for message in client.receive_response():
        if hasattr(message, "content") and message.content:
            for block in message.content:
                if hasattr(block, "text") and block.text:
                    full_response_content.append(block.text)
```

**Dependencies**:
- `claude_code_sdk` Python package
- Claude Code desktop application
- `ANTHROPIC_API_KEY` environment variable

**Error Context**:
- ❌ **Limited HTTP Context**: No direct access to HTTP status codes
- ❌ **Text-based Errors**: API errors returned as text content (e.g., "Credit balance is too low")
- ✅ **Structured Exceptions**: Python exception hierarchy for SDK errors

### 2. Gemini CLI Agent (`gemini_cli_agent.py`)

**Integration Method**: External CLI Process

**Architecture**:
```
Workflow Engine → AsyncIO Subprocess → Gemini CLI (Node.js) → Google Gemini API
```

**Key Characteristics**:
- **Connection**: External process execution via `asyncio.create_subprocess_exec()`
- **Communication**: Text-based stdin/stdout/stderr pipes
- **Process Model**: Separate OS process with async/await coordination
- **Error Handling**: HTTP status codes and structured JSON error responses
- **Response Processing**: Text parsing of CLI output

**Implementation Details**:
```python
command = ["/usr/local/bin/gemini", "-p", prompt]
process = await asyncio.create_subprocess_exec(
    *command,
    stdout=asyncio.subprocess.PIPE,
    stderr=asyncio.subprocess.PIPE
)
stdout, stderr = await asyncio.wait_for(
    process.communicate(),
    timeout=timeout
)
```

**Dependencies**:
- Gemini CLI tool (`/usr/local/bin/gemini`)
- `GOOGLE_API_KEY` or `GEMINI_API_KEY` environment variable
- Node.js runtime (for Gemini CLI)

**Error Context**:
- ✅ **Rich HTTP Context**: Direct access to HTTP status codes (503, 429, etc.)
- ✅ **Structured API Errors**: JSON error responses with detailed context
- ✅ **Process-level Errors**: Exit codes and stderr parsing
- ✅ **Retry Logic**: Built-in retry mechanisms with backoff

### 3. Cursor CLI Agent (`cursor_cli_agent.py`)

**Integration Method**: External CLI Process (Similar to Gemini)

**Architecture**:
```
Workflow Engine → AsyncIO Subprocess → Cursor CLI → Cursor AI Service
```

**Status**: Implementation follows the same subprocess pattern as Gemini CLI.

## Integration Patterns Comparison

| Aspect | SDK Integration (Claude) | CLI Subprocess (Gemini) | Direct HTTP (Future) |
|--------|-------------------------|-------------------------|----------------------|
| **Process Model** | Same process | Separate process | Same process |
| **Communication** | Method calls | Pipes (stdin/stdout) | HTTP requests |
| **Error Context** | Limited | Rich (HTTP codes) | Full HTTP context |
| **Dependencies** | Python SDK + Desktop App | CLI tool + Node.js | HTTP client library |
| **Performance** | Low latency | Process overhead | Network latency |
| **Error Detection** | Text patterns needed | Native HTTP errors | Native HTTP errors |
| **Streaming** | Native support | Text parsing | Server-sent events |
| **Isolation** | Shared process | Process isolation | Shared process |

## Error Handling Strategies

### Claude Code (SDK-Based) Error Handling

**Challenge**: Limited error context from SDK abstraction.

```python
# SDK returns error messages as text content
output_text = "Credit balance is too low"  # Not detected as error!

# Solution: Implement error pattern detection
def _detect_error_response(self, response_text: str) -> bool:
    error_patterns = [
        "credit balance is too low",
        "rate limit exceeded",
        "unauthorized",
        "authentication failed"
    ]
    return any(pattern in response_text.lower() for pattern in error_patterns)
```

### Gemini CLI (Subprocess-Based) Error Handling

**Advantage**: Rich error context with HTTP status codes.

```python
# CLI provides structured error information
if process.returncode != 0:
    error_data = json.loads(stderr)
    if error_data.get("status") == 503:
        # Handle service unavailable with retry logic

# API errors detected in stderr even with returncode 0
has_api_error = (
    stderr_str and (
        "error" in stderr_str.lower() or
        "503" in stderr_str or
        "authentication" in stderr_str.lower()
    )
)
```

## Health Check Implementation

Each agent implements health checks differently based on their integration method:

### Claude Code Health Check
```python
async def health_check(self) -> bool:
    if not self.is_available():
        return False
    try:
        async with ClaudeSDKClient() as client:
            await client.query("hello")  # Lightweight test
        return True
    except Exception:
        return False
```

### Gemini CLI Health Check
```python
async def health_check(self) -> bool:
    if not self.is_available():
        return False
    try:
        command = [self._gemini_path, "-p", "test"]
        process = await asyncio.create_subprocess_exec(*command, ...)
        stdout, stderr = await process.communicate()
        return process.returncode == 0
    except Exception:
        return False
```

## Performance Considerations

### SDK Integration (Claude)
- ✅ **Low Latency**: Direct method calls within same process
- ✅ **Memory Efficiency**: Shared memory space
- ❌ **Dependency Risk**: Desktop application required
- ❌ **Error Detection**: Requires text pattern matching

### CLI Subprocess (Gemini)
- ✅ **Process Isolation**: Failures don't crash main application
- ✅ **Rich Error Context**: Full HTTP status and error details
- ✅ **Tool Independence**: Can be used outside Python
- ❌ **Process Overhead**: Creating/destroying processes per call
- ❌ **Text Parsing**: stdout/stderr string processing required

## Adding New Agents

To implement a new agent, follow these steps:

### 1. Choose Integration Pattern

**SDK Integration** (if Python SDK available):
- Inherit from `BaseAgent`
- Import and configure the SDK client
- Handle SDK-specific exceptions
- Implement error pattern detection if needed

**CLI Subprocess** (if CLI tool available):
- Follow the Gemini CLI pattern
- Implement command building logic
- Parse stdout/stderr responses
- Handle HTTP status codes from CLI tool

**Direct HTTP** (if no SDK/CLI available):
- Use `aiohttp` or similar HTTP client
- Implement request/response handling
- Handle HTTP status codes directly
- Implement authentication and retry logic

### 2. Implement Required Methods

```python
class NewAIAgent(BaseAgent):
    async def execute_step(self, step: Step, context: dict[str, Any],
                          files: list[Path] | None = None) -> dict[str, Any]:
        # Implementation specific to integration method

    def is_available(self) -> bool:
        # Check environment variables and dependencies

    async def health_check(self) -> bool:
        # Lightweight connectivity test
```

### 3. Update Agent Factory

Add the new agent to `agent_factory_adapter.py`:
```python
def create_agent(self, agent_type: str) -> BaseAgent:
    if agent_type == "new_ai":
        return NewAIAgent()
    # ... existing agents
```

### 4. Add Configuration

Update workflow YAML schema to support the new agent:
```yaml
steps:
  - id: "new_ai_step"
    agent: "new_ai"
    model: "new-ai-model-name"
    # ... other configuration
```

## Testing Strategies

### Unit Testing
- Mock the integration layer (SDK clients, subprocess calls)
- Test error handling paths
- Verify response parsing logic

### Integration Testing
- Test with actual agent APIs (using test API keys)
- Verify health check functionality
- Test timeout and retry mechanisms

### E2E Testing
- Test full workflow execution with real agent interactions
- Verify cross-agent variable substitution
- Test failure scenarios and recovery

## Future Enhancements

1. **Connection Pooling**: For HTTP-based agents, implement connection reuse
2. **Response Caching**: Cache responses for repeated identical prompts
3. **Load Balancing**: Distribute requests across multiple agent instances
4. **Circuit Breaker**: Implement circuit breaker pattern for failing agents
5. **Metrics Collection**: Enhanced performance and reliability metrics
6. **Async Batching**: Group multiple requests for batch-supporting APIs

## Troubleshooting

### Common Issues

**Claude Code Agent**:
- "Credit balance is too low" → Check Anthropic account credits
- "Module not found" → Ensure `claude_code_sdk` is installed
- Connection errors → Verify Claude Code desktop app is running

**Gemini CLI Agent**:
- HTTP 503 errors → Google service overloaded, implement backoff
- "Command not found" → Install Gemini CLI tool
- Authentication errors → Verify API key environment variables

**General Agent Issues**:
- Timeout errors → Adjust step timeout configuration
- Memory issues → Monitor subprocess resource usage
- Rate limiting → Implement exponential backoff strategies

### Debugging

Enable debug logging to trace agent execution:
```bash
export LOG_LEVEL=DEBUG
poetry run workflow-engine run your-workflow.yaml
```

Check agent-specific logs in the workflow execution logs:
- Agent initialization and availability
- Command construction and execution
- Response processing and validation
- Error handling and recovery attempts