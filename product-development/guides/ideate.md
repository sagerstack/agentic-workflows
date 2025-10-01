# IDEATE Guide

## Purpose
The IDEATE guide defines the Discovery & Ideation stage of the product management workflow by specifying how to transform user-provided problem statements and product ideas into a structured Product Opportunity Brief (POB) document. This guide must be strictly followed to capture user inputs, synthesize them into a coherent opportunity summary, and generate intelligent research questions for subsequent market research activities.

**COMPLIANCE REQUIREMENT**: This guide must be strictly followed. Non-compliance will result in failed execution and invalid POB artifacts.

## Inputs

### Parameter 1: problem_statement
- **Type**: String (required)
- **Format**: `--problem="<problem_description>"`
- **Description**: Clear, specific description of the problem being addressed
- **Validation Rules**:
  - Must be non-empty
  - Must be specific and actionable (not generic)
  - Must identify target users or market
  - Should include problem impact or urgency

### Parameter 2: product_idea
- **Type**: String (required)
- **Format**: `--idea="<product_vision>"`
- **Description**: Brief vision and description of the proposed product solution
- **Validation Rules**:
  - Must be non-empty
  - Must be relevant to stated problem
  - Should include value proposition
  - Should be feasible and achievable

### Parameter 3: target_segments
- **Type**: String (required)
- **Format**: `--target-segments="<segment_descriptions>"`
- **Description**: Detailed descriptions of primary, secondary, and tertiary target segments
- **Validation Rules**:
  - Must be non-empty
  - Must include primary target segment characteristics
  - Should include segment size assumptions and behavioral patterns
  - Should identify key persona insights

### Parameter 4: known_competitors
- **Type**: String (required)
- **Format**: `--known-competitors="<competitor_list>"`
- **Description**: List of direct competitors, indirect alternatives, and competitive positioning
- **Validation Rules**:
  - Must be non-empty
  - Must include direct competitors user is aware of
  - Should include indirect alternatives and substitutes
  - Should describe gaps identified in current solutions

### Parameter 5: capabilities
- **Type**: String (required)
- **Format**: `--capabilities="<capability_descriptions>"`
- **Description**: High-level product capabilities, features, and technical requirements
- **Validation Rules**:
  - Must be non-empty
  - Must describe core product capabilities envisioned
  - Should include key features or functionality areas
  - Should specify user experience expectations and technical constraints

### Parameter 6: product_name
- **Type**: String (required)
- **Format**: `--product-name="<single-word-name>"`
- **Description**: Single-word identifier for the product (used for file/folder naming)
- **Validation Rules**:
  - Must be 3-15 characters
  - Alphabetic characters only
  - Single word (no spaces, hyphens, or special characters)
  - Must be suitable for file and folder naming

### Command Syntax
```bash
ideate --product-name="<single-word-name>" --problem="<problem_statement>" --idea="<product_idea>" --target-segments="<segment_descriptions>" --known-competitors="<competitor_list>" --capabilities="<capability_descriptions>"

# Or for parameter guidance:
ideate --help
```

### Help Parameter
When `ideate --help` is follow strictlyd, display the following guidance:

```
IDEATE Guide - Create Problem-Opportunity Brief (POB)

USAGE:
  ideate --product-name="..." --problem="..." --idea="..." --target-segments="..." --known-competitors="..." --capabilities="..."

REQUIRED PARAMETERS:
  --product-name    Single-word product identifier for file/folder organization
                    Must be 3-15 alphabetic characters only
                    Example: "quasarshift", "inventoryai", "taskmaster"

  --problem         Clear, specific description of the problem being addressed
                    Include who is impacted, problem context, and urgency
                    Example: "Small businesses struggle with inventory management..."

  --idea            Brief vision and description of the proposed product solution
                    Include value proposition and how it addresses the problem
                    Example: "AI-powered inventory optimization platform that..."

  --target-segments Detailed descriptions of primary and secondary target segments
                    Include segment characteristics, size assumptions, and behaviors
                    Example: "Primary: Small retail businesses (10-50 employees)..."

  --known-competitors List of direct competitors, indirect alternatives, and gaps
                     Include competitive positioning and differentiation opportunities
                     Example: "Direct: TradeGecko, Zoho Inventory. Gaps: AI optimization..."

  --capabilities    High-level product capabilities, features, and requirements
                    Include core functionality, UX expectations, and constraints
                    Example: "Real-time inventory tracking, demand forecasting..."

NOTES:
  • All parameters are required - process will fail if any are missing
  • Product name used directly for file naming and tracking
  • Provide detailed, specific information for meaningful AI analysis
  • Generic or superficial responses will trigger validation failures
  • POB document created at docs/{product-name}/discovery/pob-{product-name}.md
  • Product dashboard created at docs/{product-name}/product-dashboard.md

OUTPUT:
  Creates comprehensive POB document with:
  • Product-specific file naming and dashboard tracking
  • User input synthesis and opportunity summary
  • Intelligent research question generation
  • Market research agenda for next phase

For detailed parameter specifications, see: context/product/guides/ideate.md
```

## Process Flow

### Step 1: Input Validation
1. **Validate all required parameters**:
   - `product_name`: Validate format (3-15 characters, alphabetic only)
   - `problem_statement`: Check for completeness, specificity, and actionability
   - `product_idea`: Verify relevance to problem and value proposition clarity
   - `target_segments`: Ensure detailed segment descriptions with characteristics
   - `known_competitors`: Validate comprehensive competitor and alternative listings
   - `capabilities`: Confirm detailed capability descriptions and technical requirements

2. **Product setup**:
   - Check for existing dashboard at `docs/{product-name}/product-dashboard.md`
   - Create product folder and dashboard if missing (creates `docs/{product-name}/` and `docs/{product-name}/discovery/` as needed)
   - Initialize workflow state with Discovery & Ideation stage for this product

3. **Content quality validation**:
   - All parameters must be non-empty and contain sufficient detail
   - Each parameter must meet minimum content requirements for basic validation
   - Generic or superficial responses trigger validation failure

4. **Cross-validate inputs**:
   - Ensure product idea addresses the stated problem
   - Verify target segments align with problem scope
   - Check that capabilities align with solving the stated problem
   - Identify any contradictions or logical inconsistencies between all inputs

**Blocking Condition**: Command execution stops immediately if any required parameter is missing, empty, or contains insufficient detail for analysis

### Step 2: Dashboard Initialization and User Input Capture
1. **Structure user inputs** for POB template:
   - Problem Statement section from `problem_statement` parameter
   - Target Segments section from `target_segments` parameter  
   - Known Competitors & Alternatives section from `known_competitors` parameter
   - High Level Capabilities section from `capabilities` parameter
2. **Format inputs** for agent consumption and synthesis
3. **Prepare context** for POB synthesis and research question generation

### Step 3: POB Document Generation and Synthesis
1. **Create POB document** at `docs/{product-name}/discovery/pob-{product-name}.md` following POB artifact structure
2. **Set initial status** to "Draft"
3. **Populate POB metadata** including provided Product Name
4. **Generate User Input sections** from validated parameters
5. **Execute POB synthesis** through agent integration:
   - Synthesize user inputs into coherent opportunity summary
   - Identify key assumptions requiring market research validation
   - Generate intelligent, context-aware research questions across all categories
6. **Create comprehensive research agenda** for market research phase
7. **Update product-specific dashboard** with workflow status and artifact creation

### Step 4: Review and Finalization
1. **Present complete POB** with synthesis and research agenda to user
2. **User review and approval**:
   - Review opportunity summary and research questions
   - Request refinements if needed
   - Approve for finalization when satisfied
3. **If refinements requested**: Return to Step 3 with user feedback
4. **Update POB status** to "Final" upon user approval
5. **Update product-specific dashboard** with final status and workflow completion
6. **Complete process execution** ready for RESEARCH phase

## Agent Integration

### Agent Selection
- **Primary Agent**: General-purpose agent (no specific persona)
- **Model**: Default configuration
- **Fallback**: Manual template completion if agent unavailable

### Agent Context
```yaml
agent_context:
  task: "POB Synthesis and Research Question Generation"
  inputs:
    product_name: "{{validated_product_name}}"
    problem_statement: "{{validated_problem}}"
    product_idea: "{{validated_idea}}"
    target_segments: "{{validated_segments}}"
    known_competitors: "{{validated_competitors}}"
    capabilities: "{{validated_capabilities}}"
  requirements:
    - "Follow POB artifact structure from context/product/artifacts/problem-opportunity-brief.md"
    - "Populate metadata including provided Product Name exactly as specified"
    - "Use exact product name without modifications for all file and folder naming"
    - "Generate User Input sections from provided parameters"
    - "Synthesize user inputs into coherent opportunity summary"
    - "Identify key assumptions requiring market research validation"
    - "Generate intelligent, context-aware research questions across all categories"
    - "DO NOT conduct market research or provide Go/No-Go assessments"
    - "Focus on synthesis and research agenda creation"
  output_format: "Complete POB artifact with synthesis and research agenda"
```

### Agent Execution
1. **Task Assignment**: Create POB document with synthesis and research question generation
2. **Context Provision**: Validated inputs for synthesis and research agenda creation
3. **Quality Standards**: Follow POB artifact structure with focus on synthesis quality
4. **Output Validation**: Ensure opportunity summary and research questions are comprehensive
5. **Dashboard Update**: Update product dashboard with artifact status
6. **Error Handling**: Retry with enhanced context if needed

### Conditional Agent Usage
- **Primary Option**: Use general-purpose agent for synthesis and research question generation
- **Approach**: Focus on coherent synthesis and intelligent research agenda creation
- **Scope Limitation**: Avoid market research, validation, or Go/No-Go assessments
- **Quality Focus**: Ensure synthesis maintains POB artifact structure and generates actionable research questions

## Product Dashboard Integration

### Dashboard Location
- **File Path**: `docs/{product-name}/product-dashboard.md`
- **Auto-Creation**: Command creates product folder and dashboard if not found
- **Structure**: Follow product dashboard template structure

### Update Triggers
1. **Draft POB Created**: Update workflow status to "Discovery & Ideation (In Progress)"
2. **Artifact Status**: Track POB document status (Draft → Final)
3. **Final Status**: Update workflow completion and prepare for next stage

### Dashboard Sections Updated
- **Workflow Overview**: Current stage progress
- **Current Stage Status**: Discovery & Ideation details
- **Artifact Registry**: POB document tracking
- **Next Actions**: Strategic Planning preparation

## Artifact

### Reference Document
The POB artifact structure follows the specifications defined in:
- **Document**: `context/product/artifacts/problem-opportunity-brief.md`
- **Section**: Problem-Opportunity Brief Template Structure
- **Compliance**: All POB documents must follow established structure, metadata requirements, and content guidelines

### Artifact Details
- **File Path**: `docs/{product-name}/discovery/pob-{product-name}.md`
- **Naming Convention**: Product-name prefix with kebab-case, POB-### ID format in metadata
- **Example Path**: `docs/quasarshift/discovery/pob-quasarshift.md`
- **Initial Status**: "Draft"
- **Final Status**: "Final" (after user approval)
- **Structure**: As defined in product artifacts guide
- **Cross-References**: Links to related workflow documents

### Status Transition Requirements
- **Draft → Final**: User approves POB synthesis and research agenda
- **User Review Required**: User must review opportunity summary and research questions
- **Quality Standards**: All POB sections must be complete with high-quality synthesis
- **Research Agenda**: Comprehensive research questions must be generated across all categories

## Control Gates

### Gate 1: Input Validation
**Purpose**: Ensure all required user inputs are complete and sufficient for AI analysis

**Validation Checks**:
- `product_name` format is valid (3-15 characters, alphabetic only)
- `problem_statement` is specific and actionable
- `product_idea` is relevant and addresses the problem
- `target_segments` contains detailed segment descriptions
- `known_competitors` lists comprehensive competitors and alternatives
- `capabilities` describes detailed product capabilities and requirements
- All inputs contain sufficient detail for meaningful synthesis
- No contradictions exist between problem, solution, segments, competitors, and capabilities

**Blocking Conditions**:
- Any required parameter is missing or empty
- Invalid product name format
- Generic or superficial content in any parameter
- Insufficient detail for meaningful synthesis
- Logical inconsistencies between any inputs

**Resolution**: Guide execution stops with clear error message specifying required parameter improvements

### Gate 2: POB Synthesis Completion
**Purpose**: Validate successful POB document creation with quality synthesis and research agenda

**Validation Checks**:
- POB document created successfully with complete User Input sections
- Problem-Opportunity Brief section contains coherent synthesis of user inputs
- Key assumptions requiring research clearly identified
- Research questions generated across all relevant categories
- Document follows POB artifact structure
- Agent execution completed without errors

**Blocking Conditions**:
- Agent execution failures during POB creation
- Missing required POB sections per artifact specification
- Incomplete or superficial opportunity synthesis
- Missing or inadequate research questions

**Resolution**: Repeat synthesis task with enhanced context or manual intervention

### Gate 3: User Review and Approval
**Purpose**: Obtain user approval of POB synthesis and research agenda

**Validation Checks**:
- User has reviewed complete POB document including synthesis and research questions
- User feedback on opportunity summary and research agenda quality
- If refinements requested: Specific areas for improvement identified
- User approval for POB finalization

**Blocking Conditions**:
- User has not reviewed POB document
- User requests substantial refinements to synthesis or research questions
- Unclear or insufficient refinement guidance

**Resolution**: Address user feedback and refine POB until approval obtained

### Gate 4: Finalization Control
**Purpose**: Ensure proper status transition and workflow completion

**Process**:
1. **Review Complete**: User has approved POB synthesis and research agenda
2. **Status Update**: Update POB status from "Draft" to "Final"
3. **Dashboard Update**: Update product dashboard with completion status
4. **Metadata Update**: Update completion date and status history
5. **Guide Completion**: Confirm successful IDEATE guide execution ready for RESEARCH phase

**Success Criteria**: POB status successfully updated to "Final" and guide execution complete

This structured approach ensures the IDEATE guide maintains proper control flow while reusing established artifact specifications and maintaining quality standards throughout the process.