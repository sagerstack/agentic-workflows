"""
Tests for US-008 Context System YAML parsing and validation.

Tests cover YAML parsing of workflow files with context attributes,
validation of context configurations, and error handling for invalid context.
"""

import pytest
import yaml
from pydantic import ValidationError

from workflow_engine.infrastructure.parsers.yaml_parser import YamlParser
from workflow_engine.domain.models.step import StepContext, ContextFormat
from workflow_engine.domain.exceptions import WorkflowDomainError


class TestContextYamlParsing:
    """Test cases for YAML parsing with context attributes."""

    def setup_method(self):
        """Set up test fixtures."""
        self.parser = YamlParser()

    def test_parse_workflow_with_text_context(self):
        """Test parsing workflow with text format context."""
        yaml_content = """
name: "Test Workflow"
inputs: []
settings:
  execution_mode: "single"
  max_iterations: 1
steps:
  - id: "test_step"
    name: "Test Step"
    prompt: "Analyze the code"
    agent: "claude_cli"
    model: "claude-3-sonnet"
    context:
      format: "text"
      content: "Focus on security and performance best practices"
"""

        workflow = self.parser.parse(yaml_content)

        assert workflow.name == "Test Workflow"
        assert len(workflow.steps) == 1

        step = workflow.steps[0]
        assert step.context is not None
        assert step.context.format == ContextFormat.TEXT
        assert "security and performance" in step.context.content

    def test_parse_workflow_with_file_context(self):
        """Test parsing workflow with file format context."""
        yaml_content = """
name: "Test Workflow"
inputs: []
settings:
  execution_mode: "single"
  max_iterations: 1
steps:
  - id: "test_step"
    name: "Test Step"
    prompt: "Review the files"
    agent: "claude_cli"
    model: "claude-3-sonnet"
    context:
      format: "file"
      content: "src/main.py,tests/test_main.py,docs/api.md"
"""

        workflow = self.parser.parse(yaml_content)

        assert workflow.name == "Test Workflow"
        assert len(workflow.steps) == 1

        step = workflow.steps[0]
        assert step.context is not None
        assert step.context.format == ContextFormat.FILE
        assert "src/main.py" in step.context.content
        assert "tests/test_main.py" in step.context.content
        assert "docs/api.md" in step.context.content

    def test_parse_workflow_without_context(self):
        """Test parsing workflow without context (should be None)."""
        yaml_content = """
name: "Test Workflow"
inputs: []
settings:
  execution_mode: "single"
  max_iterations: 1
steps:
  - id: "test_step"
    name: "Test Step"
    prompt: "Simple analysis"
    agent: "claude_cli"
    model: "claude-3-sonnet"
"""

        workflow = self.parser.parse(yaml_content)

        assert workflow.name == "Test Workflow"
        assert len(workflow.steps) == 1

        step = workflow.steps[0]
        assert step.context is None

    def test_parse_workflow_with_context_and_legacy_file_patterns(self):
        """Test parsing workflow with both context and legacy file_patterns."""
        yaml_content = """
name: "Test Workflow"
inputs: []
settings:
  execution_mode: "single"
  max_iterations: 1
steps:
  - id: "test_step"
    name: "Test Step"
    prompt: "Analyze both sources"
    agent: "claude_cli"
    model: "claude-3-sonnet"
    context:
      format: "file"
      content: "new_file.py"
    file_patterns:
      - "*.py"
      - "*.md"
"""

        workflow = self.parser.parse(yaml_content)

        assert workflow.name == "Test Workflow"
        assert len(workflow.steps) == 1

        step = workflow.steps[0]
        # Both should coexist
        assert step.context is not None
        assert step.context.content == "new_file.py"
        assert step.file_patterns == ["*.py", "*.md"]

    def test_parse_workflow_with_multiple_steps_different_contexts(self):
        """Test parsing workflow with multiple steps having different context types."""
        yaml_content = """
name: "Multi-Step Workflow"
inputs: []
settings:
  execution_mode: "single"
  max_iterations: 1
steps:
  - id: "text_step"
    name: "Text Step"
    prompt: "Analyze with instructions"
    agent: "claude_cli"
    model: "claude-3-sonnet"
    context:
      format: "text"
      content: "Focus on error handling"
  - id: "file_step"
    name: "File Step"
    prompt: "Review files"
    agent: "gemini_cli"
    model: "gemini-pro"
    context:
      format: "file"
      content: "src/utils.py,tests/test_utils.py"
  - id: "no_context_step"
    name: "No Context Step"
    prompt: "Simple task"
    agent: "cursor_cli"
    model: "gpt-4"
"""

        workflow = self.parser.parse(yaml_content)

        assert workflow.name == "Multi-Step Workflow"
        assert len(workflow.steps) == 3

        # Text context step
        text_step = workflow.steps[0]
        assert text_step.context is not None
        assert text_step.context.format == ContextFormat.TEXT
        assert "error handling" in text_step.context.content

        # File context step
        file_step = workflow.steps[1]
        assert file_step.context is not None
        assert file_step.context.format == ContextFormat.FILE
        assert "src/utils.py" in file_step.context.content

        # No context step
        no_context_step = workflow.steps[2]
        assert no_context_step.context is None


class TestContextYamlValidation:
    """Test cases for YAML validation with context attributes."""

    def setup_method(self):
        """Set up test fixtures."""
        self.parser = YamlParser()

    def test_parse_workflow_with_invalid_context_format(self):
        """Test parsing workflow with invalid context format."""
        yaml_content = """
name: "Test Workflow"
inputs: []
settings:
  execution_mode: "single"
  max_iterations: 1
steps:
  - id: "test_step"
    name: "Test Step"
    prompt: "Test"
    agent: "claude_cli"
    model: "claude-3-sonnet"
    context:
      format: "invalid_format"
      content: "Some content"
"""

        with pytest.raises(WorkflowDomainError):
            self.parser.parse(yaml_content)

    def test_parse_workflow_with_empty_context_content(self):
        """Test parsing workflow with empty context content."""
        yaml_content = """
name: "Test Workflow"
inputs: []
settings:
  execution_mode: "single"
  max_iterations: 1
steps:
  - id: "test_step"
    name: "Test Step"
    prompt: "Test"
    agent: "claude_cli"
    model: "claude-3-sonnet"
    context:
      format: "text"
      content: ""
"""

        with pytest.raises(WorkflowDomainError):
            self.parser.parse(yaml_content)

    def test_parse_workflow_with_missing_context_format(self):
        """Test parsing workflow with missing context format."""
        yaml_content = """
name: "Test Workflow"
inputs: []
settings:
  execution_mode: "single"
  max_iterations: 1
steps:
  - id: "test_step"
    name: "Test Step"
    prompt: "Test"
    agent: "claude_cli"
    model: "claude-3-sonnet"
    context:
      content: "Some content"
"""

        with pytest.raises(WorkflowDomainError):
            self.parser.parse(yaml_content)

    def test_parse_workflow_with_missing_context_content(self):
        """Test parsing workflow with missing context content."""
        yaml_content = """
name: "Test Workflow"
inputs: []
settings:
  execution_mode: "single"
  max_iterations: 1
steps:
  - id: "test_step"
    name: "Test Step"
    prompt: "Test"
    agent: "claude_cli"
    model: "claude-3-sonnet"
    context:
      format: "text"
"""

        with pytest.raises(WorkflowDomainError):
            self.parser.parse(yaml_content)

    def test_parse_workflow_with_extra_context_fields(self):
        """Test parsing workflow with extra context fields."""
        yaml_content = """
name: "Test Workflow"
inputs: []
settings:
  execution_mode: "single"
  max_iterations: 1
steps:
  - id: "test_step"
    name: "Test Step"
    prompt: "Test"
    agent: "claude_cli"
    model: "claude-3-sonnet"
    context:
      format: "text"
      content: "Valid content"
      extra_field: "Should not be allowed"
"""

        with pytest.raises(WorkflowDomainError):
            self.parser.parse(yaml_content)

    def test_parse_workflow_with_whitespace_only_context_content(self):
        """Test parsing workflow with whitespace-only context content."""
        yaml_content = """
name: "Test Workflow"
inputs: []
settings:
  execution_mode: "single"
  max_iterations: 1
steps:
  - id: "test_step"
    name: "Test Step"
    prompt: "Test"
    agent: "claude_cli"
    model: "claude-3-sonnet"
    context:
      format: "text"
      content: "   "
"""

        with pytest.raises(WorkflowDomainError):
            self.parser.parse(yaml_content)


class TestContextYamlEdgeCases:
    """Test edge cases for context YAML parsing."""

    def setup_method(self):
        """Set up test fixtures."""
        self.parser = YamlParser()

    def test_parse_workflow_with_context_file_single_entry(self):
        """Test parsing file context with single file."""
        yaml_content = """
name: "Test Workflow"
inputs: []
settings:
  execution_mode: "single"
  max_iterations: 1
steps:
  - id: "test_step"
    name: "Test Step"
    prompt: "Review single file"
    agent: "claude_cli"
    model: "claude-3-sonnet"
    context:
      format: "file"
      content: "single_file.py"
"""

        workflow = self.parser.parse(yaml_content)
        step = workflow.steps[0]

        assert step.context is not None
        assert step.context.format == ContextFormat.FILE
        assert step.context.content == "single_file.py"

    def test_parse_workflow_with_context_file_spaces_in_names(self):
        """Test parsing file context with files that have spaces."""
        yaml_content = """
name: "Test Workflow"
inputs: []
settings:
  execution_mode: "single"
  max_iterations: 1
steps:
  - id: "test_step"
    name: "Test Step"
    prompt: "Review files with spaces"
    agent: "claude_cli"
    model: "claude-3-sonnet"
    context:
      format: "file"
      content: "file with spaces.py,another file.py"
"""

        workflow = self.parser.parse(yaml_content)
        step = workflow.steps[0]

        assert step.context is not None
        assert step.context.format == ContextFormat.FILE
        assert "file with spaces.py" in step.context.content
        assert "another file.py" in step.context.content

    def test_parse_workflow_with_multiline_text_context(self):
        """Test parsing text context with multiline content."""
        yaml_content = """
name: "Test Workflow"
inputs: []
settings:
  execution_mode: "single"
  max_iterations: 1
steps:
  - id: "test_step"
    name: "Test Step"
    prompt: "Analyze with detailed instructions"
    agent: "claude_cli"
    model: "claude-3-sonnet"
    context:
      format: "text"
      content: |
        Additional instructions:
        1. Focus on security vulnerabilities
        2. Check for performance bottlenecks
        3. Validate error handling patterns
        4. Review documentation completeness
"""

        workflow = self.parser.parse(yaml_content)
        step = workflow.steps[0]

        assert step.context is not None
        assert step.context.format == ContextFormat.TEXT
        assert "Additional instructions:" in step.context.content
        assert "security vulnerabilities" in step.context.content
        assert "performance bottlenecks" in step.context.content