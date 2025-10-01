# User Story: Parameter Ingestion and Workflow Restart Bugs (US-007)

## Summary
As a workflow user, I want runtime parameters to be correctly ingested and maintained across all workflow iterations, and I want workflows to execute once per invocation without unexpected restarts, so that my workflows function reliably with the provided inputs.

## User Story
**As a** workflow engine user
**I want** runtime parameters to be consistently applied throughout workflow execution and single workflow instances per invocation
**So that** my workflows execute predictably with the correct input values without duplicated executions

## Critical Bugs Identified

### Bug 1: Parameter Override Failure in Subsequent Iterations

**Description:** Runtime parameters provided via `--input` flags are correctly ingested in the first workflow execution but revert to default placeholder values in subsequent executions or iterations, causing agents to receive incorrect input values.

**Evidence from POB Workflow Execution:**

**First Execution (173157) - Correct Parameters:**
```json
"inputs": {
  "product_name": "testapp",
  "problem": "Users struggle with task management",
  "idea": "AI-powered productivity assistant",
  "target_segments": "knowledge workers, entrepreneurs",
  "known_competitors": "Notion, Asana, ClickUp",
  "capabilities": "AI/ML, mobile development, cloud infrastructure"
}
```

**Second Execution (173228) - Reverted to Defaults:**
```json
"inputs": {
  "product_name": "testapp",
  "problem": "User-provided problem description (use --input problem=value)",
  "idea": "User-provided solution idea (use --input idea=value)",
  "target_segments": "User-provided target segments (use --input target_segments=value)",
  "known_competitors": "User-provided competitors (use --input known_competitors=value)",
  "capabilities": "User-provided capabilities (use --input capabilities=value)"
}
```

**Resulting Agent Command (Broken):**
```bash
ideate --product-name="testapp" --problem="User-provided problem description (use --input problem=value)" --idea="User-provided solution idea (use --input idea=value)" --target-segments="User-provided target segments (use --input target_segments=value)" --known-competitors="User-provided competitors (use --input known_competitors=value)" --capabilities="User-provided capabilities (use --input capabilities=value)"
```

**Impact:**
- Agents receive placeholder text instead of actual user inputs
- Workflow functionality is completely broken for actual use cases
- User-provided data is lost between iterations
- Command execution fails due to invalid parameter values

### Bug 2: Unexpected Workflow Restarts Creating Multiple Files

**Description:** Single workflow invocations are creating multiple log files and conversation files due to unexpected workflow restarts, suggesting an issue with workflow lifecycle management.

**Evidence:**
Multiple files created for what should be a single workflow execution:
```
workflow-wf-product-opportunity-brief-210925-173157.log (3,219 bytes)
workflow-wf-product-opportunity-brief-210925-173228.log (7,810 bytes)
workflow-wf-product-opportunity-brief-210925-173328.log (6,100 bytes)
workflow-wf-product-opportunity-brief-210925-173452.log (3,497 bytes)
workflow-wf-product-opportunity-brief-210925-173524.log (3,219 bytes)
workflow-wf-product-opportunity-brief-210925-173605.log (3,219 bytes)

workflow-POB Iterative Refinement Workflow-20250921-093157_conversation.md
workflow-POB Iterative Refinement Workflow-20250921-093228_conversation.md
workflow-POB Iterative Refinement Workflow-20250921-093328_conversation.md
workflow-POB Iterative Refinement Workflow-20250921-093452_conversation.md
workflow-POB Iterative Refinement Workflow-20250921-093524_conversation.md
workflow-POB Iterative Refinement Workflow-20250921-093605_conversation.md
```

**Impact:**
- Resource waste due to multiple executions
- Confusion about which execution contains valid results
- Potential race conditions between concurrent executions
- Storage bloat from duplicate files

## Current Behavior

### Parameter Ingestion
- ✅ First execution: Parameters correctly loaded from command line
- ❌ Subsequent executions: Parameters revert to YAML file defaults
- ❌ Agent commands: Receive placeholder text instead of user values
- ❌ Variable substitution: Uses default values instead of provided inputs

### Workflow Execution
- ❌ Single invocation creates multiple workflow instances
- ❌ Multiple log files generated for same conceptual execution
- ❌ Multiple conversation files created
- ❌ Workflow lifecycle not properly managed

## Desired Behavior

### Parameter Ingestion
- ✅ Runtime parameters persist throughout entire workflow execution
- ✅ All iterations use the same user-provided parameter values
- ✅ Variable substitution consistently uses provided inputs
- ✅ Agent commands receive correct parameter values
- ✅ Parameter values remain stable across workflow restarts (if any)

### Workflow Execution
- ✅ Single workflow invocation creates single workflow instance
- ✅ One log file per workflow execution
- ✅ One conversation file per workflow execution
- ✅ Proper workflow lifecycle management
- ✅ No unexpected restarts or duplicate executions

## Technical Investigation Required

### Parameter Handling Analysis
1. **Parameter Loading Service**: Investigate `dynamic_parameter_service.py` for parameter persistence issues
2. **Variable Substitution**: Check `variable_substitution_service.py` for input handling across iterations
3. **Context Management**: Analyze `execution_context.py` for parameter state management
4. **Legacy vs Dynamic Parameters**: Examine interaction between legacy and dynamic parameter systems

### Workflow Lifecycle Analysis
1. **Execution Control**: Investigate `execute_workflow.py` for restart triggers
2. **Error Handling**: Check if error conditions are causing workflow restarts
3. **Iteration Management**: Analyze iteration loop for premature termination/restart
4. **CLI Integration**: Examine main CLI for multiple invocation issues

## Acceptance Criteria

### AC1: Consistent Parameter Ingestion
- **Given** a workflow is executed with `--input` parameters
- **When** the workflow runs through multiple iterations
- **Then** all iterations and agent commands use the provided parameter values
- **And** no parameters revert to YAML file defaults

### AC2: Parameter Persistence Across Restarts
- **Given** a workflow experiences any internal restarts or retries
- **When** execution continues
- **Then** all user-provided parameters are maintained
- **And** agent commands continue to receive correct values

### AC3: Single Execution Instance
- **Given** a single workflow invocation command
- **When** the workflow executes
- **Then** exactly one workflow instance is created
- **And** exactly one log file is generated
- **And** exactly one conversation file is generated

### AC4: Proper Error Handling
- **Given** a workflow encounters errors during execution
- **When** error handling occurs
- **Then** the same workflow instance handles the error
- **And** no additional workflow instances are spawned
- **And** parameters remain consistent throughout error recovery

### AC5: Variable Substitution Reliability
- **Given** workflow steps use variable substitution (e.g., `${product_name}`)
- **When** variables are resolved during step execution
- **Then** user-provided values are consistently used
- **And** placeholder text never appears in resolved prompts

## Priority
**Critical** - These bugs completely break workflow functionality with user inputs and create unreliable execution behavior.

## Estimated Effort
**High** - Requires investigation of core parameter handling and workflow lifecycle management systems, potentially touching multiple architecture layers.

## Dependencies
- Parameter loading and management services
- Variable substitution system
- Workflow execution lifecycle
- CLI argument processing
- Error handling and retry mechanisms

## Definition of Done
- [ ] Runtime parameters persist throughout entire workflow execution
- [ ] No parameter reversion to defaults after initial loading
- [ ] Single workflow instance per invocation
- [ ] Single log file per workflow execution
- [ ] Single conversation file per workflow execution
- [ ] Agent commands receive correct user-provided values
- [ ] Variable substitution uses provided inputs consistently
- [ ] All acceptance criteria are met
- [ ] Integration tests verify end-to-end parameter flow
- [ ] Load tests confirm no duplicate executions under normal conditions
- [ ] Error scenarios tested to ensure no workflow multiplication
- [ ] Documentation updated with parameter handling behavior

## Task List for Bug Fixes

### Phase 1: Investigation and Root Cause Analysis

#### Task 1.1: Parameter Persistence Investigation
- **File:** `src/workflow_engine/infrastructure/cli/dynamic_parameter_service.py`
- **Scope:** Investigate parameter loading and caching mechanisms
- **Questions:**
  - How are parameters stored between iterations?
  - Is there a caching issue causing parameter reversion?
  - Are parameters being reloaded from YAML instead of CLI?
- **Priority:** Critical
- **Estimated Effort:** Medium (30 minutes)

#### Task 1.2: Variable Substitution Analysis
- **File:** `src/workflow_engine/domain/services/variable_substitution_service.py`
- **Scope:** Analyze variable resolution process
- **Questions:**
  - Where does variable substitution pull parameter values from?
  - Is context being lost between iterations?
  - Are there multiple parameter sources conflicting?
- **Priority:** Critical
- **Estimated Effort:** Medium (30 minutes)

#### Task 1.3: Workflow Lifecycle Investigation
- **File:** `src/workflow_engine/application/use_cases/execute_workflow.py`
- **Scope:** Investigate workflow restart triggers
- **Questions:**
  - What conditions cause workflow restarts?
  - Is error handling spawning new workflow instances?
  - Are there retry mechanisms creating duplicates?
- **Priority:** High
- **Estimated Effort:** High (45 minutes)

#### Task 1.4: CLI Main Entry Point Analysis
- **File:** `src/workflow_engine/main.py`
- **Scope:** Check for multiple invocation patterns
- **Questions:**
  - Is the CLI being called multiple times?
  - Are there async/threading issues?
  - Is error handling causing re-execution?
- **Priority:** High
- **Estimated Effort:** Medium (20 minutes)

### Phase 2: Parameter Ingestion Fixes

#### Task 2.1: Fix Parameter Persistence Across Iterations
- **Scope:** Ensure runtime parameters persist throughout workflow execution
- **Implementation:**
  - Modify parameter loading to cache CLI inputs
  - Prevent parameter reloading from YAML after initial load
  - Add parameter state validation
- **Testing:** Create test with multi-iteration workflow using custom parameters
- **Priority:** Critical
- **Estimated Effort:** High (60 minutes)

#### Task 2.2: Fix Variable Substitution Context
- **Scope:** Ensure variable substitution uses correct parameter source
- **Implementation:**
  - Update variable substitution to prioritize CLI inputs
  - Add parameter source tracking
  - Implement fallback hierarchy (CLI -> defaults)
- **Testing:** Verify variable substitution in agent commands
- **Priority:** Critical
- **Estimated Effort:** Medium (45 minutes)

#### Task 2.3: Add Parameter State Logging
- **Scope:** Improve observability of parameter handling
- **Implementation:**
  - Log parameter sources and values at key points
  - Add parameter state validation checks
  - Create parameter debugging utilities
- **Testing:** Verify logs show parameter flow clearly
- **Priority:** Medium
- **Estimated Effort:** Low (20 minutes)

### Phase 3: Workflow Restart Fixes

#### Task 3.1: Fix Workflow Lifecycle Management
- **Scope:** Prevent unexpected workflow restarts
- **Implementation:**
  - Identify and fix restart triggers
  - Improve error handling to avoid re-execution
  - Add workflow state management
- **Testing:** Single invocation should create single instance
- **Priority:** High
- **Estimated Effort:** High (60 minutes)

#### Task 3.2: Implement Proper Error Recovery
- **Scope:** Handle errors without creating new workflow instances
- **Implementation:**
  - Modify error handlers to continue in same instance
  - Add proper cleanup for failed workflows
  - Implement retry logic within same execution context
- **Testing:** Error scenarios should not spawn multiple workflows
- **Priority:** High
- **Estimated Effort:** Medium (45 minutes)

#### Task 3.3: Add Execution Instance Tracking
- **Scope:** Prevent duplicate workflow executions
- **Implementation:**
  - Add execution ID validation
  - Implement instance locking mechanisms
  - Create execution state persistence
- **Testing:** Concurrent protection and duplicate prevention
- **Priority:** Medium
- **Estimated Effort:** Medium (30 minutes)

### Phase 4: Testing and Validation

#### Task 4.1: Create Integration Tests
- **Scope:** End-to-end testing of parameter flow
- **Tests:**
  - Multi-iteration workflows with custom parameters
  - Error scenarios with parameter persistence
  - Variable substitution validation
- **Priority:** High
- **Estimated Effort:** High (60 minutes)

#### Task 4.2: Create Load Tests
- **Scope:** Validate single execution under various conditions
- **Tests:**
  - Multiple concurrent workflow invocations
  - Long-running workflows
  - Error injection scenarios
- **Priority:** Medium
- **Estimated Effort:** Medium (45 minutes)

#### Task 4.3: Update Documentation
- **Scope:** Document corrected parameter handling behavior
- **Updates:**
  - Parameter persistence guarantees
  - Variable substitution behavior
  - Error handling procedures
- **Priority:** Low
- **Estimated Effort:** Low (15 minutes)

### Phase 5: Monitoring and Prevention

#### Task 5.1: Add Parameter Validation Hooks
- **Scope:** Prevent regression of parameter issues
- **Implementation:**
  - Parameter consistency checks at runtime
  - Automated alerts for parameter reversion
  - Health checks for workflow lifecycle
- **Priority:** Medium
- **Estimated Effort:** Medium (30 minutes)

#### Task 5.2: Create Debugging Tools
- **Scope:** Tools for diagnosing parameter and workflow issues
- **Implementation:**
  - Parameter trace utilities
  - Workflow execution visualizer
  - State dump commands
- **Priority:** Low
- **Estimated Effort:** Medium (45 minutes)

## Total Estimated Effort
**High Priority Tasks:** ~6.5 hours
**All Tasks:** ~8.5 hours

## Implementation Order
1. **Investigation Phase** (Tasks 1.1-1.4): Understand root causes
2. **Critical Fixes** (Tasks 2.1-2.2): Fix parameter persistence
3. **Workflow Fixes** (Tasks 3.1-3.2): Fix restart issues
4. **Testing** (Task 4.1): Validate fixes
5. **Remaining Tasks**: Complete implementation and monitoring

## Related Issues
- US-004: Incremental Conversation Document Generation (resolved)
- Parameter persistence architecture
- Workflow lifecycle management
- CLI input processing reliability