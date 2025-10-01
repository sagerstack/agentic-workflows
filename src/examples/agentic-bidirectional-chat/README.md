# Agentic Bidirectional Chat Example

This example demonstrates **bidirectional conversation** between two AI agents using the Generic Agentic Workflow Engine. Claude (Haiku model) and Gemini (1.5 Flash model) collaborate to create a story together, with each agent building upon the other's contributions.

## Overview

- **Workflow Type**: Loop-based execution with 6 iterations
- **Agent 1**: Claude Code (claude-3-5-haiku-20241022)
- **Agent 2**: Gemini CLI (gemini-1.5-flash)
- **Use Case**: Collaborative creative storytelling
- **Execution Mode**: LOOP with cross-iteration variable substitution

## Key Features Demonstrated

### 🔄 **Bidirectional Communication**
- Each agent reads and responds to the other agent's output
- Variable substitution enables seamless conversation flow
- `${claude_storyteller.output}` and `${gemini_storyteller.output}` create the chat dynamic

### 🎭 **Creative Collaboration**
- Claude focuses on descriptive, atmospheric storytelling
- Gemini adds new elements and maintains narrative momentum
- Both agents work together to advance the plot naturally

### 🛡 **Robust Configuration**
- **Fallback Agents**: Each agent can fall back to the other if unavailable
- **Timeout Management**: 120 seconds per step with overall 30-minute workflow timeout
- **Error Handling**: Graceful degradation if one agent fails

### 📝 **Variable Substitution**
- **Theme Input**: `${story_theme}` allows customizable story topics
- **Cross-Agent References**: `${agent_name.output}` enables conversation flow
- **Conditional Logic**: Jinja2 templates handle first iteration vs. subsequent iterations

## Usage

### Basic Execution
```bash
# Default space exploration theme
poetry run workflow-engine run src/examples/agentic-bidirectional-chat/agentic-bidirectional-chat.yaml

# Custom story theme
poetry run workflow-engine run src/examples/agentic-bidirectional-chat/agentic-bidirectional-chat.yaml \
  --input story_theme="underwater adventure" \
  --input initial_prompt="Begin a tale of deep sea explorers who discover an ancient civilization"
```

### Advanced Examples
```bash
# Mystery theme
poetry run workflow-engine run src/examples/agentic-bidirectional-chat/agentic-bidirectional-chat.yaml \
  --input story_theme="detective mystery" \
  --input initial_prompt="A detective arrives at a crime scene with an impossible puzzle"

# Fantasy adventure
poetry run workflow-engine run src/examples/agentic-bidirectional-chat/agentic-bidirectional-chat.yaml \
  --input story_theme="fantasy quest" \
  --input initial_prompt="A young mage discovers a forbidden spell that could save or destroy the kingdom"

# Sci-fi thriller
poetry run workflow-engine run src/examples/agentic-bidirectional-chat/agentic-bidirectional-chat.yaml \
  --input story_theme="artificial intelligence" \
  --input initial_prompt="Scientists create an AI that begins questioning its own existence"
```

## Expected Output

The workflow will generate a collaborative story through 6 iterations (12 total contributions):

```
Iteration 1:
- Claude: Opens the story with atmospheric description
- Gemini: Adds characters and initial conflict

Iteration 2:
- Claude: Develops the setting and builds tension
- Gemini: Introduces new challenges or discoveries

Iteration 3-6:
- Continued back-and-forth storytelling
- Each agent builds naturally on the previous contribution
- Story develops with increasing complexity and engagement
```

## Technical Details

### Workflow Configuration
- **Execution Mode**: `loop` (multiple iterations)
- **Max Iterations**: 6 (12 total agent interactions)
- **Timeout**: 30 minutes total, 2 minutes per step
- **Variable Substitution**: Cross-iteration persistence

### Agent Setup
```yaml
claude_storyteller:
  agent: "claude_code"
  model: "claude-3-5-haiku-20241022"
  fallback_agent: "gemini_cli"

gemini_storyteller:
  agent: "gemini_cli"
  model: "gemini-1.5-flash"
  fallback_agent: "claude_code"
```

### Prompt Engineering
- **Variable Substitution**: Uses `${variable_name:default_value}` syntax for dynamic prompts
- **Context Awareness**: Each agent sees the other's previous contribution
- **Creative Direction**: Specific instructions for narrative development
- **Consistency**: Guidelines to maintain story coherence

## Architecture Benefits

This example showcases several advanced workflow engine features:

### 🏗 **Clean Architecture**
- Domain models handle workflow execution
- Infrastructure adapters manage agent communication
- Application services orchestrate the conversation flow

### 📊 **Domain Events**
- Step completion events track each contribution
- Iteration events monitor conversation progress
- Workflow lifecycle events provide full audit trail

### 🔄 **Variable Substitution**
- Cross-iteration variable persistence
- Dynamic prompt generation based on previous outputs
- Template-based conditional logic

### 🛡 **Error Handling**
- Agent health checks before execution
- Fallback mechanisms if primary agents fail
- Timeout management for responsive execution
- Comprehensive error context and logging

## Customization

### Story Themes
Change the `story_theme` input to explore different genres:
- `"time travel"`
- `"post-apocalyptic survival"`
- `"magical realism"`
- `"space colonization"`
- `"ancient mythology"`

### Prompt Modifications
Edit the workflow file to:
- Adjust the creative direction for each agent
- Modify the number of sentences per contribution
- Change the collaborative dynamic (debate, problem-solving, etc.)
- Add specific constraints or requirements

### Agent Configuration
- Swap models (e.g., use Claude Sonnet for more detailed responses)
- Adjust timeouts based on response complexity
- Modify fallback strategies
- Add additional agents for multi-party conversations

## Monitoring and Observability

The workflow generates comprehensive logs including:
- Conversation flow between agents
- Response times and performance metrics
- Variable substitution details
- Error handling and recovery actions

Check the generated log files in `logs/` directory for detailed execution traces.

## Next Steps

This example can be extended to:
- **Multi-party conversations** with 3+ agents
- **Structured debates** with opposing viewpoints
- **Problem-solving scenarios** with different expertise areas
- **Interactive fiction** with user input integration
- **Educational content** with teacher-student dynamics

The bidirectional chat pattern demonstrated here forms the foundation for complex multi-agent interactions and collaborative AI workflows.