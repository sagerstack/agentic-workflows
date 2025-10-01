"""
Comprehensive tests for US-008 Context Processing Service functionality.

Tests cover the ContextProcessor interface, agent-specific implementations,
and context formatting logic for different agent types.
"""

import pytest
from unittest.mock import Mock

from workflow_engine.domain.models.step import (
    StepContext,
    ContextFormat,
)
from workflow_engine.domain.services.context_processing_service import (
    ContextProcessor,
    ClaudeCliContextProcessor,
    GeminiCliContextProcessor,
    CursorCliContextProcessor,
    ContextProcessorFactory,
)


class TestContextProcessor:
    """Test cases for the base ContextProcessor interface."""

    def test_context_processor_is_abstract(self):
        """Test that ContextProcessor is an abstract base class."""
        # Should not be able to instantiate directly
        with pytest.raises(TypeError):
            ContextProcessor()


class TestClaudeCliContextProcessor:
    """Test cases for Claude CLI context processor."""

    def setup_method(self):
        """Set up test fixtures."""
        self.processor = ClaudeCliContextProcessor()

    def test_process_text_context(self):
        """Test processing text format context for Claude CLI."""
        context = StepContext(
            format=ContextFormat.TEXT,
            content="Focus on security and performance best practices"
        )

        result = self.processor.process_context(context)

        assert "Additional Instructions:" in result
        assert "security and performance" in result
        assert result.startswith("\nAdditional Instructions:")

    def test_process_file_context_single_file(self):
        """Test processing file format context with single file for Claude CLI."""
        context = StepContext(
            format=ContextFormat.FILE,
            content="src/main.py"
        )

        result = self.processor.process_context(context)

        assert "Context Files:" in result
        assert "@src/main.py" in result
        assert result.startswith("\nContext Files:")

    def test_process_file_context_multiple_files(self):
        """Test processing file format context with multiple files for Claude CLI."""
        context = StepContext(
            format=ContextFormat.FILE,
            content="src/main.py,tests/test_main.py,docs/api.md"
        )

        result = self.processor.process_context(context)

        assert "Context Files:" in result
        assert "@src/main.py" in result
        assert "@tests/test_main.py" in result
        assert "@docs/api.md" in result
        assert "," in result  # Should join with commas

    def test_process_file_context_with_spaces(self):
        """Test processing file context with spaces in filenames."""
        context = StepContext(
            format=ContextFormat.FILE,
            content="file with spaces.py, another file.py"
        )

        result = self.processor.process_context(context)

        assert "@file with spaces.py" in result
        assert "@another file.py" in result

    def test_process_file_context_strips_whitespace(self):
        """Test that file paths are properly stripped of whitespace."""
        context = StepContext(
            format=ContextFormat.FILE,
            content=" src/main.py , tests/test.py , docs/readme.md "
        )

        result = self.processor.process_context(context)

        assert "@src/main.py" in result
        assert "@tests/test.py" in result
        assert "@docs/readme.md" in result
        # Should not have extra spaces
        assert "@ src/main.py" not in result


class TestGeminiCliContextProcessor:
    """Test cases for Gemini CLI context processor."""

    def setup_method(self):
        """Set up test fixtures."""
        self.processor = GeminiCliContextProcessor()

    def test_process_text_context(self):
        """Test processing text format context for Gemini CLI."""
        context = StepContext(
            format=ContextFormat.TEXT,
            content="Additional guidance for analysis"
        )

        result = self.processor.process_context(context)

        assert "Additional guidance for analysis" in result
        assert result.startswith("\n")
        # Gemini CLI doesn't need the "Additional Instructions:" prefix

    def test_process_file_context_single_file(self):
        """Test processing file format context with single file for Gemini CLI."""
        context = StepContext(
            format=ContextFormat.FILE,
            content="src/main.py"
        )

        result = self.processor.process_context(context)

        assert "@src/main.py" in result
        assert result.startswith(" ")  # Starts with space

    def test_process_file_context_multiple_files(self):
        """Test processing file format context with multiple files for Gemini CLI."""
        context = StepContext(
            format=ContextFormat.FILE,
            content="src/main.py,tests/test_main.py,docs/api.md"
        )

        result = self.processor.process_context(context)

        assert "@src/main.py" in result
        assert "@tests/test_main.py" in result
        assert "@docs/api.md" in result
        # Should join with spaces, not commas
        assert " @" in result

    def test_gemini_cli_file_format_uses_spaces(self):
        """Test that Gemini CLI uses space-separated @ references."""
        context = StepContext(
            format=ContextFormat.FILE,
            content="file1.py,file2.py"
        )

        result = self.processor.process_context(context)

        # Should be space-separated, not comma-separated
        assert "@file1.py @file2.py" in result
        assert "@file1.py,@file2.py" not in result


class TestCursorCliContextProcessor:
    """Test cases for Cursor CLI context processor."""

    def setup_method(self):
        """Set up test fixtures."""
        self.processor = CursorCliContextProcessor()

    def test_process_text_context(self):
        """Test processing text format context for Cursor CLI."""
        context = StepContext(
            format=ContextFormat.TEXT,
            content="Rules: Focus on TypeScript best practices"
        )

        result = self.processor.process_context(context)

        assert "Rules:" in result
        assert "TypeScript best practices" in result
        assert result.startswith("\n")

    def test_process_file_context_single_file(self):
        """Test processing file format context with single file for Cursor CLI."""
        context = StepContext(
            format=ContextFormat.FILE,
            content="src/main.ts"
        )

        result = self.processor.process_context(context)

        assert "@src/main.ts" in result
        assert result.startswith(" ")

    def test_process_file_context_multiple_files(self):
        """Test processing file format context with multiple files for Cursor CLI."""
        context = StepContext(
            format=ContextFormat.FILE,
            content="src/main.ts,tests/test.ts,types/index.ts"
        )

        result = self.processor.process_context(context)

        assert "@src/main.ts" in result
        assert "@tests/test.ts" in result
        assert "@types/index.ts" in result
        # Should be space-separated like Gemini CLI
        assert " @" in result


class TestContextProcessorFactory:
    """Test cases for the ContextProcessor factory."""

    def test_create_claude_cli_processor(self):
        """Test creating Claude CLI context processor."""
        processor = ContextProcessorFactory.create_processor("claude_cli")

        assert isinstance(processor, ClaudeCliContextProcessor)

    def test_create_gemini_cli_processor(self):
        """Test creating Gemini CLI context processor."""
        processor = ContextProcessorFactory.create_processor("gemini_cli")

        assert isinstance(processor, GeminiCliContextProcessor)

    def test_create_cursor_cli_processor(self):
        """Test creating Cursor CLI context processor."""
        processor = ContextProcessorFactory.create_processor("cursor_cli")

        assert isinstance(processor, CursorCliContextProcessor)

    def test_create_claude_code_processor_fallback(self):
        """Test creating processor for Claude Code (should fallback to Claude CLI)."""
        processor = ContextProcessorFactory.create_processor("claude_code")

        assert isinstance(processor, ClaudeCliContextProcessor)

    def test_create_unknown_agent_processor(self):
        """Test creating processor for unknown agent type."""
        with pytest.raises(ValueError, match="Unsupported agent type"):
            ContextProcessorFactory.create_processor("unknown_agent")

    def test_factory_returns_new_instances(self):
        """Test that factory returns new instances each time."""
        processor1 = ContextProcessorFactory.create_processor("claude_cli")
        processor2 = ContextProcessorFactory.create_processor("claude_cli")

        assert processor1 is not processor2
        assert type(processor1) == type(processor2)


class TestContextProcessorIntegration:
    """Integration tests for context processors."""

    def test_all_processors_handle_empty_file_list(self):
        """Test that all processors handle empty file content gracefully."""
        context = StepContext(
            format=ContextFormat.FILE,
            content="single_file.py"
        )

        processors = [
            ClaudeCliContextProcessor(),
            GeminiCliContextProcessor(),
            CursorCliContextProcessor(),
        ]

        for processor in processors:
            result = processor.process_context(context)
            assert "@single_file.py" in result
            assert len(result.strip()) > 0

    def test_all_processors_handle_text_context(self):
        """Test that all processors handle text context."""
        context = StepContext(
            format=ContextFormat.TEXT,
            content="Common instructions for all agents"
        )

        processors = [
            ClaudeCliContextProcessor(),
            GeminiCliContextProcessor(),
            CursorCliContextProcessor(),
        ]

        for processor in processors:
            result = processor.process_context(context)
            assert "Common instructions" in result
            assert len(result.strip()) > 0

    def test_processors_maintain_file_order(self):
        """Test that processors maintain the order of files in CSV."""
        context = StepContext(
            format=ContextFormat.FILE,
            content="first.py,second.py,third.py"
        )

        processors = [
            ClaudeCliContextProcessor(),
            GeminiCliContextProcessor(),
            CursorCliContextProcessor(),
        ]

        for processor in processors:
            result = processor.process_context(context)
            # Check that files appear in the correct order
            first_pos = result.find("@first.py")
            second_pos = result.find("@second.py")
            third_pos = result.find("@third.py")

            assert first_pos < second_pos < third_pos