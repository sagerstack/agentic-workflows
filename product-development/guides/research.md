# RESEARCH Guide

## Purpose
The RESEARCH guide must be strictly followed during the Strategic Planning stage of the product management workflow. This guide directs comprehensive market research based on a finalized Product Opportunity Brief (POB), ensuring systematic market analysis, competitive intelligence, and market validation. Non-compliance with this guide will result in failed process completion.

**COMPLIANCE REQUIREMENT**: This guide must be strictly followed. Non-compliance will result in failed process completion and invalid Market Research artifacts.

**AGENT DIRECTIVE: Every instruction, specification, and requirement in this guide MUST be followed precisely without deviation, interpretation, or substitution. Failure to comply with ANY aspect of this guide will result in workflow process failure.**

## Inputs

### Parameter 1: pob_reference
- **Type**: String (required)
- **Format**: `--pob="<pob_document_path>"`
- **Description**: Path to the finalized POB document that serves as foundation for research
- **Validation Rules**:
  - Must reference an existing POB document
  - POB document must have "Final" status
  - Must be a valid file path in docs/discovery/ directory
  - POB must contain complete problem and opportunity analysis

### Process Syntax
```bash
research --pob="<pob_document_path>"

# Or for parameter guidance:
research --help
```

### Help Parameter
When `research --help` is followed strictly, display the following guidance:

```
RESEARCH Process - Create Market Research Report

USAGE:
  research --pob="<pob_document_path>"

REQUIRED PARAMETERS:
  --pob             Path to finalized POB document that serves as foundation for research
                    Must reference existing POB with "Final" status
                    Example: "docs/quasarshift/discovery/pob-quasarshift.md"

NOTES:
  • POB document must have "Final" status - process will fail if POB is Draft
  • Product dashboard must exist (created by IDEATE process)
  • Creates comprehensive market research at docs/{product-name}/strategy/
  • Market research follows template structure with competitive analysis
  • Document status progresses through Draft → Final workflow

OUTPUT:
  Creates comprehensive Market Research document with:
  • Market landscape analysis and opportunity sizing
  • Competitive intelligence and positioning insights
  • Strategic recommendations with Go/No-Go assessment
  • Research methodology and source validation

For detailed specifications, see: product-development/guides/research.md
```

## Process Flow

### Step 0: Product Dashboard Prerequisites and Initialization
1. **Extract product name** from POB document metadata or file path
2. **Check for existing product-specific dashboard** at `docs/{product-name}/product-dashboard.md`
3. **BLOCKING CONDITION**: If dashboard missing, fail with error: "Product dashboard not found at docs/{product-name}/product-dashboard.md. Follow IDEATE process first to create product dashboard."
4. **Validate dashboard workflow state** - Discovery & Ideation stage must be completed
5. **Update dashboard** with Strategic Planning stage initiation
6. **Validate prerequisite** POB document status is "Final"
7. **Extract Research Agenda** from POB Research Agenda section with all open research questions
8. **Prioritize research questions** based on POB categorization (Market Gap, Competitive Intelligence, etc.)

### Step 1: Input Validation
1. **Validate pob_reference parameter**:
   - Check POB document exists and is accessible
   - Verify POB status is "Final" (not Draft/In Progress)
   - Extract key insights and opportunity areas from POB
   - Parse POB content for research priorities and focus areas

### Step 2: Context Preparation and Research Question Processing
1. **Extract POB insights** and market opportunity areas from Problem-Opportunity Brief section
2. **Parse Research Agenda** from POB with complete list of open research questions
3. **Categorize research questions** by focus areas (Market Gap & Opportunity Validation, Solution Landscape Analysis, Competitive Intelligence Requirements, etc.)
4. **Prioritize research execution** based on CRITICAL/IMPORTANT/STRATEGIC classification
5. **Prepare comprehensive research scope** covering all POB research questions
6. **Format systematic research requirements** for agent consumption with question-by-question approach

### Step 3: Market Research Document Generation
1. **Create Market Research document** at `docs/{product-name}/strategy/market-research-{product-name}.md` (creates strategy folder if needed)
2. **Set initial status** to "Draft"
3. **Generate comprehensive market analysis** through agent integration
4. **Populate all required sections** per artifact specifications
5. **Update product dashboard** with workflow status and artifact creation

### Step 4: Human Refinement Loop
1. **Present draft Market Research** to user for review
2. **Request feedback** on content quality and market analysis depth
3. **Incorporate user feedback** through agent re-engagement
4. **Iterate refinement** until user satisfaction achieved
5. **Ensure open questions** serve as guidance for subsequent agents

### Step 5: Research Question Validation and Status Finalization
1. **Cross-reference research findings** against all POB research questions to ensure comprehensive coverage
2. **Validate that all critical POB research questions** have been systematically addressed with evidence-based answers
3. **Document unanswered questions** as areas for future research or strategic planning phases
4. **Validate finalization readiness** (all gates passed and POB research questions addressed)
5. **Request final user confirmation** for status transition
6. **Update Market Research status** from "Draft" to "Final"
7. **Update product dashboard** with final status and workflow progression
8. **Complete guide execution** with success confirmation

## Agent Integration

### Agent Selection
- **Primary Agent**: `market-researcher`
- **Model**: Default configuration as specified in agent settings
- **Fallback**: Manual template completion if agent unavailable

### Agent Context
```yaml
agent_context:
  task: "Create Comprehensive Market Research Report"
  inputs:
    pob_document: "{{validated_pob_path}}"
    research_priorities: "{{derived_from_pob}}"
  requirements:
    - "Your research methodology must be rigorous and multi-faceted, synthesizing information from three distinct sources: **(1) Provided Documents, (2) Your Internal Knowledge, and (3) Live External Research.**"
    - "Analyze market size, segments, and growth potential in depth"
    - "Conduct comprehensive competitive landscape analysis"
    - "Identify market trends, opportunities, and threats"
    - "Validate POB assumptions with market data and evidence"
    - "Assess pricing strategies and business model viability"
    - "Systematically address ALL open research questions from POB Research Agenda with evidence-based answers"
    - "Cross-reference findings against POB research categories to ensure comprehensive coverage"
    - "Generate strategic recommendations based on research question analysis"
    - "Identify any unanswered questions for future strategic planning phases"
    - "Include full timestamp (YYYY-MM-DD HH:mm:ss format) in the Created field of document metadata"
  output_format: "Market Research artifact following established structure"
```

### Agent Execution
1. **Task Assignment**: Create comprehensive Market Research document
2. **Context Provision**: POB insights and derived research priorities
3. **Quality Standards**: Follow artifact guide specifications
4. **Output Validation**: Ensure all required sections completed
5. **Dashboard Update**: Update product dashboard with artifact status
6. **Error Handling**: Retry with enhanced context if needed

### Conditional Agent Usage
- **Primary Option**: If Claude subagent `market-researcher` is available, delegate the market research task to this specialized agent
- **Fallback Option**: If no Claude subagent is available, assume the persona of the market researcher as defined in `product-development/personas/market-researcher.md` 
- **Ultra-Think Mode**: When operating in fallback mode, engage "ultra-think" and "deep research" methodology to conduct comprehensive market research following all instructions and methodologies specified in the market-researcher persona document
- **Persona Compliance**: Ensure all research activities, methodologies, and quality standards align with the market-researcher persona specifications

## Product Dashboard Integration

### Dashboard Location
- **File Path**: `docs/{product-name}/product-dashboard.md`
- **Auto-Update**: Command updates existing product-specific dashboard
- **Prerequisites**: Dashboard must exist (created by IDEATE process)
- **Structure**: Follow product dashboard template structure

### Update Triggers
1. **Research Phase Start**: Update workflow status to "Strategic Planning (In Progress)"
2. **Market Research Draft**: Track market research document status (Draft → Final)
3. **Final Status**: Update workflow completion and prepare for next stage

### Dashboard Sections Updated
- **Workflow Overview**: Current stage progress (Strategic Planning)
- **Current Stage Status**: Strategic Planning details and progress
- **Artifact Registry**: Market Research document tracking
- **Next Actions**: Strategic OKRs creation or Product Requirements Definition preparation

## Artifact

### Reference Document
The Market Research artifact structure follows the specifications defined in:
- **Document**: `product-development/artifacts/market-research.md`
- **Section**: Market Research Template Structure
- **Compliance**: All documents must follow established structure, metadata requirements, and content guidelines as specified in the guide

### Artifact Details
- **File Path**: `docs/{product-name}/strategy/market-research-{product-name}.md`
- **Naming Convention**: Following `product-development/artifacts/market-research.md` - kebab-case, MR-### ID format
- **Example Path**: `docs/quasarshift/strategy/market-research-quasarshift.md`
- **Initial Status**: "Draft"
- **Final Status**: "Final" (after user approval)
- **Structure**: As defined in product artifacts guide
- **Cross-References**: Links to POB document and prepared for subsequent workflow stages

### Status Transition Requirements
- **Draft → Final**: Requires user confirmation
- **Validation**: All artifact quality standards must be met
- **Approval**: Explicit user approval required for finalization
- **Open Questions**: Serve as guidance for subsequent workflow stages (not blocking)

## Control Gates

### Gate 0: Dashboard Prerequisites
**Purpose**: Ensure proper workflow sequence and dashboard continuity

**Validation Checks**:
- POB reference parameter contains extractable product name
- Product-specific dashboard exists at `docs/{product-name}/product-dashboard.md`
- Dashboard contains Discovery & Ideation stage completion
- Dashboard workflow state is consistent with POB "Final" status

**Blocking Conditions**:
- Dashboard file not found at expected location
- Dashboard missing Discovery & Ideation stage data
- Workflow state inconsistency between dashboard and POB status
- Unable to extract product name from POB reference

**Resolution**: Follow IDEATE process first or manually create dashboard following template structure

### Gate 1: Input Validation
**Purpose**: Ensure input quality and prerequisite completion before process initiation

**Validation Checks**:
- `pob_reference` points to existing, accessible POB document
- Referenced POB document has "Final" status (not Draft)
- POB document contains sufficient opportunity areas for research derivation
- Research priorities can be extracted from POB content and open questions

**Blocking Conditions**:
- POB document not found or inaccessible
- POB document status is not "Final"
- POB document lacks sufficient detail for research scope derivation
- Critical opportunity areas missing from POB for market analysis

**Resolution**: Request POB finalization or enhancement of POB content detail

### Gate 2: Market Research Draft Generation
**Purpose**: Validate successful Market Research document creation

**Validation Checks**:
- Market Research document created successfully
- All required sections populated per artifact guide
- Agent execution completed without errors
- Document follows proper metadata and structure
- Research findings align with specified scope

**Blocking Conditions**:
- Agent process failures for market research
- Missing required document sections
- Incomplete or superficial market analysis
- Structure non-compliance with artifact guide

**Resolution**: Repeat market research agent task or manual intervention

### Gate 3: User Approval
**Purpose**: Ensure human satisfaction with both research and strategic content

**Validation Checks**:
- User has reviewed Market Research document
- User feedback incorporated into document
- User explicitly approves content quality and market analysis depth
- No outstanding user concerns remain

**Blocking Conditions**:
- User requests major content revisions
- User identifies critical gaps or insufficient market analysis
- User withholds approval for quality or depth reasons
- Outstanding concerns not addressed

**Resolution**: Iterative refinement until user approval obtained

### Gate 4: Finalization Readiness
**Purpose**: Validate readiness for status transition to Final

**Validation Checks**:
- User confirms Market Research document ready for finalization
- No critical information gaps remain in document
- Artifact complies with quality standards
- Market analysis depth meets requirements for strategic decision-making

**Blocking Conditions**:
- User has not confirmed finalization readiness
- Critical content gaps identified in document
- Quality standards not met for artifact
- Market analysis insufficient for strategic planning

**Resolution**: Complete all requirements before status transition

### Gate 5: Status Transition Control
**Purpose**: Ensure proper status transition from Draft to Final

**Process**:
1. **Validation Complete**: All previous gates passed successfully
2. **User Confirmation**: "Is the Market Research ready to be finalized and proceed to the next workflow stage?"
3. **Status Update**: Change document status from "Draft" to "Final"
4. **Metadata Update**: Update completion date and version
5. **Command Completion**: Confirm successful RESEARCH execution

**User Confirmation Required**: Explicit approval needed for status transition

**Success Criteria**: Market Research status successfully updated to "Final" and process execution complete

This structured approach ensures the RESEARCH process maintains proper control flow while creating comprehensive market intelligence that serves as foundation for subsequent strategic planning and product requirements definition stages.