# Product Process Flow: Operational Implementation Guide

## Document Overview & Purpose

This document provides the detailed operational procedures that bridge the strategic workflow (`product-workflow.md`) with the artifact system (`product-artifacts.md`). It defines how workflow stages translate into artifact operations, validation procedures, automation rules, and integration systems.

**Audience**: Product teams, AI agents, system integrators, development teams
**Scope**: Operational implementation of product management lifecycle
**Integration**: Complements workflow strategy and artifact specifications

### Document Relationships
- **product-workflow.md**: Strategic stages and methodology (the "WHAT")
- **product-artifacts.md**: Document structures and templates (the "STRUCTURE") 
- **process-flow.md**: Operational procedures and automation (the "HOW")
- **product-dashboard.md**: Status tracking and progress visibility (the "WHERE WE ARE")

## Workflow-to-Artifact Integration

### Stage-to-Artifact Mapping

#### **Stage 1-2: Discovery & Market Research**
**Workflow Stages**: Discovery & Ideation → Market Research & Strategic Planning
**Artifact Flow**:
```
POB (Draft) → POB (Go/No-Go) → MR (Draft) → MR (Final)
```
**Control Gates**:
- POB basic validation must pass before Go status
- Research questions must be defined before market research
- MR completion triggers OKR creation
- Market validation evidence required for stage progression

#### **Stage 3: Product Requirements Definition** 
**Workflow Stage**: Product Requirements Definition
**Artifact Flow**:
```
OKR (Draft) → [Market Research Input] → OKR (Final) → PRD (Draft) → PRD (Final)
```
**Control Gates**:
- OKR must incorporate market research insights
- PRD must reference parent OKR ID in metadata
- MVP scope must be clearly defined before Final status

#### **Stage 4+: MVP Development Cycles**
**Workflow Stage**: MVP Iteration Pattern (Planning → Development → Learning)
**Artifact Flow**:
```
Epic (Draft) → Epic (Final) → User Stories (Draft) → User Stories (Final) → 
GitHub Issues Created → PRD Updated with MVP Results
```
**Control Gates**:
- Epic must map to OKR objectives
- User stories require acceptance criteria before In Progress
- GitHub issues auto-created when stories reach In Progress
- PRD MVP Results section updated after each iteration

### Status Transition Integration

#### **Artifact Status Lifecycle**
```
Draft → Final
  ↓       ↓
Create → Complete
```

#### **Status Transition Rules**
**Draft → Final**:
- All Open Questions answered and marked complete
- Required metadata fields completed
- Content completion verified
- Dependencies resolved or documented
- Validation criteria met
- For User Stories: GitHub issue created and linked
- Cross-reference integrity maintained

**Any Status → Blocked**:
- Dependency issues preventing progress
- Requires documented reason and resolution plan
- Escalation procedure triggered
- Can return to Draft when unblocked

### Living PRD Evolution Pattern

#### **MVP Completion Integration**
When an MVP iteration completes, the following automated updates occur:
1. **PRD MVP Results Section**: Basic completion status and reference links added
2. **Product Dashboard**: Detailed results, metrics, and analysis updated
3. **Next MVP Scope**: New iteration defined in PRD based on learnings
4. **Cross-References**: Epic and story artifacts linked to completed MVP

**PRD MVP Results Format** (Simple reference only):
```markdown
## MVP Results
### MVP1: Technical Validation → ✅ Completed 2024-01-15
- Success Criteria: Met
- Related Epics: [EPIC-001](link), [EPIC-002](link) 
- Detailed Results: See [Product Dashboard](link)

### MVP2: Market Validation → 🔄 In Progress
- Target Completion: 2024-02-15
- Related Epics: [EPIC-003](link), [EPIC-004](link)
- Current Status: See [Product Dashboard](link)
```

## Control Gates & Validation Framework

### Gate Validation Criteria

#### **Problem-Solution Fit Gate** (Stage 1-2)
**Validation Requirements**:
- POB demonstrates clear problem with supporting evidence
- Market research validates problem significance
- Solution approach has market potential
**Automated Checks**:
- POB and MR artifacts reach Final status
- Open Questions completion verified
**Human Validation**:
- Stakeholder review of problem evidence
- Market opportunity assessment approval

#### **Product-Vision Alignment Gate** (Stage 3)
**Validation Requirements**:
- OKR objectives align with business strategy
- PRD captures complete product vision
- MVP1 scope provides meaningful validation
**Automated Checks**:
- OKR-PRD cross-reference validation
- MVP scope completeness verification
**Human Validation**:
- Strategic alignment confirmation
- MVP scope approval

#### **MVP Success Validation Gate** (Each MVP)
**Validation Requirements**:
- Success criteria achievement verified
- Learning objectives satisfied
- Strategic alignment maintained
**Automated Checks**:
- Success metrics comparison against targets
- Epic completion status verification
**Human Validation**:
- Results interpretation and next steps approval
- Strategic direction confirmation

### Quality Checkpoints

#### **Template Compliance Validation**
**Automated Checks**:
- Required sections present and complete
- Metadata format compliance
- Naming convention adherence
- File structure validation

#### **Content Quality Validation**
**Manual Review Points**:
- Strategic alignment verification
- Business value assessment
- Technical feasibility review
- Risk and dependency analysis

#### **Cross-Reference Integrity**
**Automated Validation**:
- Parent-child relationships verified
- Reference links functional
- ID format compliance
- Dependency chain validation

## GitHub Integration & Development Workflow

### Simple GitHub Integration Process

#### **Story Final → GitHub Issue Creation**
**Trigger**: User Story status changes to "Final"
**Process Flow**:
```
User Story: Draft → Final
        ↓
GitHub Issue Created
        ↓
Development Work
        ↓
GitHub Issue Closed
        ↓
Story Marked "Implemented"
        ↓
Dashboard Updated
```

#### **Issue Creation Process**
**When**: Story reaches "Final" status
**Actions**:
1. Validate story has acceptance criteria
2. Generate GitHub issue with story details
3. Apply labels: story ID, epic ID, priority
4. Link issue URL back to story artifact
5. Update story metadata with GitHub issue reference

#### **Issue Title Format**
```
[STR-001] User Registration - Implementation
[STR-015] Payment Gateway Integration - Implementation
```

#### **Issue Description Template**
```markdown
## User Story
As a [persona], I want [capability], so that [outcome].

## Acceptance Criteria
- [ ] Given/When/Then criterion 1
- [ ] Given/When/Then criterion 2
- [ ] Given/When/Then criterion 3

## Technical Requirements
[From story Technical Implementation section]

## Definition of Done
- [ ] Code reviewed and approved
- [ ] Tests written and passing
- [ ] Documentation updated
- [ ] Acceptance criteria verified

## Related Artifacts
- **Epic**: [EPIC-001](link)
- **PRD**: [PRD-001](link)
- **Story Document**: [str-user-registration.md](link)
```

### Implementation Tracking

#### **Issue Completion Detection**
**When**: GitHub issue is closed/completed
**Process**:
1. System detects GitHub issue closure
2. Story status updated to "Implemented"
3. Implementation completion date recorded
4. Product dashboard updated
5. Epic progress recalculated

#### **Story Implementation States**
- **Final**: Story ready for development, GitHub issue created
- **Implemented**: GitHub issue closed, development complete

#### **Synchronization Rules**
**GitHub Status Changes**:
- Monitor GitHub webhook events
- Update corresponding story artifact status
- Update epic progress percentages
- Update product dashboard
- Trigger notifications (Slack/Discord)

**Artifact Status Changes**:
- Update GitHub issue status
- Apply appropriate labels
- Update issue description if needed
- Log status change in issue comments

#### **Conflict Resolution**
**Principle**: GitHub status takes precedence
**Process**:
1. Detect status mismatch between GitHub and artifact
2. Log conflict with timestamp and details
3. Update artifact status to match GitHub
4. Notify product team of automatic resolution
5. Escalate to manual review if pattern persists

## Manual Process Management

### Artifact Updates

#### **Epic-to-PRD Integration**
**When**: New epic reaches Final status
**Manual Process**:
1. Add epic to PRD Epic Requirements section
2. Update epic reference links
3. Update PRD change log with epic addition

#### **Story-to-Epic Integration**
**When**: New story reaches Final status
**Manual Process**:
1. Add story to epic User Stories List
2. Update epic progress tracking
3. Update product dashboard

#### **Dashboard Maintenance**
**Regular Updates**:
- Update story implementation status when GitHub issues close
- Recalculate epic progress based on implemented stories
- Track milestone completion
- Maintain cross-reference integrity

## Validation Rules & Compliance

### Data Consistency Validation

#### **ID Format Validation**
**Rules**:
- POB IDs: `POB-001`, `POB-002`, etc.
- OKR IDs: `OKR-001`, `OKR-002`, etc.
- PRD IDs: `PRD-001`, `PRD-002`, etc.
- Epic IDs: `EPIC-001`, `EPIC-002`, etc.
- Story IDs: `STR-001`, `STR-002`, etc.

**Validation Process**:
1. Parse artifact metadata for ID field
2. Verify format matches convention
3. Check for ID uniqueness across project
4. Flag violations for manual correction

#### **Required Field Validation**
**Metadata Requirements**:
- All artifacts must have complete metadata tables
- Status field must be valid value
- Created date in YYYY-MM-DD HH:mm:ss format
- Cross-references must be valid artifact IDs

#### **File Path Validation**
**Rules**:
- File names must match naming conventions
- Folder structure must follow specifications
- No duplicate file names across project
- Case sensitivity compliance

### Status Consistency Validation

#### **Status Transition Validation**
**Valid Transitions**:
- Draft → Final ✅
- Any Status → Blocked ✅
- Blocked → Draft ✅
- Final → Draft ❌ (requires new version)

#### **Open Questions Validation**
**Rules**:
- Status cannot change to Final until all Open Questions answered
- Questions must have responses and be marked [x] answered
- New questions can be added at any status
- Question resolution tracked in status history

#### **Dependency Validation**
**Requirements**:
- Blocked status requires documented dependencies
- Dependencies must reference valid artifacts or external systems
- Resolution plan required for blocked items
- Escalation triggers after 72 hours blocked

### Content Validation

#### **User Story Requirements**
**Minimum Standards**:
- At least 3 acceptance criteria
- Story points assigned (Fibonacci scale)
- All Open Questions answered before In Progress
- Technical implementation section completed

#### **Epic Requirements**
**Minimum Standards**:
- Epic goals clearly defined
- User stories list with status tracking
- Success criteria measurable
- Dependencies documented

#### **PRD Requirements**
**Minimum Standards**:
- Parent OKR reference valid
- MVP scope clearly defined
- Epic requirements section populated
- Success metrics aligned with OKR key results

## Error Handling & Recovery

### Failed Validation Procedures

#### **Template Compliance Failures**
**Detection**: Automated validation on artifact save
**Response**:
1. Block status transition
2. Generate detailed error report
3. Notify artifact owner
4. Provide correction guidance
5. Retry validation after fixes

#### **Cross-Reference Failures**
**Detection**: Continuous integrity checking
**Response**:
1. Flag broken references
2. Attempt automatic resolution
3. Generate integrity report
4. Escalate to manual review
5. Update reference or mark as broken

### Conflict Resolution Processes

#### **Status Mismatch Resolution**
**GitHub vs Artifact Conflicts**:
1. Detect mismatch through webhook monitoring
2. Log conflict details and context
3. Apply GitHub-precedence rule
4. Update artifact status automatically
5. Notify team of resolution
6. Track patterns for system improvement

#### **Concurrent Edit Conflicts**
**Multiple Users Editing Same Artifact**:
1. Detect concurrent modifications
2. Create backup of both versions
3. Flag conflict for manual resolution
4. Provide diff view for comparison
5. Require explicit conflict resolution
6. Log resolution for audit trail

### Recovery from Blocked States

#### **Automatic Recovery Triggers**
**Dependency Resolution**:
- Monitor external dependency status
- Auto-unblock when dependencies resolved
- Notify stakeholders of status change
- Resume automated workflows

#### **Manual Intervention Required**
**Escalation Procedures**:
1. 24 hours blocked → Team notification
2. 72 hours blocked → Manager escalation
3. 1 week blocked → Stakeholder review
4. 2 weeks blocked → Process review

#### **Rollback Procedures**
**When Recovery Fails**:
1. Identify last known good state
2. Create rollback plan
3. Execute rollback with approval
4. Document rollback reasons
5. Implement prevention measures

## Status Tracking & Progress Management

## Product Dashboard Management

### Dashboard Structure & Purpose
Each product maintains a `product-dashboard.md` file providing real-time visibility into:
- **Current Status**: Workflow stage, MVP iteration, active epic/stories
- **Progress Tracking**: Stage completion, MVP progress, epic/story status
- **Team Operations**: Sprint planning, velocity, blockers, next actions
- **Stakeholder Communication**: Milestones, achievements, timeline updates

### Key Update Triggers

#### **Stage Transitions**
- **POB Final** → Update to "Market Research & Strategic Planning" stage
- **MR/OKR Final** → Update to "Product Requirements" stage  
- **PRD Final** → Update to "MVP Development Cycles" stage

#### **Artifact Status Changes**
- **Epic Draft → Final** → Add to Epic Progress table
- **Story Draft → Final** → Add to Active Stories, create GitHub issue
- **GitHub Issue Closed** → Mark story "Implemented", update epic progress
- **Epic Complete** → Update completion status, check MVP criteria

#### **MVP & Sprint Management**
- **MVP Start** → Initialize MVP tracking, set objectives
- **MVP Complete** → Mark complete, update achievements, plan next
- **Sprint Planning** → Update active stories, set sprint goals
- **Sprint End** → Calculate metrics, update velocity, plan next

### Responsibilities
- **Product Manager**: Stage progress, MVP tracking, strategic milestones
- **Product Owner**: Epic/story status, sprint planning, GitHub integration
- **Dev Team**: Implementation status, sprint progress, blocker updates
- **System**: GitHub issue creation/closure detection, link validation

### Update Frequency
- **Real-time**: Story status, GitHub issues, blockers
- **Daily**: Sprint progress, active work, capacity
- **Weekly**: MVP assessment, epic forecasting, stakeholder communication
- **Milestone**: Stage transitions, MVP completion, strategic progress

#### **Update Frequency Guidelines**
**Real-time Updates** (as events occur):
- Story status changes (Draft → Final → Implemented)
- GitHub issue creation and closure
- Epic completion status
- Blocker identification and resolution

**Daily Updates**:
- Active stories progress
- Sprint completion percentage
- Team capacity and velocity
- Immediate next actions

**Weekly Updates**:
- MVP progress assessment
- Epic completion forecasting
- Stakeholder communication log
- Risk and opportunity identification

**Milestone Updates**:
- Stage transition completions
- MVP iteration results
- Strategic objective progress
- Success criteria achievement

#### **Manual Update Procedures**
**Human-Required Updates**:
- MVP objectives and success criteria definition
- Strategic milestone achievement confirmation
- Stakeholder feedback integration
- Timeline adjustments and scope changes

### Progress Calculation Logic

#### **Epic Progress Calculation**
```
Epic Progress = (Completed Stories / Total Stories) × 100%
Status Logic:
- 0% = Draft
- 1-99% = In Progress  
- 100% = Complete
```

#### **MVP Progress Calculation**
```
MVP Progress = Weighted Average of Epic Progress
Weight = Epic Story Points / Total MVP Story Points
```

#### **Overall Product Progress**
```
Product Progress = Current MVP Progress + (Completed MVPs × MVP Weight)
Stage Progress = Artifacts Completed / Total Stage Artifacts
```

### Integration Points with Artifact System

#### **Cross-Reference Updates**
**Dashboard Links to Artifacts**:
- All IDs link to actual artifact files
- Status changes update both systems
- Progress calculations based on artifact status
- Historical tracking preserved in artifacts

#### **GitHub Integration Impact**
**GitHub Status → Dashboard Flow**:
1. GitHub webhook received
2. Story artifact status updated
3. Epic progress recalculated
4. MVP progress updated
5. Dashboard refresh triggered
6. Notifications sent to stakeholders

## Monitoring & Reporting

### Process Metrics & KPIs

#### **Workflow Efficiency Metrics**
- Average time per workflow stage
- Bottleneck identification (longest stage durations)
- Rework frequency (Final → Draft transitions)
- Gate passage success rates

#### **Quality Metrics**
- Validation failure rates by artifact type
- Cross-reference integrity scores
- Template compliance percentages
- Open Questions resolution time

#### **Team Performance Metrics**
- Story completion velocity
- Epic delivery predictability
- MVP success rate against criteria
- Stakeholder satisfaction scores

### Artifact Quality Dashboards

#### **Real-Time Quality Monitoring**
**Template Compliance Dashboard**:
- Compliance percentage by artifact type
- Most common violation patterns
- Trend analysis over time
- Team-specific compliance rates

**Cross-Reference Integrity Dashboard**:
- Broken reference counts
- Reference completion percentages
- Orphaned artifact detection
- Relationship mapping visualization

### Progress Tracking & Reporting

#### **Executive Summary Reports**
**Weekly Progress Report**:
- Product status overview
- MVP progress and milestones
- Key achievements and blockers
- Upcoming decisions and approvals

**Monthly Strategic Review**:
- OKR progress against key results
- Market feedback integration
- Strategic pivot recommendations
- Resource allocation optimization

#### **Team Operational Reports**
**Daily Standup Data**:
- Active stories and progress
- Blocked items requiring attention
- GitHub integration status
- Immediate next actions

**Sprint Planning Support**:
- Ready stories backlog
- Capacity planning data
- Dependency impact analysis
- Risk assessment summaries

### Continuous Improvement Feedback Loops

#### **Process Optimization**
**Data-Driven Improvements**:
- Bottleneck analysis and resolution
- Automation opportunity identification
- Validation rule refinement
- Integration efficiency optimization

#### **Quality Enhancement**
**Template and Standard Updates**:
- Common violation pattern analysis
- Template clarity improvements
- Validation rule adjustments
- Best practice documentation updates

#### **Team Experience Optimization**
**User Experience Improvements**:
- Workflow friction point identification
- Tool integration enhancements
- Notification optimization
- Dashboard usability improvements

---

## Integration with Existing Documents

This process flow document operationalizes the strategic framework defined in `product-workflow.md` and implements the structured approach specified in `product-artifacts.md`. It provides the detailed "how" that enables teams to execute the strategic "what" using the structured "templates" effectively.

**Key Integration Points**:
- All workflow stages map to specific operational procedures
- All artifact templates are operationalized with validation rules
- All strategic gates are implemented with automated and manual checkpoints
- All tracking and reporting connects to the strategic objectives

This creates a comprehensive, executable system for transforming product ideas into successful market outcomes through systematic, measurable processes.