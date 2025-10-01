# Implementation Plan: Lightweight File Context System (US-008)

## Overview
- User Story: us-008-lightweight-file-context-system.md
- Status: Not Started
- Started: 2025-09-22
- Completed: {to be filled when done}

## Tasks

### 1. [x] Analysis and Planning
- [x] Analyze user story requirements and acceptance criteria
- [x] Identify affected components and modules
- [x] Plan test strategy (unit, integration and end-to-end testing) and test cases
- [x] Design architecture changes needed
- **AC Mapping**: All acceptance criteria
- **Dependencies**: None

### 2. [x] Core Context System Implementation
- [x] Create ContextFormat enum and StepContext model in step.py
- [x] Add context field to Step class with validation
- [x] Implement context validation logic for text and file formats
- [x] Add file existence and security validation
- **AC Mapping**: AC1 (Context Attribute Support), AC7 (Error Handling), AC8 (Security Validation)
- **Dependencies**: Task 1

### 3. [x] Context Processing Service
- [x] Create context processing service abstraction
- [x] Implement ContextProcessor interface
- [x] Create agent-specific context processors (Claude CLI, Gemini CLI, Cursor CLI)
- [x] Implement context formatting logic for each agent
- **AC Mapping**: AC2 (Text Context Format), AC3 (File Context Format), AC5 (Agent Compatibility)
- **Dependencies**: Task 2

### 4. [x] YAML Schema and Parser Updates
- [x] Update workflow parser to support context attribute
- [x] Add YAML schema validation for context configuration
- [x] Implement file path validation and security checks
- [x] Add context parsing logic to workflow parser
- **AC Mapping**: AC1 (Context Attribute Support), AC8 (Security Validation)
- **Dependencies**: Task 2

### 5. [x] Agent Integration - Claude CLI
- [x] Remove file content reading logic from Claude CLI agent (when context is used)
- [x] Integrate context processor into Claude CLI agent
- [x] Add @ file reference support for Claude CLI
- [x] Update command building logic to use context
- **AC Mapping**: AC3 (File Context Format), AC4 (Performance Improvement), AC5 (Agent Compatibility)
- **Dependencies**: Task 3

### 6. [ ] Agent Integration - Gemini CLI
- [ ] Enhance existing @ reference system with context support
- [ ] Integrate context processor into Gemini CLI agent
- [ ] Add text context support to Gemini CLI
- [ ] Optimize command argument building
- **AC Mapping**: AC2 (Text Context Format), AC3 (File Context Format), AC5 (Agent Compatibility)
- **Dependencies**: Task 3

### 7. [ ] Agent Integration - Cursor CLI
- [ ] Add context support to Cursor CLI rules-based system
- [ ] Integrate context processor into Cursor CLI agent
- [ ] Add @ reference support for Cursor CLI
- [ ] Enhance MCP integration for context handling
- **AC Mapping**: AC2 (Text Context Format), AC3 (File Context Format), AC5 (Agent Compatibility)
- **Dependencies**: Task 3

### 8. [ ] Backward Compatibility and Migration
- [ ] Maintain existing file_patterns functionality
- [ ] Add deprecation warnings for file_patterns usage
- [ ] Create migration utility functions
- [ ] Implement legacy support alongside new context system
- **AC Mapping**: AC6 (Backward Compatibility)
- **Dependencies**: Task 5, 6, 7

### 9. [ ] Testing Implementation
- [ ] Write unit tests for context models and validation
- [ ] Write unit tests for context processors
- [ ] Write integration tests for all agent context handling
- [ ] Write security tests for path validation and access control
- **AC Mapping**: All acceptance criteria
- **Dependencies**: Task 8

### 10. [ ] Performance Validation and Benchmarks
- [ ] Create performance benchmarks comparing file_patterns vs context
- [ ] Measure memory usage improvements
- [ ] Test with large files and many files scenarios
- [ ] Validate 90%+ performance improvement target
- **AC Mapping**: AC4 (Performance Improvement)
- **Dependencies**: Task 9

### 11. [ ] Documentation and Final Validation
- [ ] Update documentation with context usage examples
- [ ] Document migration path from file_patterns
- [ ] Validate all acceptance criteria are met
- [ ] Run full test suite and ensure passing
- [ ] Perform final compliance audit
- **AC Mapping**: All acceptance criteria
- **Dependencies**: Task 10