# Problem–Opportunity Brief Artifact

## Purpose & Overview

The Problem–Opportunity Brief (POB) serves as the foundational document in the product development workflow, transforming user-provided problem statements and product ideas into structured opportunity assessments. The POB captures user inputs, synthesizes them into a coherent brief, and generates intelligent research questions for subsequent market research activities.

### Key Objectives
- **User Input Capture**: Document user's understanding of problem, target segments, competitors, and solution capabilities
- **Opportunity Synthesis**: Provide coherent summary and identify key assumptions requiring validation
- **Market Research Foundation**: Generate context-aware research questions and priority areas
- **Research Agenda**: Create intelligent research framework for comprehensive market analysis

### Integration Points
- **Input to**: Market Research process via RESEARCH command
- **Created by**: IDEATE command execution
- **References**: Market Research Directive for research prioritization

## POB Template Structure

```markdown
# Problem–Opportunity Brief

## Metadata
| Field | Value |
|-------|-------|
| ID | POB-### |
| Title | [Descriptive title of opportunity] |
| Product Name | [single-word-product-name] |
| Created | YYYY-MM-DD HH:mm:ss |
| Status | Draft / Final |
| Status History | [Date: Status - Reason for change] |

## User Inputs

### Problem Statement (User Input)
- **Core problem description**: User's understanding of the fundamental problem
- **Who is impacted**: User's perspective on affected users and stakeholders  
- **Problem context**: Supporting evidence and market context from user's knowledge
- **Urgency and scope**: User's assessment of problem significance and market reach

### Target Segments (User Input)
- **Primary target segment**: Detailed characteristics of main user segment
- **Secondary/tertiary segments**: Additional segments if identified by user
- **User assumptions about segment size and behavior**: Market size estimates and behavioral patterns
- **Key persona insights**: User's understanding of target user characteristics and needs

### Known Competitors & Alternatives (User Input)
- **Direct competitors**: Companies/products user is aware of that solve similar problems
- **Indirect alternatives and substitutes**: Different approaches users know about
- **User's perception of competitive positioning**: How user sees current market landscape
- **Gaps identified in current solutions**: Shortcomings user has observed in existing offerings

### High Level Capabilities (User Input)
- **Core product capabilities**: Essential functionality user envisions
- **Key features or functionality areas**: Major feature categories and capabilities
- **User experience expectations**: Interface, usability, and experience requirements
- **Technical capabilities or constraints**: Technology requirements or limitations user is aware of
- **Integration requirements or preferences**: Systems, platforms, or services requiring integration
- **Platform or delivery method preferences**: Web, mobile, API, on-premise, cloud preferences

## Problem-Opportunity Brief

### Summary
[Synthesized view of the problem, solution, and market opportunity based on user inputs]

### Key Assumptions Requiring Research
[Critical assumptions embedded in user inputs that need validation]

## Research Agenda

### Research Focus Areas
[Priority areas for market research based on gaps in user knowledge]

### Open Research Questions

#### Market Gap & Opportunity Validation
- [Context-specific questions about market reality and gaps]

#### Solution Landscape Analysis
- [Questions about existing solutions and alternatives]

#### Competitive Intelligence Requirements
- [Questions about key competitors and competitive positioning]

#### Product-Problem Fit Assessment
- [Questions about solution effectiveness and gaps]

#### Target Audience Validation
- [Questions about audience fit and user validation needs]

#### Capability & Feature Prioritization
- [Questions about essential capabilities and feature importance]

#### Strategic Roadmap & Go-to-Market
- [Questions about scaling strategy and market entry approach]

#### Product-Specific Research Priorities
- [Additional questions unique to this product context]

*Note: These questions should be intelligently generated based on the specific product context and user inputs, providing a comprehensive research agenda for the RESEARCH command.*

## Change Log
| Date | Author | Summary | Sections Affected | Reason |
|------|--------|---------|------------------|--------|
| YYYY-MM-DD HH:mm:ss | Product Manager | Initial POB creation | All sections | IDEATE command execution |
| YYYY-MM-DD HH:mm:ss | Product Manager | [Specific changes made] | [Affected sections] | [Reason for change] |

*Note: Change Log tracks POB evolution and refinement decisions*
```


---

*This POB artifact structure provides the foundation for systematic opportunity synthesis while maintaining clear separation between user inputs and research preparation, ensuring intelligent and comprehensive market research agenda creation.*