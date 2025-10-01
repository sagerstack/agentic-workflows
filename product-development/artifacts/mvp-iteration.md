# MVP Iteration Artifact

## Purpose & Overview

The MVP Iteration artifact defines specific MVP iteration strategies, success criteria, and epic themes for Business Analyst breakdown. Each MVP iteration serves as a focused validation experiment that advances product development through direct market feedback. The MVP artifact takes user-defined scope and validates against market research insights.

### Key Objectives
- **MVP Strategy**: Define specific MVP iteration objectives and validation goals
- **Epic Themes**: Provide structured epic themes for Business Analyst decomposition into user stories
- **Success Framework**: Establish clear success criteria and measurement approach
- **Learning Plan**: Define what the MVP will validate and how learning will be captured
- **Market Validation**: Test market research assumptions through focused prototype development

### Integration Points
- **Input from**: Market Research Report and user-defined scope requirements
- **Created by**: STRATEGY command (action=mvp) with product-manager persona
- **Feeds into**: PLAN command for epic and user story generation
- **Structure Creation**: Creates MVP folder structure for epic and story organization

## MVP Iteration Template Structure

```markdown
# MVP{auto-iteration}: {goal}

## Metadata
| Field | Value |
|-------|-------|
| ID | MVP-{auto-iteration} |
| Title | {goal} |
| Product Name | [single-word-product-name] |
| Market Research Reference | MR-### |
| Created | YYYY-MM-DD HH:mm:ss |
| Status | Draft / Final |
| Status History | [Date: Status - Reason for change] |
| Auto-Derived Iteration | {auto-iteration} (automatically determined) |

## Goal (User Input)
**Primary Objective**: [User defines the main goal and purpose of this MVP]
**Target Outcome**: [User specifies what success looks like]
**Validation Purpose**: [What assumptions or hypotheses this MVP will test]

## In Scope (User Input)
**Core Functionality**:
- [User defines specific features to include]
- [User specifies technical requirements]
- [User sets functional boundaries]

**Technical Requirements**:
- [User defines architecture/technology constraints]
- [User specifies performance requirements]
- [User sets integration requirements]

**User Experience Requirements**:
- [User defines UX scope and expectations]
- [User specifies interface requirements]
- [User sets accessibility/usability standards]

## Out of Scope (User Input)
**Explicitly Excluded**:
- [User clearly defines what won't be built]
- [User specifies deferred features]
- [User excludes advanced functionality]

**Future Considerations**:
- [Features considered for future MVPs]
- [Technical debt acceptable in this MVP]
- [Known limitations and workarounds]

## Epics

### Epic Breakdown Overview
| Epic Name | User Value | Priority | Complexity | Dependencies |
|-----------|------------|----------|------------|--------------|
| [Epic 1] | [Value description] | Must-have | High/Med/Low | [Dependencies] |
| [Epic 2] | [Value description] | Should-have | High/Med/Low | [Dependencies] |
| [Epic 3] | [Value description] | Could-have | High/Med/Low | [Dependencies] |

### Epic Detailed Breakdown

#### Epic 1: [Epic Name]
**Epic Description**: [What this epic delivers to users]
**User Value**: [Why users need this functionality]
**Scope Boundaries**: [What's included/excluded in this epic]
**Priority**: [Must-have / Should-have / Could-have]
**Complexity Estimate**: [High / Medium / Low]

**Epic Breakdown Guidance for Business Analyst**:
- [Key functional areas to address in user stories]
- [User interaction patterns to consider]
- [Edge cases and error scenarios to cover]
- [Integration points with other epics]

**Epic Success Criteria**:
- [Epic-level acceptance criteria]
- [User outcome expectations]
- [Technical validation requirements]

#### Epic 2: [Epic Name]
**Epic Description**: [What this epic delivers to users]
**User Value**: [Why users need this functionality]
**Scope Boundaries**: [What's included/excluded in this epic]
**Priority**: [Must-have / Should-have / Could-have]
**Complexity Estimate**: [High / Medium / Low]

**Epic Breakdown Guidance for Business Analyst**:
- [Key functional areas to address in user stories]
- [User interaction patterns to consider]
- [Edge cases and error scenarios to cover]
- [Integration points with other epics]

**Epic Success Criteria**:
- [Epic-level acceptance criteria]
- [User outcome expectations]
- [Technical validation requirements]

#### Epic 3: [Epic Name]
**Epic Description**: [What this epic delivers to users]
**User Value**: [Why users need this functionality]
**Scope Boundaries**: [What's included/excluded in this epic]
**Priority**: [Must-have / Should-have / Could-have]
**Complexity Estimate**: [High / Medium / Low]

**Epic Breakdown Guidance for Business Analyst**:
- [Key functional areas to address in user stories]
- [User interaction patterns to consider]
- [Edge cases and error scenarios to cover]
- [Integration points with other epics]

**Epic Success Criteria**:
- [Epic-level acceptance criteria]
- [User outcome expectations]
- [Technical validation requirements]

## Success Criteria

### Primary Success Metrics
- [Key measurable outcomes that define MVP success]
- [User behavior metrics to track]
- [Technical performance benchmarks]
- [Business validation criteria]

### Secondary Success Metrics
- [Additional metrics that indicate positive progress]
- [Quality indicators and user satisfaction measures]
- [Learning and validation outcomes]

### Failure Criteria
- [Conditions that would indicate MVP failure]
- [Minimum thresholds for continuation]
- [Red flags that require pivot or stop]

## Market Research Validation Framework

### Market Gap Analysis
- **Primary Market Gap**: [Which specific gap from market research this MVP addresses]
- **User Pain Point**: [Specific user problem being solved from market research]
- **Competitive Advantage**: [How MVP differentiates based on competitive analysis]
- **Market Timing**: [Why now is the right time based on market conditions]

### User Behavior Validation
- **Expected User Behavior**: [Patterns predicted by market research]
- **Usage Metrics**: [How users should interact with MVP based on research]
- **Adoption Timeline**: [Expected user adoption curve from market insights]
- **Behavior Benchmarks**: [Success thresholds based on market research]

### Market Opportunity Validation
- **Market Size Validation**: [Metrics to confirm addressable market assumptions]
- **Pricing Validation**: [User willingness to pay based on market research]
- **Segment Validation**: [Confirm target user segments from market research]
- **Geographic Validation**: [Market expansion opportunities to test]

### Competitive Performance Framework
- **Performance Benchmarks**: [How MVP should perform vs current solutions]
- **Feature Differentiation**: [Unique value props to validate from competitive analysis]
- **User Switching Validation**: [Testing user migration from competitors]
- **Market Response Monitoring**: [Tracking competitive responses]

### Risk Assessment
- **Market Risks**: [Risks identified in market research and mitigation]
- **Adoption Barriers**: [User adoption challenges and testing approach]
- **Competitive Response**: [Expected competitor reactions and monitoring]
- **Technical Risks**: [Market-related technical challenges to validate]

### Validation Hypotheses
**Market Research Predictions**:
- [What market research suggests should happen]
- [Key assumptions about user behavior]
- [Expected market response and adoption]

**MVP Test Results Framework**:
- [How to measure actual outcomes vs predictions]
- [Success criteria for market validation]
- [Learning objectives and data collection]

**Learning Objectives**:
- [Key market insights MVP should provide]
- [Assumptions to validate or invalidate]
- [Market intelligence to gather for next iteration]

## Open Questions for MVP

### Technical Questions
- [Unresolved technical decisions that need answers during MVP]
- [Architecture choices that need validation]
- [Integration challenges that need exploration]

### User Experience Questions
- [UX assumptions that need user testing]
- [Interface decisions that need validation]
- [User workflow questions to resolve]

### Market Questions
- [Market assumptions that need validation]
- [User behavior questions to answer]
- [Competitive response questions to monitor]

### Business Model Questions
- [Pricing and monetization questions to test]
- [Value proposition questions to validate]
- [Go-to-market questions to resolve]

### Resource Questions
- [Team capability questions to address]
- [Timeline assumptions to validate]
- [Budget and resource questions to resolve]

## Next Steps
- [Immediate actions required to start MVP development]
- [Key decisions needed before proceeding]
- [Resource allocation and team assignments]

## Change Log
**Note**: Date format must include timestamp (YYYY-MM-DD HH:mm:ss) to match metadata Created field format

| Date | Author | Summary | Sections Affected | Reason |
|------|--------|---------|------------------|--------|
| YYYY-MM-DD HH:mm:ss | [Author] | [Change summary] | [Affected sections] | [Reason for change] |
```

## Integration with Workflow Commands

### STRATEGY Command Usage
```bash
# Create MVP iteration (iteration auto-derived)
strategy --pob="<pob_path>" --market-research="<mr_path>" --action="mvp" --mvp-goal="technical-swap-validation"
```

**Automatic Iteration Derivation**:
- **Logic**: Scans `docs/{product-name}/execution/` directory for existing MVP folders
- **Auto-increment**: Finds highest existing MVP number and increments by 1
- **First MVP**: If no MVPs exist, starts with `mvp1`
- **Conflict Prevention**: Cannot accidentally overwrite existing MVPs

**Goal Parameter**: The `--mvp-goal` parameter should be a 3-word kebab-case phrase synthesized from the user's primary objective input.

### Folder Structure Creation
```
docs/{product-name}/execution/mvp{iteration}-{goal}/
├── mvp{iteration}-{goal}.md (main MVP document)
├── epics/
│   ├── epic-{name}-breakdown.md
│   └── ...
└── user-stories/
    ├── epic-{name}-stories.md
    └── ...
```

**Automatic Folder Creation Examples**:
- **First MVP**: `docs/globaldex/execution/mvp1-technical-swap-validation/`
- **Second MVP**: `docs/globaldex/execution/mvp2-market-adoption-test/`
- **Third MVP**: `docs/globaldex/execution/mvp3-revenue-processing-validation/`

**Goal Synthesis**: The MVP goal is synthesized from user input into a 3-word kebab-case phrase that captures the core purpose.

**Goal Examples**:
- User Input: "Build a basic crypto token swap interface for technical validation" → Goal: `technical-swap-validation`
- User Input: "Create user onboarding flow to test market adoption" → Goal: `market-adoption-test`
- User Input: "Develop payment processing system for revenue validation" → Goal: `revenue-processing-validation`

**Auto-Derivation Logic**:
1. Scan `docs/{product-name}/execution/` for existing `mvp*` folders
2. Extract iteration numbers: `mvp1`, `mvp2`, `mvp3` → [1, 2, 3]
3. Find maximum iteration number: `max([1, 2, 3]) = 3`
4. Increment for new MVP: `3 + 1 = 4`
5. Create: `docs/{product-name}/execution/mvp4-{goal}/`

### PLAN Command Integration
The MVP artifact feeds directly into the PLAN command for:
- Epic breakdown into detailed user stories
- Story point estimation and prioritization
- Sprint planning and development roadmap
- Acceptance criteria definition

## Quality Standards

### MVP Definition Validation
- Clear user-defined goal and scope boundaries
- Specific success and failure criteria
- Market research validation framework
- Epic themes ready for story breakdown
- Open questions documented for resolution

### Market Research Integration
- All market research assumptions explicitly tested
- Validation framework tied to research findings
- Competitive benchmarks clearly defined
- User behavior predictions measurable
- Risk assessment comprehensive and actionable

### Epic Quality Requirements
- Each epic delivers clear user value
- Epic scope boundaries well-defined
- Business Analyst breakdown guidance specific
- Success criteria measurable and testable
- Dependencies and complexity assessed

---

*This MVP Iteration artifact provides the foundation for focused prototype development with clear market validation criteria and epic themes ready for detailed user story breakdown.*