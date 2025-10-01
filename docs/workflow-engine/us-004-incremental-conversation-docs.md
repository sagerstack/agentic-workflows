# User Story: Incremental Conversation Document Generation

## Summary
As a workflow user, I want conversation documents to be generated incrementally per step during workflow execution, so that I can monitor progress in real-time and access conversation history even if workflows fail or are interrupted.

## User Story
**As a** workflow engine user
**I want** conversational text documents to be generated per step and incrementally appended during workflow execution
**So that** I can access conversation history immediately after each step completes, rather than waiting for the entire workflow to finish

## Current Behavior
- Conversation markdown files (e.g., `workflow-agentic-bidirectional-chat-200925-161511_conversation.md`) are generated only at the end of workflow completion
- If a workflow fails or is interrupted, conversation data may be lost
- Users cannot monitor step-by-step conversation progress during long-running workflows
- Debugging failed workflows requires examining JSON logs rather than readable conversation history

## Desired Behavior
- Conversation document is created at workflow start with metadata and structure
- After each step completion, the conversation document is immediately updated with:
  - Step details (agent, model, execution time)
  - Full prompt sent to the agent
  - Complete response received from the agent
  - Step timing and status information
- Document is incrementally built throughout workflow execution
- If workflow fails, conversation history up to the failure point is preserved
- Users can monitor conversation progress in real-time by viewing the file

## Acceptance Criteria

### AC1: Document Creation at Workflow Start
- **Given** a workflow execution begins
- **When** the first step is about to execute
- **Then** a conversation markdown file is created with:
  - Workflow metadata (name, execution ID, start time)
  - Initial document structure
  - Status: "in_progress"

### AC2: Incremental Step Appending
- **Given** a workflow step completes successfully
- **When** the step execution finishes
- **Then** the conversation document is immediately updated with:
  - Step header with agent, model, and execution time
  - Full prompt text sent to the agent
  - Complete response received from the agent
  - Step completion timestamp

### AC3: Real-time Progress Monitoring
- **Given** a long-running workflow is executing
- **When** I view the conversation document during execution
- **Then** I can see all completed steps and their conversation history
- **And** the document shows current execution status

### AC4: Failure Preservation
- **Given** a workflow fails or is interrupted during execution
- **When** I check the conversation document after failure
- **Then** all conversation history up to the failure point is preserved
- **And** the document status indicates the failure point
- **And** error information is included in the final entry

### AC5: Completion Finalization
- **Given** a workflow completes successfully
- **When** all steps have finished
- **Then** the conversation document is finalized with:
  - Final status: "completed"
  - Overall workflow metrics
  - Completion timestamp
  - Summary statistics

### AC6: File Location and Naming
- **Given** any workflow execution
- **When** conversation documents are generated
- **Then** files follow existing naming convention: `workflow-{name}-{timestamp}_conversation.md`
- **And** files are saved to the `logs/conv/` directory
- **And** file permissions match existing log files

## Technical Implementation Notes

### Current Architecture
- Conversation markdown generation is handled by `ConversationMarkdownService`
- Currently triggered only at workflow completion
- Located in: `src/workflow_engine/domain/services/conversation_markdown_service.py`

### Required Changes
1. **Workflow Execution Integration**
   - Hook into step completion events in `ExecuteWorkflowUseCase`
   - Create conversation file at workflow start
   - Update file after each step completion

2. **ConversationMarkdownService Enhancement**
   - Add method for incremental document creation
   - Add method for appending step results
   - Add method for finalizing completed workflows
   - Add error handling for file I/O operations

3. **Event System Integration**
   - Listen for `StepCompleted` domain events
   - Trigger conversation document updates
   - Handle `WorkflowFailed` events for failure preservation

4. **File Management**
   - Implement atomic file operations to prevent corruption
   - Handle concurrent access if multiple workflows run simultaneously
   - Ensure proper file locking and error recovery

### Benefits
- **Real-time Monitoring**: Users can track workflow progress as it happens
- **Improved Debugging**: Conversation history available even for failed workflows
- **Better User Experience**: Immediate access to step results without waiting for completion
- **Failure Resilience**: No loss of conversation data due to interruptions
- **Operational Visibility**: Easier monitoring of long-running workflows

### Risks and Considerations
- **File I/O Performance**: Frequent file updates may impact performance on slow storage
- **Concurrent Access**: Multiple workflows writing to different files simultaneously
- **File Corruption**: Risk of partial writes if process is killed during file update
- **Storage Space**: Incrementally written files may use more disk space during execution

### Dependencies
- Existing `ConversationMarkdownService` class
- Domain events system (`StepCompleted`, `WorkflowFailed`, etc.)
- Workflow execution use case (`ExecuteWorkflowUseCase`)
- File system operations and logging infrastructure

## Definition of Done
- [ ] Conversation documents are created at workflow start
- [ ] Documents are updated incrementally after each step
- [ ] Failed workflows preserve conversation history up to failure point
- [ ] Real-time monitoring works for long-running workflows
- [ ] File naming and location conventions are maintained
- [ ] All acceptance criteria are met
- [ ] Unit tests cover incremental document generation
- [ ] Integration tests verify end-to-end behavior
- [ ] Performance impact is acceptable for typical workflows
- [ ] Documentation is updated with new behavior

## Priority
**High** - This enhancement significantly improves user experience and workflow debugging capabilities.

## Estimated Effort
**Medium** - Requires modifications to existing conversation service and workflow execution logic, but builds on established patterns.

## Known Bugs

### Bug: Multiple Conversation Files Generated for Same Workflow Instance

**Description:** The `get_incremental_conversation_filepath` method in `ConversationMarkdownService` generates a new timestamp every time it's called, resulting in multiple conversation files being created for the same workflow instance instead of a single file that gets updated incrementally.

**Root Cause:** In `src/workflow_engine/domain/services/conversation_markdown_service.py` at lines 722-724:
```python
local_timestamp = datetime.now()
timestamp_str = local_timestamp.strftime('%Y%m%d-%H%M%S')
```

The method is calling `datetime.now()` instead of using the provided `timestamp` parameter, causing a new filename to be generated each time the method is called during:
- Initial document creation
- Step result appending
- Document finalization

**Impact:**
- Multiple conversation files created per workflow execution
- Loss of true incremental updating behavior
- Potential confusion for users monitoring workflow progress
- Inconsistent file naming between different calls

**Expected Behavior:**
- Single conversation file created at workflow start
- Same file updated incrementally as steps complete
- Consistent filename throughout workflow execution lifecycle

### Task List for Bug Fixes

#### Task 1: Fix Timestamp Usage in get_incremental_conversation_filepath
- **File:** `src/workflow_engine/domain/services/conversation_markdown_service.py`
- **Line:** 722-724
- **Fix:** Use the provided `timestamp` parameter instead of calling `datetime.now()`
- **Priority:** High
- **Estimated Effort:** Low (5 minutes)

#### Task 2: Update Method Documentation
- **File:** `src/workflow_engine/domain/services/conversation_markdown_service.py`
- **Line:** 705-725
- **Fix:** Update docstring to clarify that the method uses the provided timestamp parameter
- **Priority:** Medium
- **Estimated Effort:** Low (2 minutes)

#### Task 3: Fix Related Unit Tests
- **File:** `tests/unit/workflow_engine/domain/services/test_conversation_markdown_service.py`
- **Fix:** Update tests that currently expect/mock the broken behavior
- **Priority:** High
- **Estimated Effort:** Medium (15 minutes)

#### Task 4: Add Integration Test for Single File Behavior
- **Fix:** Create integration test that verifies only one conversation file is created per workflow
- **Priority:** Medium
- **Estimated Effort:** Medium (20 minutes)

#### Task 5: Clean Up Existing Multiple Files (Optional)
- **Fix:** Create utility script to identify and clean up multiple conversation files from the same workflow
- **Priority:** Low
- **Estimated Effort:** Medium (30 minutes)