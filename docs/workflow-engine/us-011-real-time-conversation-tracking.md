# User Story US-011: Real-Time Conversation File Updates

## Story

**As a** workflow developer and operator
**I want** the conversation markdown file to be updated in real-time during agent execution
**So that** I can monitor workflow progress, debug agent interactions, and have complete visibility into the conversation flow even while agents are still processing

## Current Problem

Currently, the conversation file (`logs/conv/workflow-{name}-{timestamp}_conversation.md`) remains empty with a placeholder message "Workflow execution in progress..." until the entire workflow completes successfully. This creates several issues:

1. **No visibility during execution**: Users cannot see what prompt was sent to agents or monitor progress
2. **Debugging difficulties**: When workflows fail, there's no record of the actual conversation that occurred
3. **Poor user experience**: Long-running workflows appear stalled with no indication of activity
4. **Missing audit trail**: If a workflow crashes, the conversation history is lost
5. **Agent-specific response logging failures**: Observed issue where Claude CLI responses are completely missing from conversation logs while Cursor CLI responses are captured correctly, indicating inconsistent agent response processing

## Acceptance Criteria

### AC-1: Pre-Agent Execution Update
**Given** a workflow step is about to execute an agent (Claude CLI, Cursor CLI, etc.)
**When** the agent command is constructed and ready to be invoked
**Then** the conversation file should be updated with:
- Step identifier and name
- Timestamp of execution start
- The complete prompt being sent to the agent
- Context files being referenced
- Agent configuration (model, timeout, etc.)

**Example Format:**
```markdown
## Step 1: generate_market_research
**Started:** 2025-09-24 07:03:38 UTC
**Agent:** claude_cli (model: opus)
**Timeout:** 3600 seconds

### Prompt Sent to Agent:
```
Follow the RESEARCH guide specifications to conduct comprehensive market research for globaldex.
POB Reference: docs/globaldex/discovery/pob-globaldx.md.
...
```

**Context Files:**
- @product-development/guides/research.md
- @product-development/personas/market-researcher.md
- @docs/globaldx/discovery/pob-globaldx.md

**Status:** 🔄 Executing...

---
```

### AC-2: Post-Agent Execution Update
**Given** an agent has completed execution (successfully or with error)
**When** the agent returns its response
**Then** the conversation file should be updated with:
- Completion timestamp
- Execution duration
- Full response from the agent
- Success/failure status
- Any error messages if applicable
- Files created or modified by the agent

**Example Format:**
```markdown
**Completed:** 2025-09-24 07:06:42 UTC
**Duration:** 3 minutes 4 seconds
**Status:** ✅ Success

### Agent Response:
```
I've successfully executed comprehensive market research for globaldx following the RESEARCH guide specifications.

## Summary
Created comprehensive market research document at `docs/globaldx/strategy/market-research-globaldx.md`...
```

**Files Created:**
- docs/globaldx/strategy/market-research-globaldx.md

---
```

### AC-3: Error Handling
**Given** an agent execution fails or times out
**When** the error occurs
**Then** the conversation file should be updated with:
- Error timestamp
- Error type and message
- Partial response if any
- Debugging information

### AC-4: Multi-Step Workflow Support
**Given** a workflow has multiple steps
**When** each step executes
**Then** each step's conversation should be appended to the same file in chronological order

### AC-5: Background Process Visibility
**Given** a workflow is running in the background
**When** a user checks the conversation file
**Then** they should see real-time updates of the current step's progress

### AC-6: Agent Response Consistency
**Given** multiple different agent types (Claude CLI, Cursor CLI, etc.) are used in a workflow
**When** each agent completes execution
**Then** all agent responses should be captured and logged consistently regardless of agent type
**And** no agent responses should be missing from the conversation log

## Technical Implementation Notes

### Service Responsibilities
- **ConversationMarkdownService**: Handle real-time file updates
- **Agent implementations**: Report execution start/completion events
- **ExecuteWorkflowUseCase**: Orchestrate conversation updates

### Update Triggers
1. **Pre-execution**: After agent command construction, before subprocess spawn
2. **Post-execution**: Immediately after agent subprocess completion
3. **Error scenarios**: On timeout, agent failure, or system error

### File Safety
- Use atomic writes to prevent corruption during concurrent access
- Implement file locking if multiple processes might write simultaneously
- Ensure UTF-8 encoding and proper line endings

### Performance Considerations
- Minimize I/O operations while maintaining real-time updates
- Buffer small updates and flush periodically
- Avoid blocking agent execution for file operations

## Definition of Done
- [ ] Conversation files show prompt immediately when sent to agent
- [ ] Conversation files show response immediately when received from agent
- [ ] Multi-step workflows show complete conversation history
- [ ] Error scenarios are properly captured in conversation files
- [ ] Background workflows provide real-time conversation visibility
- [ ] No performance degradation to agent execution
- [ ] All existing tests pass
- [ ] New tests cover real-time update scenarios
- [ ] Documentation updated with new conversation file format

## Priority: HIGH
This story addresses a critical user experience issue that affects workflow debugging, monitoring, and transparency.

## Estimated Effort: 3-5 story points
- Modify ConversationMarkdownService for real-time updates
- Update all agent implementations to trigger conversation updates
- Add error handling for conversation file operations
- Create comprehensive tests for various scenarios
- Update workflow execution orchestration