# Epic Artifact

## Purpose & Overview

The Epic artifact defines outcome-focused capabilities that group related user stories and establish clear business value delivery. Epics serve as the bridge between strategic MVP planning and implementable user stories, ensuring that development work advances strategic objectives while maintaining user-centered focus.

### Key Objectives
- **Capability Definition**: Define outcome-focused capabilities that deliver measurable business value
- **Story Grouping**: Organize related user stories around common business outcomes
- **Strategic Alignment**: Ensure epic development advances OKR objectives and MVP goals
- **Value Framework**: Establish clear success criteria and measurement approach

### Integration Points
- **Input from**: MVP iteration planning and epic themes via PLAN command
- **Created by**: PLAN command with business-analyst persona
- **Contains**: User stories that implement epic capabilities
- **Feeds into**: Development planning and implementation via user stories

## Epic Template Structure

```markdown
# Epic: {epic-name}

## Metadata
| Field | Value |
|-------|-------|
| ID | EPIC-### |
| Title | [Descriptive epic title] |
| MVP Reference | MVP-### |
| PRD Reference | PRD-### |
| OKR Objective | [Connected OKR objective] |
| Created | YYYY-MM-DD HH:mm:ss |
| Status | Draft / In Progress / Review / Final |
| Status History | [Date: Status - Reason for change] |

## Epic Overview
- **Epic Purpose**: Clear statement of epic business value and user outcome
- **Strategic Context**: Connection to MVP objectives and OKR strategic goals
- **Business Value**: Expected business impact and user value delivery
- **Success Definition**: High-level definition of epic success and completion criteria

## Epic Description
**Capability Statement**: [Clear description of the capability being delivered]
**User Impact**: [How this epic improves user experience or workflow]
**Business Impact**: [Business value and strategic importance]
**Strategic Alignment**: [Connection to specific OKR objectives and MVP goals]

## Epic Goals

### Primary Goal
**Goal Statement**: [Primary epic goal and outcome]
**Success Criteria**: [Specific, measurable success criteria]
**User Outcome**: [Expected user behavior change or improvement]
**Business Outcome**: [Expected business impact or metric improvement]

### Secondary Goals
**Goal 2**: [Secondary epic goal and expected outcome]
**Goal 3**: [Additional epic goal and expected outcome]

### Success Metrics
| Metric | Target Value | Measurement Method | Data Source | Review Frequency |
|--------|--------------|-------------------|-------------|------------------|
| [Primary metric] | [Target] | [Method] | [Source] | [Frequency] |
| [Secondary metric] | [Target] | [Method] | [Source] | [Frequency] |
| [User metric] | [Target] | [Method] | [Source] | [Frequency] |

## User Stories List

### Story Portfolio Overview
| ID | Title | Status | Priority | Complexity | GitHub Issue | Business Value |
|----|-------|--------|----------|------------|--------------|----------------|
| STR-### | [Story title] | Draft | Must-have | 5 SP | - | [Value description] |
| STR-### | [Story title] | Draft | Should-have | 3 SP | - | [Value description] |
| STR-### | [Story title] | Draft | Could-have | 8 SP | - | [Value description] |

### Story Breakdown Strategy
- **Must-Have Stories**: Core stories essential for epic completion
- **Should-Have Stories**: Important stories that enhance epic value
- **Could-Have Stories**: Nice-to-have stories for future consideration
- **Story Dependencies**: Dependencies between stories and sequencing requirements

### Story Development Status
- **Total Stories**: [Number of stories in epic]
- **Completed Stories**: [Number of completed stories]
- **In Progress Stories**: [Number of stories in development]
- **Blocked Stories**: [Number of blocked stories with reasons]

## Epic Scope & Boundaries

### In-Scope for Epic
**Core Functionality**:
- [Core capability or feature 1]
- [Core capability or feature 2]
- [Core capability or feature 3]

**User Experience**:
- [User experience elements included]
- [User workflow components covered]
- [Interface and interaction requirements]

**Business Requirements**:
- [Business process requirements included]
- [Business rule implementation]
- [Operational requirements for epic]

### Out-of-Scope for Epic
**Deferred Capabilities**:
- [Capabilities explicitly deferred to future epics]
- [Advanced functionality postponed]
- [Features excluded from current epic scope]

**Technical Limitations**:
- [Technical capabilities deferred]
- [Advanced technical requirements excluded]
- [Integration complexity postponed]

### Epic Boundaries
- **Functional Boundaries**: [Clear boundaries of epic functional scope]
- **Technical Boundaries**: [Technical scope limitations and constraints]
- **Business Boundaries**: [Business process scope and limitations]

## Dependencies & Prerequisites

### Epic Dependencies
| Dependency | Type | Impact | Owner | Status | Resolution Timeline |
|------------|------|--------|-------|--------|-------------------|
| [Dependency 1] | [Type] | [Impact] | [Owner] | [Status] | [Timeline] |
| [Dependency 2] | [Type] | [Impact] | [Owner] | [Status] | [Timeline] |

### External Dependencies
- **System Dependencies**: External systems or services required
- **Data Dependencies**: Data sources or data availability requirements
- **Team Dependencies**: Other teams or resources required for completion
- **Technology Dependencies**: Technology stack or infrastructure requirements

### Internal Dependencies
- **Other Epics**: Dependencies on other epics within same MVP
- **Technical Prerequisites**: Technical work required before epic start
- **Business Prerequisites**: Business decisions or approvals required
- **Resource Prerequisites**: Team members or skills required

## Success Criteria & Acceptance

### Epic-Level Success Criteria
**Primary Success Criteria**:
- [Criterion 1]: [Specific, measurable criteria for epic success]
- [Criterion 2]: [User behavior or outcome criteria]
- [Criterion 3]: [Business impact or metric criteria]

**Secondary Success Criteria**:
- [Criterion 4]: [Additional success measure]
- [Criterion 5]: [Quality or performance criteria]

### Epic Acceptance Criteria
- **Functional Acceptance**: [Functional requirements for epic completion]
- **User Experience Acceptance**: [UX quality and usability criteria]
- **Performance Acceptance**: [Performance and reliability criteria]
- **Business Acceptance**: [Business value and outcome criteria]

### Definition of Done (Epic Level)
- [ ] All must-have user stories completed and accepted
- [ ] Epic success criteria validated and measured
- [ ] User acceptance testing completed successfully
- [ ] Epic documentation and knowledge transfer complete
- [ ] Business stakeholder sign-off obtained
- [ ] Epic retrospective and lessons learned captured

## Risk Assessment & Mitigation

### High-Priority Risks
**Risk 1: [Risk Description]**
- **Probability**: [High/Medium/Low]
- **Impact**: [High/Medium/Low]
- **Mitigation Strategy**: [Strategy to address risk]
- **Contingency Plan**: [Backup plan if risk materializes]
- **Owner**: [Risk owner and monitoring responsibility]

**Risk 2: [Risk Description]**
- **Probability**: [High/Medium/Low]
- **Impact**: [High/Medium/Low]
- **Mitigation Strategy**: [Strategy to address risk]
- **Contingency Plan**: [Backup plan if risk materializes]
- **Owner**: [Risk owner and monitoring responsibility]

### Risk Monitoring
- **Risk Review Frequency**: [How often risks will be reviewed]
- **Risk Escalation Criteria**: [Conditions triggering risk escalation]
- **Risk Mitigation Tracking**: [How mitigation progress will be tracked]

## Total Complexity & Effort Estimation

### Complexity Breakdown
| Story Category | Story Count | Total Story Points | Complexity Level |
|----------------|-------------|-------------------|------------------|
| Must-Have | [Count] | [Points] | [High/Medium/Low] |
| Should-Have | [Count] | [Points] | [High/Medium/Low] |
| Could-Have | [Count] | [Points] | [High/Medium/Low] |
| **Total** | **[Total Count]** | **[Total Points]** | **[Overall Level]** |

### Effort Estimation
- **Development Effort**: [Estimated development time]
- **Testing Effort**: [Estimated testing and QA time]
- **Integration Effort**: [Estimated integration and deployment time]
- **Total Epic Effort**: [Total estimated effort for epic completion]

### Capacity Planning
- **Team Capacity**: [Available team capacity for epic]
- **Timeline Estimate**: [Estimated timeline for epic completion]
- **Resource Requirements**: [Team members and skills required]
- **Bottleneck Identification**: [Potential bottlenecks and mitigation]

## Technical Considerations

### Technical Architecture
- **Architecture Overview**: [High-level technical architecture for epic]
- **Technology Stack**: [Technologies and frameworks involved]
- **Integration Points**: [External systems and API integrations]
- **Data Model**: [Data model and database considerations]

### Technical Constraints
- **Performance Requirements**: [Performance and scalability requirements]
- **Security Requirements**: [Security and compliance considerations]
- **Platform Constraints**: [Platform-specific limitations or requirements]
- **Technical Debt**: [Technical debt considerations and mitigation]

### Quality Standards
- **Code Quality**: [Code quality standards and review requirements]
- **Testing Standards**: [Testing coverage and quality requirements]
- **Documentation Standards**: [Technical documentation requirements]
- **Deployment Standards**: [Deployment and operational requirements]

## User Experience Framework

### User Journey
- **Primary User Journey**: [Main user journey supported by epic]
- **User Touchpoints**: [Key user interaction points and interfaces]
- **Experience Goals**: [User experience objectives and quality criteria]
- **Usability Requirements**: [Usability and accessibility requirements]

### Design Considerations
- **Design Principles**: [Design principles and guidelines for epic]
- **Interface Requirements**: [User interface and interaction requirements]
- **Responsive Design**: [Multi-device and responsive design considerations]
- **Accessibility**: [Accessibility standards and inclusive design requirements]

## Open Questions
| Question | Priority | Research Method | Success Criteria | Owner | Timeline |
|----------|----------|-----------------|------------------|-------|----------|
| [Question requiring resolution] | High | [Resolution approach] | [Success criteria] | [Owner] | [Timeline] |
| [Epic assumption needing validation] | Medium | [Validation method] | [Validation criteria] | [Owner] | [Timeline] |
| [Technical uncertainty requiring research] | Medium | [Research approach] | [Resolution criteria] | [Owner] | [Timeline] |

*Note: Open Questions capture epic uncertainties requiring resolution during development*

## Change Log
| Date | Author | Summary | Sections Affected | Reason |
|------|--------|---------|------------------|--------|
| YYYY-MM-DD HH:mm:ss | Business Analyst | Initial epic creation | All sections | Epic planning and breakdown |
| YYYY-MM-DD HH:mm:ss | Business Analyst | [Specific changes made] | [Affected sections] | [Reason for change] |

*Note: Change Log tracks epic evolution and planning decisions*
```

## Section Specifications

### Epic Overview Section
**Purpose**: Establish comprehensive epic context and business value
**Content Requirements**:
- Clear epic purpose and business value statement
- Strategic alignment with MVP objectives and OKR goals
- Expected user and business impact
- Success definition and completion criteria

### User Stories List Section
**Purpose**: Organize and track all user stories within epic scope
**Content Requirements**:
- Complete story portfolio with status and priority
- Story breakdown strategy and development approach
- Complexity estimates and business value assessment
- Dependencies and sequencing requirements

### Success Criteria Section
**Purpose**: Define measurable epic success and acceptance criteria
**Content Requirements**:
- Specific, measurable success metrics with targets
- Epic-level acceptance criteria and definition of done
- User outcome and business impact criteria
- Quality and performance standards

## Compliance Rules

### Required Fields
- **All metadata fields**: ID, Title, MVP Reference, PRD Reference, OKR Objective, Created date, Status
- **Epic Overview**: Epic purpose, strategic context, business value, success definition
- **User Stories List**: Complete story portfolio with status and priority
- **Success Criteria**: Measurable success metrics and acceptance criteria
- **Dependencies**: Epic dependencies and prerequisites identification

### Content Quality Standards
- **Strategic Alignment**: Clear connection to MVP objectives and OKR goals
- **Business Value**: Compelling business value and user impact definition
- **Story Organization**: Logical story grouping and prioritization
- **Success Measurement**: Comprehensive and measurable success criteria

### Template Adherence
- **Section Structure**: All sections must be present in specified order
- **Content Format**: Follow specified content guidelines for each section
- **Cross-References**: Ensure consistency with MVP planning and strategic direction
- **Professional Standards**: Maintain business analysis and product management standards

---

*This Epic artifact structure provides comprehensive capability definition while organizing user stories around business outcomes and maintaining strategic alignment with MVP objectives and OKR goals.*