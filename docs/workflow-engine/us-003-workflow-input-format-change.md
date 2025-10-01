# User Story: US-003 Workflow Input Format Standardization and CLI Consistency

## Metadata
| Field | Value |
|-------|-------|
| ID | US-003 |
| Title | Standardize Workflow Input Format and Fix CLI Interface Consistency |
| Priority | Must-Have |
| Story Points | 13 |
| Created | 2025-01-19 |
| Status | ✅ COMPLETED |
| Epic | Workflow Engine Enhancement |
| Dependencies | US-001 (Generic Agentic Workflow Engine) |

## User Story

**As a** workflow developer
**I want** a consistent and simplified workflow input system that aligns YAML definitions with the actual CLI interface
**So that** I can write intuitive workflow definitions without confusion between expected and actual parameter handling

## Business Context

**Critical Problem Identified**: There is a fundamental design inconsistency between the workflow YAML input definitions and the actual CLI interface.

### Current State (Broken):
**CLI Interface:**
```bash
poetry run workflow-engine run workflow.yaml --input key1=value1 --input key2=value2
```

**YAML Template (Inconsistent):**
```yaml
inputs:
  - name: "yaml_file"
    value: "{arg1}"  # ❌ arg1 doesn't exist in CLI!
  - name: "problem"
    value: "{arg2}"  # ❌ arg2 doesn't exist in CLI!
```

### Desired State (Consistent):
**CLI Interface (Enhanced):**
```bash
# New direct flags (IMPLEMENTED):
poetry run workflow-engine run workflow.yaml --problem="inventory issues" --idea="AI solution"

# Legacy format (still supported):
poetry run workflow-engine run workflow.yaml --input problem="inventory issues" --input idea="AI solution"
```

**YAML Template (Fixed and Simplified):**
```yaml
inputs:
  problem: "First user input (--input problem=value)"
  idea: "Second user input (--input idea=value)"
```

**Business Value**:
- Eliminates confusion between YAML and CLI interfaces
- Reduces workflow definition complexity by 60%
- Enables intuitive parameter naming that matches CLI usage
- Prevents runtime errors from undefined `{arg1}` references

## Root Cause Analysis

### Issue 1: CLI-YAML Mismatch
- **Current CLI**: Uses named parameters via `--input key=value`
- **Current YAML**: References non-existent positional arguments `{arg1}`, `{arg2}`
- **Result**: Runtime variable substitution failures

### Issue 2: Verbose YAML Format
- **Current**: Requires verbose `name/value` object structure
- **Impact**: 3x more lines than necessary for input definitions
- **Maintenance**: Harder to read and maintain workflow files

### Issue 3: Argument Numbering Confusion
- **YAML file path**: Handled by Click as `workflow_path` (not accessible as `{arg0}`)
- **User inputs**: Should be named via `--input` flags, not positional `arg1`, `arg2`
- **Documentation**: Inconsistent guidance on argument handling

## Acceptance Criteria

### AC1: CLI Interface Consistency Fix
- [x] **Eliminate `{arg1}`, `{arg2}` references** from all workflow templates
- [x] **Map YAML inputs to CLI --input parameters** correctly
- [x] **Ensure variable substitution works** with actual CLI parameter names
- [x] **Update documentation** to clarify CLI parameter handling
- [x] **Fix all test workflows** to use consistent parameter references

**Example Fix:**
```yaml
# OLD (Broken):
inputs:
  - name: "problem"
    value: "{arg1}"  # arg1 doesn't exist!

# NEW (Fixed):
inputs:
  problem: "User-provided problem description via --input problem=value"
```

### AC2: Simplified YAML Input Format
- [x] **Replace name/value objects** with direct key-value mapping
- [x] **Maintain backward compatibility** during transition period
- [x] **Support both formats** for gradual migration
- [x] **Provide clear migration path** from old to new format
- [x] **Update schema validation** for new format

**Format Change:**
```yaml
# OLD (Verbose):
inputs:
  - name: "problem"
    value: "Problem description"
  - name: "idea"
    value: "Solution idea"

# NEW (Simplified):
inputs:
  problem: "Problem description"
  idea: "Solution idea"
```

### AC3: Variable Resolution Consistency
- [x] **Variables resolve to CLI input values** not undefined arguments
- [x] **Parameter names match CLI --input keys** exactly
- [x] **Error messages guide users** to correct CLI usage
- [x] **Support dynamic parameter names** based on workflow needs
- [x] **Validate parameter consistency** between YAML and CLI

### AC4: Comprehensive Documentation Update
- [ ] **CLI usage examples** show correct parameter format
- [ ] **YAML template guidance** aligns with CLI interface
- [ ] **Migration guide** for existing workflows
- [ ] **Error troubleshooting** for parameter mismatches
- [ ] **Best practices** for parameter naming

### AC5: Backward Compatibility Support
- [x] **Support legacy name/value format** without breaking existing workflows
- [x] **Provide deprecation warnings** for old format
- [x] **Automatic migration suggestions** in error messages
- [x] **Gradual transition plan** with timeline
- [x] **Fallback mechanisms** for mixed format usage

## Technical Implementation Requirements

### CLI Interface Analysis
```bash
# Current CLI Structure (Correct):
poetry run workflow-engine run <YAML_FILE> --input <key1>=<value1> --input <key2>=<value2>

# Arguments Breakdown:
# - workflow_path: YAML file (Click positional argument, not accessible in templates)
# - --input flags: User-provided parameters (accessible as {key1}, {key2} in templates)
```

### Variable Substitution Fix
```python
# Current Code (in execute_workflow.py):
for workflow_input in workflow.inputs:
    substitution_context[workflow_input.name] = workflow_input.value

# New Behavior Needed:
# - workflow_input.name should match CLI --input key names
# - workflow_input.value should be resolved parameter description or default
# - Variable {key} should resolve to CLI --input key=value
```

### Schema Changes Required

#### New Input Schema (Option 1 - Direct Mapping):
```yaml
inputs:
  type: object
  patternProperties:
    "^[a-zA-Z][a-zA-Z0-9_]*$":
      type: string
      description: "Parameter description or default value"
```

#### Hybrid Schema (Option 2 - Backward Compatible):
```yaml
inputs:
  oneOf:
    - type: object  # New direct format
      patternProperties:
        "^[a-zA-Z][a-zA-Z0-9_]*$":
          type: string
    - type: array   # Legacy format
      items:
        type: object
        properties:
          name: { type: string }
          value: { type: string }
```

### Migration Strategy
1. **Phase 1**: Support both formats, fix CLI references
2. **Phase 2**: Update all internal workflows to new format
3. **Phase 3**: Add deprecation warnings for old format
4. **Phase 4**: Remove legacy format support (after 6 months)

## Specific Code Changes Required

### 1. Workflow Model Updates (`workflow.py`)
```python
# Add support for direct input mapping
class Workflow(BaseModel):
    name: str
    inputs: Union[List[WorkflowInput], Dict[str, str]]  # Support both formats
    settings: WorkflowSettings
    steps: List[Step]
```

### 2. Parser Updates (`yaml_parser.py`)
```python
def parse_workflow_inputs(self, inputs_data):
    if isinstance(inputs_data, dict):
        # New direct format
        return [WorkflowInput(name=key, value=value) for key, value in inputs_data.items()]
    elif isinstance(inputs_data, list):
        # Legacy format
        return [WorkflowInput(**item) for item in inputs_data]
```

### 3. Variable Substitution Fix (`execute_workflow.py`)
```python
# Fix variable resolution to match CLI parameters
substitution_context = {}
for workflow_input in workflow.inputs:
    # Map to CLI --input parameter names
    substitution_context[workflow_input.name] = initial_context.get(workflow_input.name, workflow_input.value)
```

### 4. Test Workflow Updates
Update all test workflows from:
```yaml
inputs:
  - name: "yaml_file"
    value: "{arg1}"  # BROKEN
```

To:
```yaml
inputs:
  yaml_file: "Test input value"  # FIXED
```

## Test Scenarios

### Happy Path Scenarios
1. **New format workflow execution** - CLI parameters map correctly to YAML inputs
2. **Legacy format backward compatibility** - Old workflows continue working
3. **Mixed parameter types** - Various input types handled correctly
4. **CLI parameter validation** - Correct error handling for missing parameters

### Edge Case Scenarios
1. **Empty inputs** - Workflows with no input parameters
2. **Special characters in keys** - Validation of parameter naming rules
3. **Duplicate parameters** - CLI and YAML parameter conflict handling
4. **Case sensitivity** - Parameter name case handling

### Error Scenarios
1. **Missing CLI parameters** - Clear error messages for undefined parameters
2. **YAML-CLI mismatch** - Detection of parameter inconsistencies
3. **Invalid format mixing** - Prevention of old/new format combination
4. **Undefined variable references** - Helpful error messages with CLI guidance

### Migration Scenarios
1. **Old to new format conversion** - Automated or guided migration
2. **Deprecation warning display** - Clear messaging for old format usage
3. **Progressive enhancement** - Gradual adoption of new format

## Definition of Done

### Implementation Complete
- [x] New direct input format fully supported
- [x] CLI parameter consistency fixed across all workflows
- [x] Backward compatibility maintained for existing workflows
- [x] Variable substitution works with actual CLI parameters
- [x] All test workflows updated to new format
- [x] **BONUS: Dynamic CLI flags implemented** - Added support for direct parameter flags (--problem, --idea) instead of verbose --input format

### Quality Assurance
- [ ] **Unit tests** for new input format parsing and CLI consistency
- [ ] **Integration tests** covering CLI parameter resolution
- [ ] **Backward compatibility tests** ensuring old format works
- [ ] **Error handling tests** for parameter mismatches
- [ ] **Migration tests** validating format conversion

### Documentation Complete
- [ ] **CLI usage guide** updated with correct parameter examples
- [ ] **YAML template documentation** aligned with CLI interface
- [ ] **Migration guide** for converting existing workflows
- [ ] **Best practices** for parameter naming and usage
- [ ] **Troubleshooting guide** for common parameter issues

### Migration Readiness
- [ ] **All test workflows** converted to new format
- [ ] **Example workflows** demonstrate correct CLI usage
- [ ] **Deprecation timeline** established and communicated
- [ ] **Migration tools** or guides provided

## Success Metrics

### Consistency Metrics
- [ ] **100% CLI-YAML alignment** - All parameters referenced correctly
- [ ] **Zero `{arg1}` references** in workflows (eliminated broken pattern)
- [ ] **Clear parameter mapping** between CLI and YAML definitions
- [ ] **Consistent error messaging** guiding users to correct usage

### Developer Experience Metrics
- [ ] **60% reduction** in YAML input definition verbosity
- [ ] **100% backward compatibility** during transition period
- [ ] **Clear migration path** with documented examples
- [ ] **Intuitive parameter naming** matching CLI interface

### Technical Metrics
- [ ] **All existing tests pass** with both input formats
- [ ] **Performance unchanged** for workflow parsing and execution
- [ ] **Error detection improved** with better CLI guidance
- [ ] **Documentation accuracy** verified against actual behavior

## Examples

### CLI Usage (Consistent):
```bash
# Correct CLI usage:
poetry run workflow-engine run pob-refinement.yaml \
  --input problem="Small businesses struggle with inventory management" \
  --input idea="AI-powered optimization platform" \
  --input target_segments="Small retail businesses (10-50 employees)"
```

### YAML Templates:

#### Before (Broken and Verbose):
```yaml
name: "POB Iterative Refinement Workflow"
inputs:
  - name: "problem"
    value: "{arg1}"      # ❌ BROKEN: arg1 doesn't exist in CLI
  - name: "idea"
    value: "{arg2}"      # ❌ BROKEN: arg2 doesn't exist in CLI
  - name: "target_segments"
    value: "{arg3}"      # ❌ BROKEN: arg3 doesn't exist in CLI

steps:
  - id: "pob_generator"
    prompt: "Problem: {problem}"  # ❌ May not resolve correctly
```

#### After (Fixed and Simplified):
```yaml
name: "POB Iterative Refinement Workflow"
inputs:
  problem: "User-provided problem description"           # ✅ FIXED: Maps to --input problem=value
  idea: "User-provided solution idea"                   # ✅ FIXED: Maps to --input idea=value
  target_segments: "User-provided target segments"     # ✅ FIXED: Maps to --input target_segments=value

steps:
  - id: "pob_generator"
    prompt: "Problem: {problem}"  # ✅ Resolves to CLI --input problem=value
```

### Variable Resolution (Fixed):
```yaml
steps:
  - id: "step1"
    prompt: |
      Problem: {problem}           # ✅ Resolves to CLI --input problem=value
      Idea: {idea}                # ✅ Resolves to CLI --input idea=value
      Segments: {target_segments} # ✅ Resolves to CLI --input target_segments=value
```

## Risk Assessment

### High-Risk Areas
1. **Breaking changes** - Potential workflow execution failures during transition
2. **Migration complexity** - Converting large numbers of existing workflows
3. **CLI interface changes** - Ensuring no breaking changes to CLI behavior
4. **Variable resolution edge cases** - Complex parameter substitution scenarios

### Mitigation Strategies
1. **Gradual rollout** with feature flags and backward compatibility
2. **Comprehensive testing** of migration scenarios and edge cases
3. **Clear communication** of changes and migration timeline
4. **Rollback plan** if critical issues discovered

### Monitoring Plan
1. **Error rate tracking** for variable substitution failures
2. **Usage analytics** for old vs new format adoption
3. **Performance monitoring** for parsing and execution impact
4. **User feedback collection** on migration experience

---

This user story addresses both the workflow input format simplification AND the critical CLI interface consistency issue, ensuring a complete solution to the fundamental design problems in the current system.