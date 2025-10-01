# PLAN Command

## Purpose
The PLAN command executes Business Analyst persona responsibilities by transforming MVP strategic planning into detailed epic and user story implementation artifacts. The command takes comprehensive strategic context and generates actionable development requirements within the established MVP folder structure, enabling seamless transition from strategic planning to development execution.

## Inputs

### Required Parameters
- **pob**: Reference to finalized Problem-Opportunity Brief
- **market-research**: Reference to finalized Market Research Report
- **okr**: Reference to finalized Strategic OKR document
- **prd**: Reference to finalized Strategic PRD document
- **mvp**: Reference to finalized MVP iteration document

### Command Syntax
```bash
plan --pob="<pob_path>" --market-research="<mr_path>" --okr="<okr_path>" --prd="<prd_path>" --mvp="<mvp_path>"

# Help
plan --help
```

### Help Parameter
When `plan --help` is executed, display the following guidance:

```
PLAN Command - Generate Epics and User Stories from MVP Strategic Planning

USAGE:
  plan --pob="<pob_path>" --market-research="<mr_path>" --okr="<okr_path>" --prd="<prd_path>" --mvp="<mvp_path>"

REQUIRED PARAMETERS:
  --pob             Path to finalized Problem-Opportunity Brief (POB)
                    Provides user context and problem understanding
                    Example: "docs/inventoryai/discovery/pob-inventoryai.md"

  --market-research Path to finalized Market Research Report (MR)
                    Provides market insights and customer behavior data
                    Example: "docs/inventoryai/strategy/market-research-inventoryai.md"

  --okr             Path to finalized Strategic OKR document
                    Provides strategic objectives for epic alignment
                    Example: "docs/inventoryai/strategy/okr-inventoryai.md"

  --prd             Path to finalized Strategic PRD document
                    Provides product vision and requirements framework
                    Example: "docs/inventoryai/requirements/prd-inventoryai.md"

  --mvp             Path to finalized MVP iteration document
                    Provides MVP scope and epic themes for breakdown
                    Example: "docs/inventoryai/requirements/mvp1-validation/mvp1-validation.md"

NOTES:
  • All input documents must have "Final" status for command execution
  • Business Analyst persona performs epic and user story decomposition
  • Creates folder structure: epic-001-{name}/ with story subfolders
  • Story subfolders prepared for implementation-plan.md via SOLUTION command
  • Human approval required for epic and story breakdown validation

OUTPUTS:
  Epic Documents: {mvp-folder}/epic-{id}-{name}/epic-{id}-{name}.md
  Story Documents: {mvp-folder}/epic-{id}-{name}/str-{id}-{name}/str-{id}-{name}.md
  Folder Structure: Prepared for implementation plans in story subfolders

For detailed specifications, see: product-development/guides/plan.md
```

## Input Context Analysis

### Strategic Context Requirements
The Business Analyst requires comprehensive strategic context to generate high-quality epics and user stories:

**Problem-Opportunity Brief (POB)**:
- Target user understanding and persona insights
- Core problem definition and user pain points
- Value proposition and differentiation opportunities
- User workflow and process understanding

**Market Research Report**:
- Customer behavior patterns and preferences
- Competitive feature analysis and market gaps
- User journey insights and experience expectations
- Market validation and user feedback patterns

**Strategic OKRs**:
- Strategic objectives for epic alignment and prioritization
- Key results for epic success criteria definition
- Outcome focus for user story value definition
- Strategic priorities for epic sequencing

**Strategic PRD**:
- Product vision and positioning context
- High-level requirements and functional framework
- Technical architecture constraints and guidelines
- User experience principles and design requirements

**MVP Iteration Document**:
- MVP scope boundaries and objectives
- Epic themes for detailed breakdown and expansion
- Success criteria and validation framework
- Dependencies and constraints for story planning

## Process Flow

### Step 1: Context Validation
1. **Validate All Prerequisites**:
   - Verify all 5 input documents exist and have "Final" status
   - Validate cross-reference integrity across strategic foundation
   - Extract MVP folder location and epic themes for breakdown
   - Confirm MVP document contains actionable epic themes

2. **Strategic Context Analysis**:
   - Extract strategic priorities and objectives from OKR document
   - Identify user personas and workflows from POB analysis
   - Gather market insights and behavior patterns from research
   - Parse product requirements and technical constraints from PRD
   - Analyze MVP scope and epic themes for decomposition

### Step 2: Epic Generation
1. **Epic Theme Expansion**:
   - Transform MVP epic themes into detailed epic documents
   - Map each epic to specific OKR objectives and key results
   - Define epic business value and user impact
   - Establish epic scope boundaries within MVP constraints

2. **Epic Structure Creation**:
   - Create epic folders: `epic-{id}-{name}/` within MVP folder
   - Generate epic documents following established template structure
   - Define epic goals, success criteria, and measurement approach
   - Establish epic dependencies and technical requirements

### Step 3: User Story Breakdown
1. **Story Decomposition**:
   - Break down each epic into implementable user stories
   - Ensure stories follow proper user story format and structure
   - Define comprehensive acceptance criteria for each story
   - Estimate story complexity using Fibonacci scale

2. **Story Structure Creation**:
   - Create story subfolders: `str-{id}-{name}/` within epic folders
   - Generate story documents following established template structure
   - Define business rules, technical requirements, and dependencies
   - Prepare folders for implementation plans via SOLUTION command

### Step 4: Quality Validation
1. **Epic Quality Assessment**:
   - Validate epic strategic alignment with OKR objectives
   - Ensure epic business value and success criteria clarity
   - Verify epic scope appropriateness within MVP boundaries
   - Confirm epic dependencies and technical feasibility

2. **Story Quality Assessment**:
   - Validate story format and acceptance criteria completeness
   - Ensure story testability and implementation feasibility
   - Verify story complexity estimates and dependency identification
   - Confirm story alignment with epic goals and MVP objectives

### Step 5: Human Review and Approval
1. **Present Epic and Story Breakdown**:
   - Present complete epic and story structure for validation
   - Demonstrate strategic alignment and requirement traceability
   - Provide business value assessment and complexity analysis
   - Request human approval for development readiness

2. **Incorporate Feedback**:
   - Address stakeholder feedback and refinement requests
   - Adjust epic scope or story breakdown based on input
   - Refine acceptance criteria or complexity estimates as needed
   - Iterate until stakeholder approval achieved

### Step 6: Finalization and Documentation
1. **Status Updates**:
   - Update all epic and story documents to "Final" status
   - Establish proper cross-references and traceability links
   - Update product dashboard with development-ready milestone
   - Prepare structure for SOLUTION command implementation planning

## Control Gates

### Gate 1: Context Validation
**Purpose**: Ensure complete strategic context and document quality before epic generation

**Validation Checks**:
- All 5 input documents (POB, MR, OKR, PRD, MVP) exist and have "Final" status
- Cross-reference integrity validated across complete strategic foundation
- MVP document contains comprehensive epic themes suitable for breakdown
- Strategic coherence verified across all foundation documents
- MVP folder structure exists and is properly organized

**Blocking Conditions**:
- Any input document missing or not "Final" status
- Cross-reference integrity failures between strategic documents
- MVP document lacks sufficient epic themes for breakdown
- Strategic inconsistencies across foundation documents
- MVP folder structure missing or improperly organized

**Resolution**: Complete missing strategic work or resolve document inconsistencies

### Gate 2: Epic Generation Quality
**Purpose**: Validate comprehensive epic generation and strategic alignment

**Validation Checks**:
- Epic themes successfully expanded into detailed epic documents
- Each epic clearly mapped to specific OKR objectives and key results
- Epic business value and user impact comprehensively defined
- Epic scope boundaries appropriate within MVP constraints
- Epic success criteria specific, measurable, and aligned with strategic objectives

**Blocking Conditions**:
- Epic themes insufficiently expanded or lack detail
- Epic strategic alignment unclear or missing OKR connections
- Epic business value undefined or insufficiently compelling
- Epic scope inappropriate for MVP or poorly defined
- Epic success criteria not measurable or misaligned with strategy

**Resolution**: Enhance epic development or clarify strategic alignment

### Gate 3: User Story Breakdown Quality
**Purpose**: Ensure comprehensive user story decomposition and implementation readiness

**Validation Checks**:
- User stories properly decomposed from epic requirements
- Stories follow established user story format and structure
- Acceptance criteria comprehensive (minimum 3 per story)
- Story complexity appropriately estimated using Fibonacci scale
- Stories testable, implementable, and properly scoped

**Blocking Conditions**:
- User story decomposition incomplete or superficial
- Stories lack proper format or structure
- Acceptance criteria insufficient or poorly defined
- Story complexity estimates missing or inappropriate
- Stories not implementable or poorly scoped

**Resolution**: Enhance story decomposition or refine acceptance criteria

### Gate 4: Strategic Coherence Validation
**Purpose**: Ensure epic and story alignment with complete strategic foundation

**Validation Checks**:
- Epic-to-OKR objective mapping clear and comprehensive
- Story-to-epic alignment maintained throughout breakdown
- User personas and workflows from POB reflected in stories
- Market insights from research integrated into story requirements
- Technical constraints from PRD appropriately reflected

**Blocking Conditions**:
- Epic-OKR alignment unclear or missing
- Story-epic alignment inconsistent or broken
- User insights from POB not reflected in story breakdown
- Market research insights inadequately integrated
- Technical constraints not appropriately considered

**Resolution**: Strengthen strategic integration or clarify alignment mapping

### Gate 5: Development Readiness Validation
**Purpose**: Ensure epic and story breakdown ready for implementation planning

**Validation Checks**:
- Epic and story folder structure properly created
- All documents follow established template structure
- Dependencies and technical requirements clearly identified
- Story complexity and effort estimation appropriate
- Cross-references and traceability properly established

**Blocking Conditions**:
- Folder structure incomplete or incorrectly organized
- Documents don't follow established template standards
- Dependencies or technical requirements unclear
- Story complexity estimates inappropriate or missing
- Cross-reference integrity broken or incomplete

**Resolution**: Complete structural organization or enhance documentation quality

### Gate 6: Human Review and Approval
**Purpose**: Validate epic and story breakdown with stakeholders before development

**Validation Checks**:
- User has reviewed complete epic and story breakdown
- Business value and strategic alignment confirmed
- Story acceptance criteria and complexity validated
- Development approach and timeline feasibility confirmed
- User provides explicit approval for development readiness

**Blocking Conditions**:
- User requests epic or story refinements
- Business value or strategic alignment concerns raised
- Story quality or complexity concerns identified
- Development feasibility concerns during review
- User withholds approval pending improvements

**Resolution**: Address stakeholder feedback and refine breakdown until approval obtained

### Gate 7: Finalization and Documentation
**Purpose**: Complete epic and story breakdown and prepare for implementation

**Process**:
1. **Status Updates**: All epic and story documents updated to "Final" status
2. **Cross-Reference Completion**: Establish proper traceability across artifacts
3. **Dashboard Update**: Product dashboard updated with development-ready milestone
4. **Implementation Preparation**: Story folders prepared for SOLUTION command execution
5. **Quality Confirmation**: Final validation of template compliance and strategic alignment

**Success Criteria**: Epic and story breakdown complete and ready for implementation planning

## Agent Integration

### Agent Selection
- **Primary Agent**: `business-analyst`
- **Model**: Default configuration as specified in agent settings
- **Fallback**: Manual template completion if agent unavailable

### Agent Context
```yaml
agent_context:
  task: "Generate Epics and User Stories from Strategic Foundation"
  inputs:
    pob_document: "{{validated_pob_path}}"
    market_research: "{{validated_mr_path}}"
    okr_document: "{{validated_okr_path}}"
    prd_document: "{{validated_prd_path}}"
    mvp_document: "{{validated_mvp_path}}"
    mvp_folder_path: "{{mvp_folder_location}}"
  requirements:
    - "Follow epic artifact template (artifacts/epic-artifact.md)"
    - "Follow user story artifact template (artifacts/user-story-artifact.md)"
    - "Transform MVP epic themes into detailed epic documents"
    - "Decompose epics into implementable user stories"
    - "Maintain strategic alignment with OKR objectives"
    - "Integrate user insights from POB and market research"
    - "Ensure story acceptance criteria are comprehensive and testable"
    - "Create proper folder structure within MVP organization"
    - "Prepare stories for implementation planning via SOLUTION command"
  artifact_templates:
    epic_template: "product-development/artifacts/epic-artifact.md"
    story_template: "product-development/artifacts/user-story-artifact.md"
  output_format: "Epic and story documents following established artifact templates within MVP folder structure"
```

### Agent Execution
1. **Task Assignment**: Generate epic and story breakdown from strategic foundation
2. **Context Provision**: Complete strategic context and MVP scope
3. **Quality Standards**: Follow artifact templates and business analysis guidelines
4. **Output Validation**: Ensure comprehensive breakdown and strategic alignment
5. **Structure Creation**: Organize epics and stories within MVP folder structure
6. **Error Handling**: Retry with enhanced context if needed

### Conditional Agent Usage
- **Primary Option**: If business-analyst agent available, delegate requirements decomposition
- **Fallback Option**: Assume business-analyst persona as defined in personas/business-analyst.md
- **Deep Analysis Mode**: Engage comprehensive requirements analysis and story breakdown
- **Quality Focus**: Ensure implementable stories with strategic alignment

## Artifact Templates

### Epic Template Reference
The epic generation follows the comprehensive template structure defined in:
- **Template File**: `product-development/artifacts/epic-artifact.md`
- **Purpose**: Define outcome-focused capabilities that group related user stories
- **Content Requirements**: Strategic alignment, business value, success criteria, story portfolio
- **Integration**: Clear connection to MVP objectives and OKR strategic goals

### User Story Template Reference
The user story generation follows the detailed template structure defined in:
- **Template File**: `product-development/artifacts/user-story-artifact.md`
- **Purpose**: Specify implementable user value with comprehensive acceptance criteria
- **Content Requirements**: Proper user story format, acceptance criteria, complexity estimation
- **Integration**: Clear connection to epic goals and implementation readiness

## Product Dashboard Integration

### Dashboard Location
- **File Path**: `docs/{product}/product-dashboard.md`
- **Auto-Update**: Command updates existing product-specific dashboard
- **Prerequisites**: Dashboard must exist and be updated through strategic workflow

### Update Triggers
1. **Epic Generation Completion**: Track epic creation and strategic alignment
2. **Story Breakdown Completion**: Update story generation and development readiness
3. **Status Transitions**: Update artifact status from Draft to Final
4. **Development Readiness**: Mark MVP as ready for implementation planning

### Dashboard Sections Updated
- **Workflow Overview**: Development planning stage progress
- **Artifact Registry**: Epic and story creation and status tracking
- **Epic Portfolio Status**: Epic completion and story breakdown progress
- **Development Readiness**: Preparation for implementation planning and execution

## File Organization Output

### Epic Structure
```
docs/{product}/requirements/mvp{iteration}-{name}/
├── mvp{iteration}-{name}.md
├── epic-001-{epic-name}/
│   ├── epic-001-{epic-name}.md
│   ├── str-001-{story-name}/
│   │   ├── str-001-{story-name}.md
│   │   └── [implementation-plan.md - prepared for SOLUTION command]
│   ├── str-002-{story-name}/
│   │   ├── str-002-{story-name}.md
│   │   └── [implementation-plan.md - prepared for SOLUTION command]
│   └── str-003-{story-name}/
│       ├── str-003-{story-name}.md
│       └── [implementation-plan.md - prepared for SOLUTION command]
├── epic-002-{epic-name}/
│   └── [similar structure]
└── epic-003-{epic-name}/
    └── [similar structure]
```

### Cross-Reference Structure
- **Epic-to-OKR Mapping**: Each epic references specific OKR objectives
- **Story-to-Epic Mapping**: Each story clearly linked to parent epic
- **Strategic Traceability**: Complete traceability from OKR through story level
- **Implementation Preparation**: Story folders prepared for SOLUTION command

## Quality Assurance Framework

### Epic Quality Standards
- **Strategic Alignment**: Clear connection to OKR objectives and PRD requirements
- **Business Value**: Compelling business value and user impact definition
- **Scope Appropriateness**: Epic scope suitable for MVP constraints and timeline
- **Success Criteria**: Measurable success criteria and validation approach

### Story Quality Standards
- **User Story Format**: Proper "As a... I want... So that..." format
- **Acceptance Criteria**: Minimum 3 comprehensive acceptance criteria per story
- **Complexity Estimation**: Appropriate Fibonacci scale complexity estimates
- **Implementation Readiness**: Stories testable, implementable, and properly scoped

### Template Compliance
- **Artifact Structure**: All documents follow established template structure
- **Metadata Completion**: Required metadata fields properly populated
- **Cross-Reference Integrity**: Proper references maintained across artifact hierarchy
- **Professional Standards**: Business analysis and requirements engineering standards

---

This PLAN command provides comprehensive epic and user story generation with robust quality gates and strategic alignment, ensuring development-ready requirements that maintain traceability to strategic objectives while preparing for seamless implementation planning.