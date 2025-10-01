## Purpose
- Define a simple, consistent set of product artifacts aligned with the workflow.
- Minimize overhead; focus on MVP1 and iterative cycles using the same core artifacts.
- Ensure clear traceability: OKR → PRD → Epics → Stories.

## Instructions
- Naming
  - kebab-case for files and folders.
  - No version suffixes in any folder or file names.
- IDs
  - POB-###, OKR-###, PRD-###, EPIC-###, STR-###.
- Status
  - Draft → In Progress → Review → Final; Blocked allowed from any state.
  - Each change: timestamp + reason; maintain status history in Metadata.
- Storage (hierarchical layout with MVP iteration organization)
```
discovery/
  pob-{product-name}.md
  # e.g., discovery/pob-inventoryai.md
strategy/
  okr-{product-name}.md
  market-research-{product-name}.md
  # e.g., strategy/okr-inventoryai.md
  # e.g., strategy/market-research-inventoryai.md
requirements/
  prd-{product-name}.md
  mvp{iteration}-{mvp-name}/
    mvp{iteration}-{mvp-name}.md
    epic-{id}-{epic-name}/
      epic-{id}-{epic-name}.md
      str-{id}-{story-name}/
        str-{id}-{story-name}.md
        implementation-plan.md
  # e.g., requirements/prd-inventoryai.md
  # e.g., requirements/mvp1-technical-validation/mvp1-technical-validation.md
  # e.g., requirements/mvp1-technical-validation/epic-001-authentication/epic-001-authentication.md
  # e.g., requirements/mvp1-technical-validation/epic-001-authentication/str-001-user-registration/str-001-user-registration.md
  # e.g., requirements/mvp1-technical-validation/epic-001-authentication/str-001-user-registration/implementation-plan.md
```  

## Artifacts
| Artifact Type                | Purpose                                                                                      |
|------------------------------|----------------------------------------------------------------------------------------------|
| Problem–Opportunity Brief (POB) | Frame the problem and opportunity; initial validation of product idea and hypothesis.         |
| Market Research Report (MR)     | Analyze market, segments, competition, and pricing; inform OKRs and PRD.                     |
| Strategic OKRs (OKR)            | Define strategic objectives and measurable key results; provide product direction and focus.  |
| Product Requirements Document (PRD) | Capture product vision and high-level requirements; strategic foundation for MVP planning. |
| MVP Iteration (MVP)             | Define specific MVP iteration strategy, epic themes, and success criteria for validation.     |
| Epic (EPIC)                     | Define outcome-focused capabilities; group related user stories and dependencies.             |
| User Story (STR)                | Specify implementable user value slices with acceptance criteria and complexity.              |
| Implementation Plan (IMPL)      | Technical implementation guidance and development tasks for individual user stories.          |

## Product Artifact Workflow

The following workflow describes how each artifact is created, refined, and how it triggers the next artifact in the product lifecycle. Each artifact progresses through the states: **Draft → In Progress → Review → Final** (with **Blocked** allowed at any stage). Status changes are tracked in the artifact's metadata.

### 1. Problem–Opportunity Brief (POB)
- **Draft:** A POB is drafted to frame the problem, opportunity, and initial hypothesis.
- **In Progress:** Stakeholders review, add context, and validate assumptions.
- **Review:** The POB is circulated for feedback and validation (e.g., customer interviews, data review).
- **Final:** Once validated, the POB is marked Final.  
  **→ Triggers:** Initiates Market Research (MR) and/or Strategic OKR (OKR) creation.

### 2. Market Research Report (MR)
- **Draft:** An MR is drafted based on the POB, focusing on market, competition, and pricing.
- **In Progress:** The team collaborates to fill gaps, validate findings, and refine insights.
- **Review:** The MR is reviewed for completeness and accuracy.
- **Final:** The finalized MR informs OKR and PRD.  
  **→ Triggers:** Informs and supports the creation of OKRs and PRD.

### 3. Strategic OKRs (OKR)
- **Draft:** OKRs are drafted aligned with validated POB and MR findings.
- **In Progress:** Objectives and key results are iterated on to ensure alignment with business goals.
- **Review:** OKRs are reviewed and approved.
- **Final:** OKRs are finalized and published.  
  **→ Triggers:** Initiates Product Requirements Document (PRD) creation.

### 4. Product Requirements Document (PRD)
- **Draft:** The PRD is drafted, capturing product vision, high-level requirements, and strategic framework.
- **In Progress:** Requirements are refined, epic themes clarified, and strategic alignment validated.
- **Review:** The PRD is reviewed for alignment with OKRs, feasibility, and stakeholder buy-in.
- **Final:** The PRD is finalized and serves as strategic foundation for MVP planning.
  **→ Triggers:** Creation of MVP iterations based on PRD strategic framework.

### 5. MVP Iteration (MVP)
- **Draft:** MVP iteration is planned with specific objectives, epic themes, and success criteria.
- **In Progress:** MVP scope is refined, epic themes detailed, and validation approach defined.
- **Review:** MVP is reviewed for strategic alignment, feasibility, and learning objectives.
- **Final:** Finalized MVP creates folder structure and is ready for epic breakdown.
  **→ Triggers:** Creation of Epics (EPIC) from MVP epic themes via PLAN command.

### 6. Epic (EPIC)
- **Draft:** Epics are created from MVP epic themes, focusing on strategic objectives and user value.
- **In Progress:** Epic scope is refined, outcomes defined, and dependencies identified.
- **Review:** Epics are reviewed for completeness and alignment with MVP and OKRs.
- **Final:** Finalized Epics are ready for user story breakdown.
  **→ Triggers:** Creation of User Stories (STR) under each Epic via PLAN command.

### 7. User Story (STR)
- **Draft:** User stories are written for each Epic, focusing on user value and acceptance criteria.
- **In Progress:** Stories are refined, complexity estimated, and requirements clarified.
- **Review:** Stories are reviewed for clarity, testability, and alignment with Epic and MVP.
- **Final:** Finalized stories are ready for implementation planning.
  **→ Triggers:** Creation of Implementation Plans (IMPL) via SOLUTION command.

### 8. Implementation Plan (IMPL)
- **Draft:** Implementation plans are created for individual user stories with technical guidance.
- **In Progress:** Plans are refined with architecture decisions and development tasks.
- **Review:** Plans are reviewed for technical feasibility and development readiness.
- **Final:** Finalized implementation plans are ready for development execution.

---

**Updated Lifecycle Summary:**

1. **POB** (problem framing) - via IDEATE command
   ↓
2. **MR** (market validation) - via RESEARCH command
   ↓
3. **OKR** (strategic objectives) - via STRATEGY command (action=okr)
   ↓
4. **PRD** (product requirements) - via STRATEGY command (action=prd)
   ↓
5. **MVP** (iteration planning) - via STRATEGY command (action=mvp)
   ↓
6. **EPIC** (capabilities) - via PLAN command
   ↓
7. **STR** (implementable stories) - via PLAN command
   ↓
8. **IMPL** (implementation plans) - via SOLUTION command

At each stage, artifacts are iteratively refined, reviewed, and finalized before triggering the next artifact. All status changes and rationale are tracked in the artifact metadata for traceability.


## Artifact Outlines

Below are the standard structures for each product artifact. All artifacts must follow these outlines and conventions for consistency, traceability, and compliance.

---

### 1. Problem–Opportunity Brief (POB)
```
# Problem–Opportunity Brief
## Metadata
| Field | Value |
|-------|-------|
| ID | POB-### |
| Title | ... |
| Created | YYYY-MM-DD HH:mm:ss |
| Status | Draft |
| Status History | [date+reason, ...] |

## Problem Summary
Describe who is impacted, the problem context, and supporting evidence.

## Impact
Explain user and business impact, urgency, and scope.

## Opportunity
State the value hypothesis, target segment, and strategic alignment.

## Alternatives / Competitive Snapshot
Summarize current alternatives, gaps, and differentiation.

## Success Criteria
List measurable validation signals and thresholds.

## Risks & Unknowns
Capture key risks, assumptions, and unknowns.

## Recommendation
Provide proceed/hold decision and next validation steps.

## Open Questions
| Question | Response | Answered |
|----------|----------|----------|
| ... | | [ ] |
```

## 📋 Compliance Rules

### Naming Conventions
- **OKR, PRD, Epic, and User Story names** must follow kebab-case and not exceed 4 words
- **OKR file name** must be `okr-{product}-{domain}.md`
- **PRD file name** must match the PRD folder name exactly
- **Epic file name** must match the epic folder name exactly
- **Story folder names** must follow kebab-case and be descriptive (e.g., `user-registration`, `crypto-purchase`)
- **User story file names** must follow the convention: `str-{story-name}.md`
- **All artifact file names** must be globally unique across the entire project (no duplicate file names allowed)
- **No version suffixes** in any folder or file names

### ID Format Conventions
- **POB IDs**: `POB-001`, `POB-002`, ...
- **OKR IDs**: `OKR-001`, `OKR-002`, ...
- **PRD IDs**: `PRD-001`, `PRD-002`, ...
- **Epic IDs**: `EPIC-001`, `EPIC-002`, ...
- **Story IDs**: `STR-001`, `STR-002`, ...

### File Structure Rules
- **Discovery files** live directly under `discovery/`
- **OKR files** live directly under `strategy/`
- **PRD folders** must contain exactly 1 PRD file
- **Epic folders** must contain exactly 1 epic file
- **Epic folders** can contain multiple story-specific subfolders
- **Story folders** must contain exactly 1 user story file
- **All names** must be descriptive and follow kebab-case format

### Status Management Rules

#### Valid Status Values
- **Draft**: Initial state, work not started
- **In Progress**: Work actively being done
- **Review**: Ready for review/testing
- **Final**: Completed and approved
- **Blocked**: Cannot proceed due to dependencies

#### Status Transition Rules
- **Valid transitions**: Draft → In Progress → Review → Final
- **Blocked status**: Can be set from any status when dependencies prevent progress
- **Status validation**: Only one status change allowed per update
- **Required fields**: Status must be updated with timestamp and reason
- **Open Questions requirement**: Status cannot progress from Draft until all Open Questions are answered
- **Question validation**: All Open Questions must have responses and be marked as answered before status change

#### Status Field Requirements
- **All artifacts** must include Status field in metadata
- **Status updates** must include timestamp and reason
- **Status history** should be maintained for audit purposes

### GitHub Issue Integration Rules

#### Issue Creation Rules
- **GitHub issue creation**: Only when user story status changes to "In Progress"
- **Issue title format**: `[STR-001] {Story Title} - Implementation`
- **Issue description**: Must include acceptance criteria and technical requirements
- **Issue labels**: Must include story ID, epic ID, and priority

#### Issue Status Synchronization
- **Bidirectional sync**: GitHub issue status must match artifact status
- **Status mapping**:
  - Draft → No GitHub issue
  - In Progress → GitHub issue "In Progress"
  - Review → GitHub issue "In Review"
  - Final → GitHub issue "Done"
  - Blocked → GitHub issue "Blocked"

#### Issue Update Rules
- **Automatic updates**: When GitHub issue status changes, update artifact status
- **Manual updates**: When artifact status changes, update GitHub issue status
- **Validation**: Ensure status consistency between GitHub and artifacts
- **Conflict resolution**: GitHub status takes precedence in case of conflicts

### Validation Rules

#### Data Consistency Validation
- **ID format validation**: All IDs must follow defined conventions
- **Required field validation**: All metadata fields must be completed
- **Cross-reference validation**: All references between artifacts must be valid
- **File path validation**: All file paths must match naming conventions
- **File name uniqueness validation**: All artifact file names must be globally unique across the project

#### Status Consistency Validation
- **Status field presence**: All artifacts must have Status field
- **Status transition validation**: Only valid status transitions allowed
- **GitHub sync validation**: GitHub issue status must match artifact status
- **Dependency validation**: Blocked status requires dependency documentation

#### Content Validation
- **Acceptance criteria**: User stories must have at least 3 acceptance criteria
- **Complexity estimation**: All stories must have story points assigned
- **Dependency documentation**: All dependencies must be clearly documented
- **Open Questions validation**: All Open Questions must have responses and be marked as answered before status progression









### 2. Market Research Report (MR)
```
# Market Research Report
## Metadata
| Field | Value |
|-------|-------|
| ID | MR-### |
| Title | ... |
| Created | YYYY-MM-DD HH:mm:ss |
| Status | Draft |
| Status History | [...] |

## Executive Summary
## Market Landscape
- Market size and growth (historical and projected)
- Segmentation (by product type, customer, region)
- Key market trends

## Regulatory & Technological Factors
- Regulatory frameworks and timelines
- Standards and compliance requirements
- Technology enablers and constraints

## Target Segments & Needs (JTBD)
- Customer segments and jobs-to-be-done
- Primary use cases and unmet needs

## TAM / SAM / SOM (optional)
- Definitions, assumptions, and estimates

## Competitive Intelligence
- Competitor profiles and positioning
- Capability comparison and feature gaps

## Market Gaps & Pain Points
- Current weaknesses in market offerings
- Unserved or underserved needs

## Positioning Opportunities
- Potential differentiation themes
- Value proposition candidates

## Pricing & Business Models
- Pricing benchmarks and models
- Revenue streams and sensitivities

## Risk Assessment & Opportunities
- Key risks, likelihood/impact, mitigations
- White-space opportunities

## Strategic Recommendations
- Go/No-Go and focus areas
- Sequencing and investment priorities

## Market Entry & Growth Strategy (optional)
- Phased launch and expansion approach
- Target metrics and milestones

## Research Methodology & Sources
- Primary and secondary sources
- Validation approach and assumptions

## Data Freshness
- Date all market sizes, metrics, and regulatory facts
- Provide source links or citations next to key figures
- Note collection date and any adjustments/assumptions made

## Confidence Levels (optional)
- Confidence per key finding/estimate

## Limitations & Further Research
- Known limitations and data gaps
- Planned follow-ups

## Continuous Monitoring & KPIs
- Update cadence and metrics to track
## Open Questions
| Question | Response | Answered |
|----------|----------|----------|
| ... | | [ ] |
 
## Appendices (optional)
- Detailed comparisons, frameworks, or data tables
```

### 3. Strategic OKRs (OKR)
```
# Strategic OKRs
## Metadata
| Field | Value |
|-------|-------|
| ID | OKR-### |
| Title | ... |
| Created | YYYY-MM-DD HH:mm:ss |
| Status | Draft |
| Status History | [...] |

## Executive Summary
## Strategic Objectives
## Key Results
## OKR Measurement Framework
## Alignment with Product Strategy
## Risk Mitigation
## Open Questions
| Question | Response | Answered |
|----------|----------|----------|
| ... | | [ ] |
```

### 4. Product Requirements Document (PRD)
```
# Product Requirements Document
## Metadata
| Field | Value |
|-------|-------|
| ID | PRD-### |
| Title | ... |
| Parent OKR | OKR-### |
| Created | YYYY-MM-DD HH:mm:ss |
| Status | Draft |
| Status History | [...] |

## Executive Summary
## Product Overview (problem, opportunity, solution)
## Epic Requirements (list + priorities)
## User Experience (journeys, accessibility)
## Technical Architecture (overview only)
## MVP Scope (for each MVP iteration)
- Objectives (what this MVP must validate)
- Must/Should/Could (feature prioritization)
- In-Scope (functional slices, integrations, data sets)
- Out-of-Scope (explicit exclusions for this MVP)
- Acceptance Criteria & Success Metrics (pass/fail thresholds)
- Dependencies & Constraints (teams, tech, legal, environments)
- Risks & Mitigations (specific to this MVP)
- Timeline & Milestones (optional, if known)
## Go-to-Market Strategy (concise)
## Open Questions
| Question | Response | Answered |
|----------|----------|----------|
| ... | | [ ] |

## Change Log
| Date | Author | Summary | Sections |
|------|--------|---------|----------|
| ... | ... | ... | ... |

## MVP Results
- For each MVP (MVP1, MVP2, ...): add a summary entry with links to relevant epics/stories and outcomes against acceptance criteria
- Use this section to incrementally append results per MVP (no separate reports)
```

### 5. Epic (EPIC)
**Template Reference**: See `product-development/artifacts/epic-artifact.md` for comprehensive Epic artifact structure.

**Key Sections**: Epic Overview, Epic Goals, User Stories List, Dependencies, Success Criteria, Total Complexity, Open Questions

**Purpose**: Define outcome-focused capabilities that group related user stories and establish clear business value delivery.

### 6. User Story (STR)
**Template Reference**: See `product-development/artifacts/user-story-artifact.md` for comprehensive User Story artifact structure.

**Key Sections**: User Story (As a... I want... So that...), Acceptance Criteria, Business Rules, Technical Implementation, Dependencies, Complexity, Risk Assessment, Testing Requirements, Open Questions

**Purpose**: Specify implementable user value slices with comprehensive acceptance criteria and complexity estimation.

## 📋 Compliance Rules

### Naming Conventions
- **OKR, PRD, Epic, and User Story names** must follow kebab-case and not exceed 4 words
- **OKR file name** must be `okr-{product}-{domain}.md`
- **PRD file name** must match the PRD folder name exactly
- **Epic file name** must match the epic folder name exactly
- **Story folder names** must follow kebab-case and be descriptive (e.g., `user-registration`, `crypto-purchase`)
- **User story file names** must follow the convention: `str-{story-name}.md`
- **All artifact file names** must be globally unique across the entire project (no duplicate file names allowed)

### ID Format Conventions
- **OKR IDs**: `OKR-001`, `OKR-002`, etc.
- **PRD IDs**: `PRD-001`, `PRD-002`, etc.
- **Epic IDs**: `EPIC-001`, `EPIC-002`, etc.
- **Story IDs**: `STR-001`, `STR-002`, etc.

### File Structure Rules
- **OKR files** live directly under `strategy/`
- **PRD folders** must contain exactly 1 PRD file
- **Epic folders** must contain exactly 1 epic file
- **Epic folders** can contain multiple story-specific subfolders
- **Story folders** must contain exactly 1 user story file
- **All names** must be descriptive and follow kebab-case format

### Status Management Rules

#### Valid Status Values
- **Draft**: Initial state, work not started
- **In Progress**: Work actively being done
- **Review**: Ready for review/testing
- **Final**: Completed and approved
- **Blocked**: Cannot proceed due to dependencies

#### Status Transition Rules
- **Valid transitions**: Draft → In Progress → Review → Final
- **Blocked status**: Can be set from any status when dependencies prevent progress
- **Status validation**: Only one status change allowed per update
- **Required fields**: Status must be updated with timestamp and reason
- **Open Questions requirement**: Status cannot progress from Draft until all Open Questions are answered
- **Question validation**: All Open Questions must have responses and be marked as answered before status change

#### Status Field Requirements
- **All artifacts** must include Status field in metadata
- **Status updates** must include timestamp and reason
- **Status history** should be maintained for audit purposes

### GitHub Issue Integration Rules

#### Issue Creation Rules
- **GitHub issue creation**: Only when user story status changes to "In Progress"
- **Issue title format**: `[STR-001] User Registration - Implementation`
- **Issue description**: Must include acceptance criteria and technical requirements
- **Issue labels**: Must include story ID, epic ID, and priority

#### Issue Status Synchronization
- **Bidirectional sync**: GitHub issue status must match artifact status
- **Status mapping**:
  - Draft → No GitHub issue
  - In Progress → GitHub issue "In Progress"
  - Review → GitHub issue "In Review"
  - Final → GitHub issue "Done"
  - Blocked → GitHub issue "Blocked"

#### Issue Update Rules
- **Automatic updates**: When GitHub issue status changes, update artifact status
- **Manual updates**: When artifact status changes, update GitHub issue status
- **Validation**: Ensure status consistency between GitHub and artifacts
- **Conflict resolution**: GitHub status takes precedence in case of conflicts

### Validation Rules

#### Data Consistency Validation
- **ID format validation**: All IDs must follow defined conventions
- **Required field validation**: All metadata fields must be completed
- **Cross-reference validation**: All references between artifacts must be valid
- **File path validation**: All file paths must match naming conventions
- **File name uniqueness validation**: All artifact file names must be globally unique across the project

#### Status Consistency Validation
- **Status field presence**: All artifacts must have Status field
- **Status transition validation**: Only valid status transitions allowed
- **GitHub sync validation**: GitHub issue status must match artifact status
- **Dependency validation**: Blocked status requires dependency documentation

#### Content Validation
- **Acceptance criteria**: User stories must have at least 3 acceptance criteria
- **Technical tasks**: Tasklists must have at least 5 technical tasks
- **Complexity estimation**: All stories must have story points assigned
- **Dependency documentation**: All dependencies must be clearly documented
- **Open Questions validation**: All Open Questions must have responses and be marked as answered before status progression

### Automatic Updates Rules
- **When a new epic is added**, automatically add the epic to the main PRD
- **When a new story is added**, automatically add the story to the relevant epic
- **When story status changes to "In Progress"**, automatically create GitHub issue
- **When GitHub issue status changes**, automatically update artifact status

### OKR-to-PRD Integration Guidelines

#### Workflow Integration
1. **OKR Creation**: Strategic objectives and key results defined first
2. **Market Research**: Uses OKRs as input for market validation
3. **OKR Refinement**: Market research informs OKR adjustments
4. **PRD Creation**: Final OKRs provide strategic foundation for PRD
5. **Epic Alignment**: Each epic must connect to specific OKR objectives
6. **Success Metrics**: PRD success criteria must align with OKR key results

#### Cross-Reference Requirements
- **PRD Metadata**: Must reference parent OKR document ID
- **Epic Requirements**: Must map to relevant OKR objectives
- **MVP Scope**: Must align with OKR priorities and timelines
- **Success Criteria**: Must use OKR key results as validation framework

#### Status Dependencies
- **OKR Status**: Must be "Final" before PRD creation begins
- **Market Research**: Required input between initial and final OKR versions
- **Strategic Alignment**: Changes to OKRs require PRD review and potential updates

### Complete File Path Examples

#### OKR File Path
```
strategy/okr-qshift-crypto-exchange.md
```

#### PRD File Path
```
prd/prd-qshift-crypto-exchange/prd-qshift-crypto-exchange.md
```

#### Epic File Path
```
prd/prd-qshift-crypto-exchange/epic-authentication/epic-authentication.md
```

#### User Story File Path
```
prd/prd-qshift-crypto-exchange/epic-authentication/user-registration/str-user-registration.md
```