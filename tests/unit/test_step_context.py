"""
Comprehensive tests for US-008 Lightweight File Context System functionality.

Tests cover the new ContextFormat enum, StepContext model, enhanced Step model with context field,
and integration with the existing domain architecture.
"""

import pytest
from pydantic import ValidationError

from workflow_engine.domain.models.step import (
    Step,
    StepContext,
    ContextFormat,
    AgentType
)


class TestContextFormat:
    """Test cases for the ContextFormat enum."""

    def test_context_format_values(self):
        """Test that ContextFormat enum has correct values."""
        assert ContextFormat.TEXT == "text"
        assert ContextFormat.FILE == "file"

    def test_context_format_string_conversion(self):
        """Test that ContextFormat can be created from strings."""
        assert ContextFormat("text") == ContextFormat.TEXT
        assert ContextFormat("file") == ContextFormat.FILE


class TestStepContext:
    """Test cases for the StepContext model."""

    def test_step_context_text_format_creation(self):
        """Test creating a text format context."""
        context = StepContext(
            format=ContextFormat.TEXT,
            content="Additional instructions for the agent"
        )

        assert context.format == ContextFormat.TEXT
        assert context.content == "Additional instructions for the agent"

    def test_step_context_file_format_creation(self):
        """Test creating a file format context."""
        context = StepContext(
            format=ContextFormat.FILE,
            content="src/main.py,tests/test_main.py,README.md"
        )

        assert context.format == ContextFormat.FILE
        assert context.content == "src/main.py,tests/test_main.py,README.md"

    def test_step_context_empty_content_validation(self):
        """Test that empty content is rejected."""
        with pytest.raises(ValidationError):
            StepContext(
                format=ContextFormat.TEXT,
                content=""
            )

    def test_step_context_whitespace_content_validation(self):
        """Test that whitespace-only content is rejected."""
        with pytest.raises(ValidationError):
            StepContext(
                format=ContextFormat.TEXT,
                content="   "
            )

    def test_step_context_file_format_csv_validation(self):
        """Test file format content validation for proper CSV format."""
        # Valid CSV should work
        context = StepContext(
            format=ContextFormat.FILE,
            content="file1.py,file2.py,file3.py"
        )
        assert context.content == "file1.py,file2.py,file3.py"

        # Single file should work
        context = StepContext(
            format=ContextFormat.FILE,
            content="single_file.py"
        )
        assert context.content == "single_file.py"

    def test_step_context_file_format_path_security_validation(self):
        """Test that potentially unsafe file paths are handled appropriately."""
        # These should be allowed but flagged during file validation
        context = StepContext(
            format=ContextFormat.FILE,
            content="../parent/file.py,./local/file.py"
        )
        assert context.content == "../parent/file.py,./local/file.py"


class TestStepWithContext:
    """Test cases for Step model with context functionality."""

    def test_step_with_text_context(self):
        """Test step with text format context."""
        context = StepContext(
            format=ContextFormat.TEXT,
            content="Focus on performance and security best practices"
        )

        step = Step(
            id="test_step",
            name="Test Step",
            prompt="Analyze the codebase",
            agent=AgentType.CLAUDE_CLI,
            model="claude-3-sonnet",
            context=context
        )

        assert step.context is not None
        assert step.context.format == ContextFormat.TEXT
        assert "performance and security" in step.context.content

    def test_step_with_file_context(self):
        """Test step with file format context."""
        context = StepContext(
            format=ContextFormat.FILE,
            content="src/main.py,tests/test_main.py,docs/api.md"
        )

        step = Step(
            id="test_step",
            name="Test Step",
            prompt="Review the files and generate a report",
            agent=AgentType.CLAUDE_CLI,
            model="claude-3-sonnet",
            context=context
        )

        assert step.context is not None
        assert step.context.format == ContextFormat.FILE
        assert "src/main.py" in step.context.content

    def test_step_without_context(self):
        """Test that steps can be created without context (should be None)."""
        step = Step(
            id="test_step",
            name="Test Step",
            prompt="Simple prompt without context",
            agent=AgentType.CLAUDE_CLI,
            model="claude-3-sonnet"
        )

        assert step.context is None

    def test_step_with_context_and_legacy_file_patterns(self):
        """Test that context and legacy file_patterns can coexist."""
        context = StepContext(
            format=ContextFormat.FILE,
            content="new_file.py,another_file.py"
        )

        step = Step(
            id="test_step",
            name="Test Step",
            prompt="Test prompt",
            agent=AgentType.CLAUDE_CLI,
            model="claude-3-sonnet",
            context=context,
            file_patterns=["*.py", "*.md"]  # Legacy field
        )

        # Both should coexist
        assert step.context is not None
        assert step.context.content == "new_file.py,another_file.py"
        assert step.file_patterns == ["*.py", "*.md"]

    def test_step_has_context_property(self):
        """Test a helper property to check if step has context."""
        # Step without context
        step_no_context = Step(
            id="test_step",
            name="Test Step",
            prompt="Test prompt",
            agent=AgentType.CLAUDE_CLI,
            model="claude-3-sonnet"
        )
        # We'll add this property to the Step model
        # assert not step_no_context.has_context

        # Step with context
        step_with_context = Step(
            id="test_step",
            name="Test Step",
            prompt="Test prompt",
            agent=AgentType.CLAUDE_CLI,
            model="claude-3-sonnet",
            context=StepContext(
                format=ContextFormat.TEXT,
                content="Additional instructions"
            )
        )
        # assert step_with_context.has_context


class TestStepContextValidation:
    """Test validation rules for step context."""

    def test_context_format_required(self):
        """Test that context format is required."""
        with pytest.raises(ValidationError):
            StepContext(content="Some content")  # Missing format

    def test_context_content_required(self):
        """Test that context content is required."""
        with pytest.raises(ValidationError):
            StepContext(format=ContextFormat.TEXT)  # Missing content

    def test_invalid_context_format(self):
        """Test that invalid context format is rejected."""
        with pytest.raises(ValidationError):
            StepContext(
                format="invalid_format",
                content="Some content"
            )

    def test_step_context_extra_fields_forbidden(self):
        """Test that extra fields are forbidden in StepContext."""
        with pytest.raises(ValidationError):
            StepContext(
                format=ContextFormat.TEXT,
                content="Some content",
                extra_field="not_allowed"
            )


class TestStepContextFileValidation:
    """Test file-specific validation for context."""

    def test_file_context_single_file(self):
        """Test file context with single file."""
        context = StepContext(
            format=ContextFormat.FILE,
            content="single_file.py"
        )
        assert context.content == "single_file.py"

    def test_file_context_multiple_files(self):
        """Test file context with multiple files."""
        context = StepContext(
            format=ContextFormat.FILE,
            content="file1.py,file2.py,file3.py"
        )
        assert context.content == "file1.py,file2.py,file3.py"

    def test_file_context_files_with_spaces(self):
        """Test file context with files that have spaces (should be handled)."""
        context = StepContext(
            format=ContextFormat.FILE,
            content="file with spaces.py,another file.py"
        )
        assert context.content == "file with spaces.py,another file.py"

    def test_file_context_relative_paths(self):
        """Test file context with relative paths."""
        context = StepContext(
            format=ContextFormat.FILE,
            content="./src/main.py,../tests/test.py,docs/readme.md"
        )
        assert context.content == "./src/main.py,../tests/test.py,docs/readme.md"


class TestStepContextIntegration:
    """Test integration of context with existing Step functionality."""

    def test_step_with_context_and_outputs(self):
        """Test that context works alongside the outputs system."""
        from workflow_engine.domain.models.step import StepOutput, OutputType

        context = StepContext(
            format=ContextFormat.FILE,
            content="input_file.py"
        )

        outputs = [
            StepOutput(type=OutputType.RAW_TEXT, required=True),
            StepOutput(type=OutputType.FILE, pattern="*.py", required=True)
        ]

        step = Step(
            id="test_step",
            name="Test Step",
            prompt="Process the input file and generate output",
            agent=AgentType.CLAUDE_CLI,
            model="claude-3-sonnet",
            context=context,
            outputs=outputs
        )

        assert step.context is not None
        assert len(step.outputs) == 2
        assert step.has_file_outputs

    def test_step_context_with_all_agent_types(self):
        """Test that context works with all supported agent types."""
        context = StepContext(
            format=ContextFormat.TEXT,
            content="Universal instructions"
        )

        for agent_type in [AgentType.CLAUDE_CLI, AgentType.GEMINI_CLI, AgentType.CURSOR_CLI, AgentType.CLAUDE_CODE]:
            step = Step(
                id=f"test_step_{agent_type.value}",
                name=f"Test Step {agent_type.value}",
                prompt="Test prompt",
                agent=agent_type,
                model="default",
                context=context
            )
            assert step.context is not None
            assert step.context.format == ContextFormat.TEXT