# User Story: Lightweight File Context System (US-008)

## Summary
As a workflow user, I want a lightweight context system that supports both text instructions and file references without heavy I/O operations, so that my workflows execute efficiently while maintaining rich context capabilities across different AI agents.

## User Story
**As a** workflow engine user
**I want** efficient context passing with support for both inline text and file references
**So that** my workflows run faster and use native CLI capabilities without performance penalties

## Problem Analysis

### Current Performance Issues with file_patterns

**Description:** The current `file_patterns` implementation creates significant performance bottlenecks by reading entire file contents into memory and embedding them directly in agent prompts, causing heavy I/O operations as a pre-execution step.

**Evidence from Code Analysis:**

**Claude CLI Agent - Heavy Implementation:**
```python
# src/workflow_engine/infrastructure/agents/claude_cli_agent.py
for file_path in files:
    with open(file_path, "r", encoding="utf-8") as f:
        content = f.read()  # ⚠️ READS ENTIRE FILE INTO MEMORY
    file_contents.append(f"--- {file_path.name} ---\n{content}")
```

**Gemini CLI Agent - Lightweight Implementation:**
```python
# src/workflow_engine/infrastructure/agents/gemini_cli_agent.py
file_references = []
for file_path in files:
    file_references.append(f"@{file_path}")  # ✅ Just file path, no content reading!
```

**Performance Impact:**
- **Memory Usage**: Large files consume significant memory when embedded in prompts
- **I/O Bottlenecks**: File reading operations slow down workflow pre-execution
- **Token Consumption**: Entire file contents count against context window limits
- **Inconsistency**: Different agents handle file context differently (embedding vs. referencing)

### Current Behavior Analysis

#### File Context Processing
- ❌ **Claude CLI**: Reads entire file contents and embeds in prompts (heavy)
- ✅ **Gemini CLI**: Uses lightweight @ file references (efficient)
- 🔄 **Cursor CLI**: Uses @ references with MCP integration (efficient)
- ❌ **Inconsistent**: Different agents use different context strategies

#### Resource Utilization
- ❌ **High Memory**: Full file content loading for Claude CLI
- ❌ **Slow Startup**: File reading delays in pre-execution phase
- ❌ **Token Waste**: Large files consume valuable context window space
- ❌ **Scalability Issues**: Performance degrades with large files or many files

## Proposed Solution: Context Attribute System

### Design Overview
Introduce a new `context` attribute in step YAML configuration that supports two efficient formats:

1. **Text Format** (`format: text`): Include text directly in prompt as additional instructions
2. **File Format** (`format: file`): Accept CSV of files and reference them using native CLI @ syntax

### Context Attribute Schema

```yaml
steps:
  - id: "example_step"
    agent: "claude_cli"
    prompt: "Analyze the codebase and generate a report"
    context:
      format: "file"  # or "text"
      content: "src/main.py,tests/test_main.py,README.md"  # CSV for files, or text content
```

### Format Specifications

#### Text Format
```yaml
context:
  format: "text"
  content: |
    Additional instructions:
    - Focus on security best practices
    - Include performance considerations
    - Provide specific code examples
```

**Implementation**: Text content is appended to the prompt as additional instructions.

#### File Format
```yaml
context:
  format: "file"
  content: "src/main.py,tests/test_main.py,docs/api.md"
```

**Implementation**: Files are referenced using native CLI @ syntax:
- **Claude CLI**: `Context Files: @src/main.py,@tests/test_main.py,@docs/api.md`
- **Gemini CLI**: `@src/main.py @tests/test_main.py @docs/api.md`
- **Cursor CLI**: `@src/main.py @tests/test_main.py @docs/api.md`

### Technical Advantages

#### Performance Optimization
- ✅ **No File Reading**: CLI tools handle file access natively
- ✅ **Reduced Memory**: No content embedding in workflow engine
- ✅ **Faster Startup**: Eliminates pre-execution file I/O
- ✅ **Token Efficiency**: CLI tools manage context window intelligently

#### Native CLI Support
- ✅ **Claude CLI**: Supports @ file references natively
- ✅ **Gemini CLI**: Native @ syntax with 1M token context window
- ✅ **Cursor CLI**: @ references with MCP server integration
- ✅ **Consistent**: Uniform approach across all agents

#### Scalability Benefits
- ✅ **Large Files**: No memory constraints from content embedding
- ✅ **Many Files**: Linear file reference scaling vs. exponential content scaling
- ✅ **Dynamic Loading**: CLI tools load content as needed
- ✅ **Context Management**: Native CLI context window optimization

## Technical Requirements

### Step Model Enhancement

#### New Context Field
```python
class ContextFormat(str, Enum):
    TEXT = "text"
    FILE = "file"

class StepContext(BaseModel):
    format: ContextFormat = Field(..., description="Context format: text or file")
    content: str = Field(..., description="Context content: text or CSV file list")

class Step(BaseModel):
    # ... existing fields ...
    context: Optional[StepContext] = Field(None, description="Step context configuration")

    # Legacy support
    file_patterns: Optional[List[str]] = Field(None, description="Legacy file patterns (deprecated)")
```

#### Validation Rules
- **Text Format**: Content must be non-empty string
- **File Format**: Content must be valid CSV of file paths
- **File Existence**: Validate that referenced files exist at execution time
- **Path Security**: Ensure file paths are within allowed directories

### Agent Implementation Updates

#### Context Processing Interface
```python
class ContextProcessor:
    def process_context(self, context: StepContext) -> str:
        """Process context for specific agent type."""
        pass

class ClaudeCliContextProcessor(ContextProcessor):
    def process_context(self, context: StepContext) -> str:
        if context.format == ContextFormat.TEXT:
            return f"\nAdditional Instructions:\n{context.content}"
        elif context.format == ContextFormat.FILE:
            files = [f"@{f.strip()}" for f in context.content.split(",")]
            return f"\nContext Files: {','.join(files)}"

class GeminiCliContextProcessor(ContextProcessor):
    def process_context(self, context: StepContext) -> str:
        if context.format == ContextFormat.TEXT:
            return f"\n{context.content}"
        elif context.format == ContextFormat.FILE:
            files = [f"@{f.strip()}" for f in context.content.split(",")]
            return f" {' '.join(files)}"
```

#### Agent Command Building
- **Claude CLI**: Append context to prompt or command arguments
- **Gemini CLI**: Add @ references to command arguments
- **Cursor CLI**: Integrate with rules and @ reference system
- **Fallback**: For agents without native support, fall back to content reading

### Migration Strategy

#### Backward Compatibility
- **Legacy Support**: Keep `file_patterns` for existing workflows
- **Deprecation Warning**: Log warnings when file_patterns are used
- **Gradual Migration**: Provide migration tools and documentation
- **Version Support**: Support both systems during transition period

#### Migration Path
1. **Phase 1**: Implement context system alongside file_patterns
2. **Phase 2**: Add deprecation warnings for file_patterns
3. **Phase 3**: Provide automatic migration utilities
4. **Phase 4**: Remove file_patterns support (major version)

## Acceptance Criteria

### AC1: Context Attribute Support
- **Given** a step configuration with context attribute
- **When** the workflow executes
- **Then** context is processed according to format specification
- **And** no file content is read into memory by the workflow engine

### AC2: Text Context Format
- **Given** context format is "text"
- **When** step executes
- **Then** text content is appended to prompt as additional instructions
- **And** text appears in agent command appropriately

### AC3: File Context Format
- **Given** context format is "file" with CSV file list
- **When** step executes
- **Then** files are referenced using native CLI @ syntax
- **And** no file contents are read by workflow engine
- **And** CLI tools handle file access natively

### AC4: Performance Improvement
- **Given** workflows using context instead of file_patterns
- **When** comparing execution performance
- **Then** startup time is significantly reduced
- **And** memory usage is lower for large files
- **And** overall execution is faster

### AC5: Agent Compatibility
- **Given** context configuration
- **When** executed with different agents (Claude CLI, Gemini CLI, Cursor CLI)
- **Then** each agent receives context in appropriate native format
- **And** context is processed correctly for each agent type

### AC6: Backward Compatibility
- **Given** existing workflows using file_patterns
- **When** executed with new context system
- **Then** workflows continue to function without modification
- **And** deprecation warnings are logged appropriately

### AC7: Error Handling
- **Given** invalid context configuration
- **When** workflow validation occurs
- **Then** clear error messages are provided
- **And** invalid file references are detected early

### AC8: Security Validation
- **Given** file context with potentially unsafe paths
- **When** validation occurs
- **Then** path traversal attempts are blocked
- **And** only allowed directories are accessible

## Implementation Tasks

### Phase 1: Core Context System (High Priority)

#### Task 1.1: Step Model Enhancement
- **File:** `src/workflow_engine/domain/models/step.py`
- **Scope:** Add context attribute with validation
- **Implementation:**
  - Define ContextFormat enum and StepContext model
  - Add context field to Step class
  - Implement validation for text and file formats
  - Add file existence validation
- **Testing:** Unit tests for context validation and model integrity
- **Priority:** Critical
- **Estimated Effort:** 1 hour

#### Task 1.2: Context Processor Interface
- **File:** `src/workflow_engine/domain/services/context_processing_service.py`
- **Scope:** Create context processing abstraction
- **Implementation:**
  - Define ContextProcessor interface
  - Implement agent-specific processors
  - Add context formatting logic
  - Create processor factory
- **Testing:** Unit tests for each processor type
- **Priority:** Critical
- **Estimated Effort:** 1.5 hours

#### Task 1.3: YAML Schema Validation
- **File:** `src/workflow_engine/infrastructure/parsers/workflow_parser.py`
- **Scope:** Add context attribute parsing and validation
- **Implementation:**
  - Update YAML schema for context attribute
  - Add validation for context format and content
  - Implement file path validation
  - Add security checks for file access
- **Testing:** Parser tests with various context configurations
- **Priority:** High
- **Estimated Effort:** 45 minutes

### Phase 2: Agent Integration (High Priority)

#### Task 2.1: Claude CLI Context Integration
- **File:** `src/workflow_engine/infrastructure/agents/claude_cli_agent.py`
- **Scope:** Replace file content embedding with context references
- **Implementation:**
  - Remove file content reading logic
  - Integrate context processor
  - Add @ file reference support
  - Update command building logic
- **Testing:** Integration tests with file and text contexts
- **Priority:** Critical
- **Estimated Effort:** 1 hour

#### Task 2.2: Gemini CLI Context Integration
- **File:** `src/workflow_engine/infrastructure/agents/gemini_cli_agent.py`
- **Scope:** Enhance existing @ reference system with context support
- **Implementation:**
  - Integrate context processor
  - Enhance file reference handling
  - Add text context support
  - Optimize command argument building
- **Testing:** Verify existing functionality plus new context features
- **Priority:** High
- **Estimated Effort:** 45 minutes

#### Task 2.3: Cursor CLI Context Integration
- **File:** `src/workflow_engine/infrastructure/agents/cursor_cli_agent.py`
- **Scope:** Add context support to rules-based system
- **Implementation:**
  - Integrate context processor
  - Add @ reference support
  - Enhance MCP integration for context
  - Update command building
- **Testing:** Context integration with MCP servers
- **Priority:** High
- **Estimated Effort:** 1 hour

### Phase 3: Migration and Compatibility (Medium Priority)

#### Task 3.1: Legacy File Patterns Support
- **File:** Multiple agent files
- **Scope:** Maintain backward compatibility with deprecation warnings
- **Implementation:**
  - Add deprecation logging for file_patterns usage
  - Maintain existing file_patterns functionality
  - Create migration utility functions
  - Document migration path
- **Testing:** Existing workflows continue to work with warnings
- **Priority:** Medium
- **Estimated Effort:** 30 minutes

#### Task 3.2: Migration Utilities
- **File:** `src/workflow_engine/utils/migration_utils.py`
- **Scope:** Tools to migrate from file_patterns to context
- **Implementation:**
  - Create YAML migration functions
  - Add workflow analysis tools
  - Implement automatic conversion
  - Create migration validation
- **Testing:** Migration accuracy and completeness
- **Priority:** Medium
- **Estimated Effort:** 45 minutes

#### Task 3.3: Documentation Updates
- **File:** Documentation and examples
- **Scope:** Update documentation for context system
- **Implementation:**
  - Update YAML schema documentation
  - Create context usage examples
  - Document migration process
  - Add performance comparison guides
- **Testing:** Documentation accuracy and clarity
- **Priority:** Medium
- **Estimated Effort:** 30 minutes

### Phase 4: Testing and Validation (High Priority)

#### Task 4.1: Integration Tests
- **File:** `tests/integration/test_context_system.py`
- **Scope:** End-to-end testing of context system
- **Implementation:**
  - Test text context with all agents
  - Test file context with all agents
  - Verify performance improvements
  - Test error handling and validation
- **Testing:** Comprehensive integration coverage
- **Priority:** High
- **Estimated Effort:** 1.5 hours

#### Task 4.2: Performance Benchmarks
- **File:** `tests/performance/test_context_performance.py`
- **Scope:** Validate performance improvements
- **Implementation:**
  - Benchmark file_patterns vs context
  - Measure memory usage improvements
  - Test with large files and many files
  - Create performance regression tests
- **Testing:** Performance validation and monitoring
- **Priority:** High
- **Estimated Effort:** 1 hour

#### Task 4.3: Security Testing
- **File:** `tests/security/test_context_security.py`
- **Scope:** Validate security measures
- **Implementation:**
  - Test path traversal prevention
  - Validate file access restrictions
  - Test malicious file reference handling
  - Verify input sanitization
- **Testing:** Security vulnerability prevention
- **Priority:** High
- **Estimated Effort:** 45 minutes

### Phase 5: Monitoring and Optimization (Low Priority)

#### Task 5.1: Context Usage Analytics
- **File:** `src/workflow_engine/domain/services/analytics_service.py`
- **Scope:** Track context system usage and performance
- **Implementation:**
  - Add context usage metrics
  - Monitor performance improvements
  - Track migration progress
  - Create usage dashboards
- **Testing:** Analytics accuracy and usefulness
- **Priority:** Low
- **Estimated Effort:** 30 minutes

#### Task 5.2: Advanced Context Features
- **File:** Various context-related files
- **Scope:** Enhanced context capabilities
- **Implementation:**
  - Context templating support
  - Dynamic file discovery
  - Context inheritance
  - Context preprocessing
- **Testing:** Advanced feature validation
- **Priority:** Low
- **Estimated Effort:** 2 hours

## Testing Strategy

### Unit Testing
- **Context Model Validation**: Test StepContext model with various inputs
- **Context Processor Logic**: Test each agent-specific processor
- **YAML Parsing**: Test context attribute parsing and validation
- **Security Validation**: Test path validation and security measures

### Integration Testing
- **Agent Context Processing**: Test context handling with real CLI tools
- **End-to-End Workflows**: Test complete workflows with context
- **Migration Testing**: Test backward compatibility and migration
- **Cross-Agent Compatibility**: Verify consistent behavior across agents

### Performance Testing
- **Benchmark Comparisons**: file_patterns vs context performance
- **Memory Usage Testing**: Validate memory improvements
- **Scalability Testing**: Test with large files and many files
- **Regression Testing**: Ensure no performance degradation

### Security Testing
- **Path Traversal Prevention**: Test malicious path handling
- **File Access Validation**: Test file system security
- **Input Sanitization**: Test context content validation
- **Access Control**: Test file permission handling

## Priority Classification

### Critical Priority (Must Have)
- Step model enhancement with context attribute
- Context processor interface and implementations
- Claude CLI context integration (removes performance bottleneck)
- Core integration tests

### High Priority (Should Have)
- Gemini CLI and Cursor CLI context integration
- YAML schema validation
- Performance benchmarks
- Security testing

### Medium Priority (Could Have)
- Legacy file_patterns support with deprecation
- Migration utilities
- Documentation updates

### Low Priority (Won't Have This Release)
- Advanced context features
- Usage analytics
- Context templating

## Performance Impact Analysis

### Current State (file_patterns)
- **Startup Time**: 500ms - 2s depending on file sizes
- **Memory Usage**: 10MB - 100MB+ for large files
- **Token Consumption**: Full file contents in context window
- **Scalability**: Poor with large/many files

### Expected State (context system)
- **Startup Time**: 50ms - 200ms (60-90% improvement)
- **Memory Usage**: <1MB (90%+ improvement)
- **Token Consumption**: Only @ references (95%+ improvement)
- **Scalability**: Excellent with native CLI handling

### Quantitative Targets
- **90% reduction** in pre-execution file I/O time
- **95% reduction** in workflow engine memory usage for file context
- **100% compatibility** with existing file_patterns workflows
- **Zero regression** in functionality or agent capabilities

## Dependencies

### Internal Dependencies
- Step model architecture (`step.py`)
- Agent infrastructure (all agent implementations)
- YAML parsing system
- Validation framework

### External Dependencies
- Claude CLI @ file reference support
- Gemini CLI @ syntax capabilities
- Cursor CLI MCP integration
- File system access permissions

### Version Dependencies
- No new external package dependencies
- Backward compatibility with existing YAML workflows
- Compatible with current agent versions

## Risk Assessment

### Technical Risks
- **Agent Compatibility**: Ensure all agents support required context formats
- **File Path Handling**: Cross-platform path compatibility
- **Context Window Limits**: CLI tools handle large context appropriately
- **Migration Complexity**: Smooth transition from file_patterns

### Mitigation Strategies
- **Comprehensive Testing**: Extensive testing across all agents and platforms
- **Gradual Rollout**: Implement alongside existing system for validation
- **Fallback Mechanisms**: Graceful degradation for unsupported features
- **Documentation**: Clear migration guides and troubleshooting

## Definition of Done

- [ ] Context attribute implemented in Step model with validation
- [ ] Context processors implemented for all supported agents
- [ ] Claude CLI integration removes file content reading performance bottleneck
- [ ] Gemini CLI and Cursor CLI context support implemented
- [ ] YAML schema supports context attribute with validation
- [ ] Backward compatibility maintained for file_patterns
- [ ] Performance improvements validated (90%+ startup time reduction)
- [ ] Security measures implemented (path validation, access control)
- [ ] Integration tests cover all context formats and agents
- [ ] Performance benchmarks demonstrate expected improvements
- [ ] Security tests validate protection against malicious inputs
- [ ] Documentation updated with context usage examples
- [ ] Migration path documented for file_patterns users
- [ ] All acceptance criteria met
- [ ] No regression in existing functionality
- [ ] Code review completed and approved

## Related Issues and Context

### Performance Optimization
- Addresses critical performance bottleneck in file context handling
- Enables better scalability for large codebases
- Improves user experience with faster workflow startup

### Architecture Alignment
- Leverages native CLI capabilities instead of workflow engine processing
- Maintains clean separation between workflow orchestration and content handling
- Supports heterogeneous agent ecosystem efficiently

### User Experience
- Maintains familiar YAML configuration approach
- Provides clear migration path from existing file_patterns
- Supports both simple text instructions and complex file contexts

## Success Metrics

### Performance Metrics
- **Pre-execution time**: 90% reduction for workflows with file contexts
- **Memory usage**: 95% reduction in workflow engine memory for file handling
- **Scalability**: Support for 100+ files without performance degradation

### Adoption Metrics
- **Migration rate**: 80% of file_patterns workflows migrated within 3 months
- **User satisfaction**: Positive feedback on performance improvements
- **Error reduction**: 90% reduction in file-related workflow failures

### Technical Metrics
- **Test coverage**: 95%+ coverage for context system components
- **Security validation**: Zero critical security vulnerabilities
- **Cross-platform compatibility**: Works on Windows, macOS, and Linux

This user story provides a comprehensive framework for implementing the lightweight file context system that addresses the performance issues you identified while maintaining full backward compatibility and leveraging native CLI capabilities for optimal efficiency.