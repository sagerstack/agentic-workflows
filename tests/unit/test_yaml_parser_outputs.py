"""
Tests for YAML parser support of US-002 Enhanced Step Outputs syntax.

Verifies that the YAML parser correctly handles the new outputs field
and maintains backward compatibility with existing workflow definitions.
"""

import pytest
from workflow_engine.infrastructure.parsers.yaml_parser import YamlParser
from workflow_engine.domain.models.step import OutputType
from workflow_engine.domain.exceptions import WorkflowDomainError


class TestYamlParserWithOutputs:
    """Test cases for YAML parser handling new outputs syntax."""

    @pytest.fixture
    def yaml_parser(self):
        """Create a YamlParser instance."""
        return YamlParser()

    def test_parse_workflow_with_new_outputs_syntax(self, yaml_parser):
        """Test parsing workflow with new outputs field."""
        yaml_content = """
name: "Test Workflow with Outputs"
inputs: []
settings:
  execution_mode: "single"
  max_iterations: 1

steps:
  - id: "generate_code"
    name: "Generate Python Code"
    prompt: "Create a Python script"
    agent: "claude_code"
    model: "claude-3-sonnet"
    outputs:
      - type: "raw-text"
        required: true
        description: "Execution summary"
      - type: "file"
        pattern: "*.py"
        required: true
        description: "Generated Python files"
      - type: "file"
        pattern: "docs/*.md"
        required: false
        description: "Optional documentation"

  - id: "test_code"
    name: "Test Generated Code"
    prompt: "Run tests on generated code"
    agent: "claude_code"
    model: "claude-3-sonnet"
    outputs:
      - type: "raw-text"
        required: true
        description: "Test results"
      - type: "file"
        pattern: "test_results.xml"
        required: false
        description: "Test output file"
"""

        workflow = yaml_parser.parse(yaml_content)

        assert workflow.name == "Test Workflow with Outputs"
        assert len(workflow.steps) == 2

        # Check first step outputs
        step1 = workflow.steps[0]
        assert step1.id == "generate_code"
        assert len(step1.outputs) == 3

        # Raw text output
        raw_output = step1.outputs[0]
        assert raw_output.type == OutputType.RAW_TEXT
        assert raw_output.required is True
        assert raw_output.description == "Execution summary"

        # Required file output
        file_output1 = step1.outputs[1]
        assert file_output1.type == OutputType.FILE
        assert file_output1.pattern == "*.py"
        assert file_output1.required is True
        assert file_output1.description == "Generated Python files"

        # Optional file output
        file_output2 = step1.outputs[2]
        assert file_output2.type == OutputType.FILE
        assert file_output2.pattern == "docs/*.md"
        assert file_output2.required is False
        assert file_output2.description == "Optional documentation"

        # Check second step outputs
        step2 = workflow.steps[1]
        assert step2.id == "test_code"
        assert len(step2.outputs) == 2

    def test_parse_workflow_with_minimal_outputs(self, yaml_parser):
        """Test parsing workflow with minimal output definitions."""
        yaml_content = """
name: "Minimal Outputs Workflow"
inputs: []
settings:
  execution_mode: "single"

steps:
  - id: "simple_step"
    name: "Simple Step"
    prompt: "Do something simple"
    agent: "claude_code"
    model: "claude-3-sonnet"
    outputs:
      - type: "file"
        pattern: "output.txt"
"""

        workflow = yaml_parser.parse(yaml_content)

        step = workflow.steps[0]
        assert len(step.outputs) == 1

        output = step.outputs[0]
        assert output.type == OutputType.FILE
        assert output.pattern == "output.txt"
        assert output.required is True  # Default value
        # Description might be None, that's acceptable

    def test_parse_workflow_without_outputs_field(self, yaml_parser):
        """Test that steps without outputs field get default raw text output."""
        yaml_content = """
name: "Legacy Workflow"
inputs: []
settings:
  execution_mode: "single"

steps:
  - id: "legacy_step"
    name: "Legacy Step"
    prompt: "Legacy prompt without outputs"
    agent: "claude_code"
    model: "claude-3-sonnet"
"""

        workflow = yaml_parser.parse(yaml_content)

        step = workflow.steps[0]
        assert len(step.outputs) == 1

        output = step.outputs[0]
        assert output.type == OutputType.RAW_TEXT
        assert output.required is True

    def test_parse_workflow_with_legacy_prompt_field(self, yaml_parser):
        """Test parsing workflow with legacy reusable_prompt field."""
        yaml_content = """
name: "Legacy Prompt Workflow"
inputs: []
settings:
  execution_mode: "single"

steps:
  - id: "legacy_prompt_step"
    name: "Legacy Prompt Step"
    reusable_prompt: "Legacy prompt field"
    agent: "claude_code"
    model: "claude-3-sonnet"
    outputs:
      - type: "raw-text"
        description: "Legacy step output"
"""

        workflow = yaml_parser.parse(yaml_content)

        step = workflow.steps[0]
        assert step.effective_prompt == "Legacy prompt field"
        assert step.prompt == "Legacy prompt field"
        assert step.reusable_prompt is None  # Should be cleared after validation

    def test_parse_workflow_with_both_prompt_fields(self, yaml_parser):
        """Test that new prompt field takes precedence over legacy field."""
        yaml_content = """
name: "Mixed Prompt Workflow"
inputs: []
settings:
  execution_mode: "single"

steps:
  - id: "mixed_prompt_step"
    name: "Mixed Prompt Step"
    prompt: "New prompt field"
    reusable_prompt: "Legacy prompt field"
    agent: "claude_code"
    model: "claude-3-sonnet"
"""

        workflow = yaml_parser.parse(yaml_content)

        step = workflow.steps[0]
        assert step.effective_prompt == "New prompt field"
        assert step.prompt == "New prompt field"
        assert step.reusable_prompt is None  # Should be cleared

    def test_parse_workflow_with_legacy_file_patterns(self, yaml_parser):
        """Test that legacy file_patterns coexist with new outputs."""
        yaml_content = """
name: "Legacy File Patterns Workflow"
inputs: []
settings:
  execution_mode: "single"

steps:
  - id: "mixed_step"
    name: "Mixed File Handling Step"
    prompt: "Generate files"
    agent: "claude_code"
    model: "claude-3-sonnet"
    file_patterns: ["*.py", "*.md"]
    file_search_dir: "/src"
    outputs:
      - type: "raw-text"
        description: "Execution summary"
      - type: "file"
        pattern: "generated/*.txt"
        required: false
"""

        workflow = yaml_parser.parse(yaml_content)

        step = workflow.steps[0]

        # Legacy fields should be preserved
        assert step.file_patterns == ["*.py", "*.md"]
        assert step.file_search_dir == "/src"

        # New outputs field should also work
        assert len(step.outputs) == 2
        assert step.outputs[0].type == OutputType.RAW_TEXT
        assert step.outputs[1].type == OutputType.FILE
        assert step.outputs[1].pattern == "generated/*.txt"

    def test_parse_workflow_invalid_output_type(self, yaml_parser):
        """Test parsing workflow with invalid output type."""
        yaml_content = """
name: "Invalid Output Type Workflow"
inputs: []
settings:
  execution_mode: "single"

steps:
  - id: "invalid_step"
    name: "Invalid Step"
    prompt: "Test prompt"
    agent: "claude_code"
    model: "claude-3-sonnet"
    outputs:
      - type: "invalid-type"
        description: "Invalid output type"
"""

        with pytest.raises(WorkflowDomainError, match="Workflow validation failed"):
            yaml_parser.parse(yaml_content)

    def test_parse_workflow_file_output_without_pattern(self, yaml_parser):
        """Test parsing workflow with file output missing pattern."""
        yaml_content = """
name: "Missing Pattern Workflow"
inputs: []
settings:
  execution_mode: "single"

steps:
  - id: "missing_pattern_step"
    name: "Missing Pattern Step"
    prompt: "Test prompt"
    agent: "claude_code"
    model: "claude-3-sonnet"
    outputs:
      - type: "file"
        required: true
        description: "File without pattern"
"""

        with pytest.raises(WorkflowDomainError, match="Workflow validation failed"):
            yaml_parser.parse(yaml_content)

    def test_parse_workflow_raw_text_with_pattern(self, yaml_parser):
        """Test parsing workflow with raw text output that has pattern (invalid)."""
        yaml_content = """
name: "Invalid Raw Text Workflow"
inputs: []
settings:
  execution_mode: "single"

steps:
  - id: "invalid_raw_text_step"
    name: "Invalid Raw Text Step"
    prompt: "Test prompt"
    agent: "claude_code"
    model: "claude-3-sonnet"
    outputs:
      - type: "raw-text"
        pattern: "*.txt"
        description: "Raw text with pattern"
"""

        with pytest.raises(WorkflowDomainError, match="Workflow validation failed"):
            yaml_parser.parse(yaml_content)

    def test_parse_workflow_duplicate_file_patterns(self, yaml_parser):
        """Test parsing workflow with duplicate file patterns."""
        yaml_content = """
name: "Duplicate Patterns Workflow"
inputs: []
settings:
  execution_mode: "single"

steps:
  - id: "duplicate_patterns_step"
    name: "Duplicate Patterns Step"
    prompt: "Test prompt"
    agent: "claude_code"
    model: "claude-3-sonnet"
    outputs:
      - type: "file"
        pattern: "*.py"
        description: "First Python files"
      - type: "file"
        pattern: "*.py"
        description: "Duplicate Python files"
"""

        with pytest.raises(WorkflowDomainError, match="Workflow validation failed"):
            yaml_parser.parse(yaml_content)

    def test_parse_workflow_complex_outputs_scenario(self, yaml_parser):
        """Test parsing a complex workflow with various output scenarios."""
        yaml_content = """
name: "Complex Outputs Workflow"
inputs: []
settings:
  execution_mode: "loop"
  max_iterations: 3

steps:
  - id: "analysis_step"
    name: "Code Analysis"
    prompt: "Analyze the codebase and generate reports"
    agent: "claude_code"
    model: "claude-3-sonnet"
    outputs:
      - type: "raw-text"
        required: true
        description: "Analysis summary"

  - id: "generation_step"
    name: "Code Generation"
    prompt: "Generate code based on analysis"
    agent: "claude_code"
    model: "claude-3-sonnet"
    outputs:
      - type: "raw-text"
        required: true
        description: "Generation log"
      - type: "file"
        pattern: "src/**/*.py"
        required: true
        description: "Generated Python source files"
      - type: "file"
        pattern: "tests/**/*.py"
        required: true
        description: "Generated test files"
      - type: "file"
        pattern: "docs/*.md"
        required: false
        description: "Optional documentation files"
      - type: "file"
        pattern: "config/*.json"
        required: false
        description: "Configuration files"

  - id: "validation_step"
    name: "Code Validation"
    prompt: "Validate generated code"
    agent: "gemini_cli"
    model: "gemini-pro"
    outputs:
      - type: "raw-text"
        required: true
        description: "Validation report"
      - type: "file"
        pattern: "validation.xml"
        required: false
        description: "Detailed validation report"
"""

        workflow = yaml_parser.parse(yaml_content)

        assert workflow.name == "Complex Outputs Workflow"
        assert len(workflow.steps) == 3

        # Analysis step
        analysis_step = workflow.steps[0]
        assert len(analysis_step.outputs) == 1
        assert analysis_step.outputs[0].type == OutputType.RAW_TEXT

        # Generation step (most complex)
        generation_step = workflow.steps[1]
        assert len(generation_step.outputs) == 5

        # Verify different output types and requirements
        raw_output = generation_step.outputs[0]
        assert raw_output.type == OutputType.RAW_TEXT
        assert raw_output.required is True

        src_files = generation_step.outputs[1]
        assert src_files.type == OutputType.FILE
        assert src_files.pattern == "src/**/*.py"
        assert src_files.required is True

        docs_files = generation_step.outputs[3]
        assert docs_files.type == OutputType.FILE
        assert docs_files.pattern == "docs/*.md"
        assert docs_files.required is False

        # Validation step
        validation_step = workflow.steps[2]
        assert validation_step.agent == "gemini_cli"
        assert len(validation_step.outputs) == 2