# STRATEGY Guide

## Purpose
The STRATEGY guide transforms market research insights into focused MVP iteration plans for rapid prototype development. This guide creates MVP artifacts that take user-defined scope and validate against market research findings, enabling direct progression from market intelligence to prototype development.

**COMPLIANCE REQUIREMENT**: This guide must be strictly followed. Non-compliance will result in failed execution and invalid MVP artifacts.

## Inputs

### Required Parameters
- **market-research**: Reference to finalized Market Research Report
- **action**: Must be "mvp" (only supported action)
- **mvp-goal**: User-defined goal synthesized into 3-word kebab-case phrase
- **in-scope**: Comma-separated list or multiline string defining what's included in MVP
- **out-of-scope**: Comma-separated list or multiline string defining what's explicitly excluded

### Process Syntax
```bash
# MVP Action (only supported action)
strategy --market-research="<mr_path>" --action="mvp" --mvp-goal="<goal>" --in-scope="<scope_items>" --out-of-scope="<excluded_items>"

# Example
strategy --market-research="docs/globaldex/research/market-research-globaldex.md" --action="mvp" --mvp-goal="technical-swap-validation" --in-scope="wallet connection,token selection,swap execution,transaction status" --out-of-scope="advanced analytics,mobile app,API access,institutional features"

# Help
strategy --help
```

### Help Parameter
When `strategy --help` is executed, display the following guidance:

```
STRATEGY Guide - Create MVP Iteration Plans

USAGE:
  strategy --market-research="<mr_path>" --action="mvp" --mvp-goal="<goal>" --in-scope="<scope_items>" --out-of-scope="<excluded_items>"

REQUIRED PARAMETERS:
  --market-research Path to finalized Market Research Report (MR)
                    Must reference existing MR with "Final" or "Enhanced Final" status
                    Example: "docs/globaldex/research/market-research-globaldex.md"

  --action          Must be "mvp" (only supported action)
                    mvp: Create MVP iteration plan from market research insights

  --mvp-goal        User-defined MVP goal (3-word kebab-case phrase)
                    Synthesized from user's primary objective
                    Example: "technical-swap-validation", "market-adoption-test"

  --in-scope        Comma-separated list defining MVP functionality to include
                    Core features, technical requirements, user experience elements
                    Example: "wallet connection,token selection,swap execution,transaction status"

  --out-of-scope    Comma-separated list defining what's explicitly excluded
                    Advanced features, future functionality, deferred capabilities
                    Example: "advanced analytics,mobile app,API access,institutional features"

NOTES:
  • MVP iteration number is automatically derived by scanning existing MVPs
  • First MVP starts at mvp1, subsequent MVPs auto-increment
  • Creates folder structure: docs/{product}/execution/mvp{auto-iteration}-{goal}/
  • STRATEGY creates complete MVP document ready for PLAN command processing
  • In-scope and out-of-scope inputs are processed into structured MVP sections
  • Market research provides validation framework and success criteria
  • Generated MVP is immediately ready for epic breakdown via PLAN command

OUTPUTS:
  mvp: MVP plan at docs/{product}/execution/mvp{auto-iteration}-{goal}/mvp{auto-iteration}-{goal}.md

For detailed specifications, see: product-development/guides/strategy.md
```

## Action Specifications

### Action: MVP
**Purpose**: Transform market research insights into focused MVP iteration plan with user-defined scope and market validation framework

**Prerequisites**:
- Market Research document with "Final" or "Enhanced Final" status
- User-defined MVP goal phrase (for synthesis into kebab-case)
- User-defined in-scope functionality and requirements
- User-defined out-of-scope exclusions and limitations

**Process Flow**:
1. **Input Validation**: Verify market research document exists and has proper status
2. **Iteration Auto-Derivation**: Scan existing MVP folders and auto-increment iteration number
3. **Goal Synthesis**: Process user-defined goal into 3-word kebab-case phrase
4. **Scope Processing**: Parse in-scope and out-of-scope inputs into structured MVP sections
5. **MVP Creation**: Generate complete MVP document with parsed scope and market validation framework
6. **Epic Framework Generation**: Create epic themes based on parsed in-scope functionality
7. **Folder Structure Creation**: Create organized folder structure for epic and story breakdown
8. **Finalization**: Complete MVP ready for immediate PLAN command processing

**Output**: MVP iteration document and folder structure at `docs/{product}/execution/mvp{auto-iteration}-{goal}/`

## Control Gates

### Gate 1: Input Validation
**Purpose**: Ensure market research quality and readiness before MVP creation

**Validation Checks**:
- Market Research document exists and has "Final" or "Enhanced Final" status
- Market research contains comprehensive user validation and competitive analysis
- Market research includes validated user behavior patterns and success metrics
- Product name successfully extracted for folder organization

**Blocking Conditions**:
- Market Research document not found or status not "Final"/"Enhanced Final"
- Missing market validation data or competitive intelligence
- Insufficient user behavior insights for MVP validation framework
- Unable to extract product name for folder organization

**Resolution**: Complete market research or enhance market validation content

### Gate 2: Iteration Auto-Derivation
**Purpose**: Automatically determine MVP iteration number to prevent conflicts

**Process**:
1. **Directory Scan**: Scan `docs/{product}/execution/` for existing MVP folders
2. **Number Extraction**: Extract iteration numbers from folder names (`mvp1`, `mvp2`, etc.)
3. **Maximum Detection**: Find highest existing iteration number
4. **Increment**: Add 1 to maximum for new MVP iteration
5. **Default Handling**: Start with `mvp1` if no existing MVPs found

**Success Criteria**: Valid iteration number determined without conflicts

### Gate 3: Goal Synthesis
**Purpose**: Convert user-defined goal into standardized 3-word kebab-case format

**Validation Checks**:
- User goal input is meaningful and descriptive
- Goal can be synthesized into 3 relevant words
- Synthesized goal follows kebab-case naming convention
- Goal accurately represents MVP validation purpose

**Blocking Conditions**:
- User goal input too vague or generic
- Cannot synthesize meaningful 3-word phrase
- Goal doesn't reflect validation objectives
- Naming convention violations

**Resolution**: Request clarified goal input or provide synthesis guidance

### Gate 4: Scope Processing
**Purpose**: Parse and structure user-defined in-scope and out-of-scope inputs into MVP sections

**Process**:
1. **Input Parsing**: Parse comma-separated in-scope and out-of-scope strings
2. **Categorization**: Organize scope items into functional areas (core functionality, technical requirements, UX requirements)
3. **Validation**: Ensure scope items are specific and actionable
4. **Epic Mapping**: Map in-scope functionality to potential epic themes
5. **Exclusion Clarity**: Structure out-of-scope items for clear boundaries

**Validation Checks**:
- In-scope items are specific and implementable
- Out-of-scope exclusions are clearly defined
- No conflicts between in-scope and out-of-scope items
- Scope items can be mapped to epic themes
- Sufficient detail for epic breakdown

**Blocking Conditions**:
- Vague or non-specific scope items
- Conflicting in-scope and out-of-scope definitions
- Insufficient scope detail for MVP planning
- Scope items cannot be organized into epic themes

**Resolution**: Request clarified scope definitions or provide scope refinement guidance

**Success Criteria**: Structured scope sections ready for MVP document integration

### Gate 5: MVP Document Creation
**Purpose**: Generate comprehensive MVP artifact with user scope and market validation

**Process**:
1. **Template Application**: Apply MVP iteration template structure
2. **Market Research Integration**: Extract validation framework from market research
3. **Scope Integration**: Populate Goal, In-Scope, Out-of-Scope sections with parsed user inputs
4. **Epic Framework Creation**: Generate epic themes based on in-scope functionality
5. **Success Criteria Definition**: Create market-based success and failure criteria

**Success Criteria**: Complete MVP document populated with user scope and ready for PLAN command

### Gate 6: Folder Structure Creation
**Purpose**: Create organized folder structure for epic and user story development

**Folder Structure**:
```
docs/{product}/execution/mvp{auto-iteration}-{goal}/
├── mvp{auto-iteration}-{goal}.md (main MVP document)
├── epics/
│   └── (ready for epic breakdown files)
└── user-stories/
    └── (ready for user story files)
```

**Success Criteria**: Folder structure created and MVP document positioned correctly

### Gate 7: Finalization
**Purpose**: Complete MVP creation and prepare for PLAN command

**Process**:
1. **Status Update**: Set MVP document status to "Final" for PLAN command processing
2. **Metadata Completion**: Populate all required metadata fields with user inputs
3. **Integration Preparation**: Complete MVP document ready for immediate PLAN command execution
4. **Validation Confirmation**: Verify all user scope inputs properly integrated

**Success Criteria**: Complete MVP artifact ready for immediate PLAN command execution

## Agent Integration

### Agent Selection
- **Primary Agent**: `product-manager`
- **Model**: Default configuration as specified in agent settings
- **Fallback**: Manual template completion if agent unavailable

### Agent Context
```yaml
agent_context:
  task: "Create MVP Iteration Plan"
  inputs:
    market_research: "{{validated_mr_path}}"
    mvp_goal: "{{synthesized_goal}}"
    auto_iteration: "{{derived_iteration_number}}"
    in_scope: "{{parsed_in_scope_items}}"
    out_of_scope: "{{parsed_out_of_scope_items}}"
  requirements:
    - "Follow MVP iteration template (mvp-iteration.md)"
    - "Transform market research insights into validation framework"
    - "Populate Goal, In-Scope, Out-of-Scope sections with provided user inputs"
    - "Generate epic themes based on in-scope functionality"
    - "Create market-based success criteria and risk assessment"
    - "Generate complete MVP document ready for PLAN command execution"
  output_format: "Complete MVP artifact with populated user scope ready for PLAN processing"
```

### Agent Execution
1. **Task Assignment**: Create MVP iteration plan based on market research and user scope
2. **Context Provision**: Market research insights, auto-derived iteration, and parsed scope inputs
3. **Template Application**: Follow MVP iteration template structure with scope integration
4. **Validation Framework**: Create market research validation criteria
5. **Epic Generation**: Create epic themes based on in-scope functionality
6. **Document Completion**: Generate complete MVP ready for PLAN command

### Conditional Agent Usage
- **Primary Option**: If product-manager agent available, delegate MVP planning with scope inputs
- **Fallback Option**: Assume product-manager persona as defined in personas/product-manager.md
- **Market Focus**: Leverage market research insights for validation framework
- **Scope-Driven**: Generate MVP based on parsed user scope inputs and epic themes

## Integration with PLAN Command

### MVP → PLAN Workflow
1. **MVP Creation**: STRATEGY command creates complete MVP with user scope and market validation framework
2. **Epic Processing**: PLAN command processes generated MVP epic themes into detailed user stories
3. **Story Development**: Detailed user story creation with acceptance criteria
4. **Sprint Planning**: User story prioritization and development roadmap

### PLAN Command Preparation
- **Epic Themes**: Structured for Business Analyst breakdown
- **User Stories**: Framework ready for detailed story creation
- **Acceptance Criteria**: Success criteria inform story acceptance
- **Prioritization**: Market validation priorities guide story importance

## Error Handling & Recovery

### Common Error Scenarios
1. **Missing Market Research**: Document not found or wrong status
2. **Invalid Goal Input**: Goal cannot be synthesized into proper format
3. **Folder Conflicts**: Existing folder structure conflicts
4. **Agent Execution Failures**: Technical issues during MVP generation

### Recovery Procedures
1. **Market Research Resolution**: Guide user to complete market research
2. **Goal Clarification**: Request improved goal definition from user
3. **Conflict Resolution**: Handle existing folder structure appropriately
4. **Technical Recovery**: Retry agent execution with enhanced context

### Quality Assurance
- **Template Compliance**: Validate MVP follows established template
- **Market Integration**: Ensure market research insights properly incorporated
- **User Readiness**: Structure ready for user input completion
- **PLAN Preparation**: Epic framework ready for detailed breakdown

---

This STRATEGY command provides streamlined MVP iteration planning that transforms market research insights into focused prototype development plans with clear user scope definition and market validation frameworks.