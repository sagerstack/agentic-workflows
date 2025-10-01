"""
Tests for US-008 Claude CLI Context Integration.

Tests cover the integration of the context system into the Claude CLI agent,
including context processing, command building, and performance improvements.
"""

import pytest
from unittest.mock import Mock, patch, mock_open
from pathlib import Path

from workflow_engine.domain.models.step import (
    Step,
    StepContext,
    ContextFormat,
    AgentType
)
from workflow_engine.infrastructure.agents.claude_cli_agent import ClaudeCliAgent
from workflow_engine.domain.services.context_processing_service import (
    ContextProcessorFactory
)


class TestClaudeCliContextIntegration:
    """Test cases for Claude CLI context integration."""

    def setup_method(self):
        """Set up test fixtures."""
        self.agent = ClaudeCliAgent()
        # Mock the Claude CLI path validation
        self.agent._claude_path = "/usr/local/bin/claude"

    def test_build_command_with_text_context_no_files(self):
        """Test building command with text context and no files."""
        context = StepContext(
            format=ContextFormat.TEXT,
            content="Focus on security and performance analysis"
        )

        step = Step(
            id="test_step",
            name="Test Step",
            prompt="Analyze the codebase",
            agent=AgentType.CLAUDE_CLI,
            model="claude-3-sonnet",
            context=context
        )

        command = self.agent._build_claude_command(step, step.prompt, [])

        # Check that context is integrated into the prompt
        final_prompt = command[-1]  # Last argument is the prompt
        assert "Analyze the codebase" in final_prompt
        assert "Additional Instructions:" in final_prompt
        assert "security and performance" in final_prompt

    def test_build_command_with_file_context_no_files(self):
        """Test building command with file context and no files parameter."""
        context = StepContext(
            format=ContextFormat.FILE,
            content="src/main.py,tests/test_main.py"
        )

        step = Step(
            id="test_step",
            name="Test Step",
            prompt="Review the specified files",
            agent=AgentType.CLAUDE_CLI,
            model="claude-3-sonnet",
            context=context
        )

        command = self.agent._build_claude_command(step, step.prompt, [])

        # Check that file references are included via @ syntax
        final_prompt = command[-1]
        assert "Review the specified files" in final_prompt
        assert "Context Files:" in final_prompt
        assert "@src/main.py" in final_prompt
        assert "@tests/test_main.py" in final_prompt

    def test_build_command_with_context_and_legacy_files(self):
        """Test building command with context and legacy files parameter."""
        context = StepContext(
            format=ContextFormat.FILE,
            content="new_file.py"
        )

        step = Step(
            id="test_step",
            name="Test Step",
            prompt="Review all files",
            agent=AgentType.CLAUDE_CLI,
            model="claude-3-sonnet",
            context=context
        )

        # Legacy files parameter (should NOT be read into memory)
        legacy_files = [Path("legacy_file.py")]

        command = self.agent._build_claude_command(step, step.prompt, legacy_files)

        final_prompt = command[-1]
        # Should include context file references
        assert "@new_file.py" in final_prompt
        # Should NOT include legacy file content reading
        assert "--- legacy_file.py ---" not in final_prompt

    def test_build_command_without_context(self):
        """Test building command without context (legacy behavior for files)."""
        step = Step(
            id="test_step",
            name="Test Step",
            prompt="Simple analysis",
            agent=AgentType.CLAUDE_CLI,
            model="claude-3-sonnet"
            # No context
        )

        # Mock file reading for legacy behavior
        with patch("builtins.open", mock_open(read_data="file content")):
            with patch("pathlib.Path.exists", return_value=True):
                with patch("pathlib.Path.is_file", return_value=True):
                    with patch("pathlib.Path.stat") as mock_stat:
                        mock_stat.return_value.st_size = 1000  # Small file

                        legacy_files = [Path("test_file.py")]
                        command = self.agent._build_claude_command(step, step.prompt, legacy_files)

        final_prompt = command[-1]
        # Should include legacy file content reading when no context
        assert "--- test_file.py ---" in final_prompt
        assert "file content" in final_prompt

    def test_build_command_performance_no_file_reading_with_context(self):
        """Test that file reading is avoided when using context system."""
        context = StepContext(
            format=ContextFormat.FILE,
            content="large_file.py"
        )

        step = Step(
            id="test_step",
            name="Test Step",
            prompt="Review the file efficiently",
            agent=AgentType.CLAUDE_CLI,
            model="claude-3-sonnet",
            context=context
        )

        # Mock file operations to verify they're NOT called
        with patch("builtins.open", side_effect=Exception("File should not be opened!")) as mock_open:
            with patch("pathlib.Path.exists"):
                with patch("pathlib.Path.is_file"):
                    with patch("pathlib.Path.stat"):
                        # This should not raise an exception because files shouldn't be opened
                        command = self.agent._build_claude_command(step, step.prompt, [])

                        # Verify open was never called
                        mock_open.assert_not_called()

        final_prompt = command[-1]
        assert "@large_file.py" in final_prompt
        assert "Context Files:" in final_prompt

    def test_context_processor_integration(self):
        """Test that the context processor is properly integrated."""
        context = StepContext(
            format=ContextFormat.TEXT,
            content="Detailed analysis instructions"
        )

        step = Step(
            id="test_step",
            name="Test Step",
            prompt="Base prompt",
            agent=AgentType.CLAUDE_CLI,
            model="claude-3-sonnet",
            context=context
        )

        # Create processor and test integration
        processor = ContextProcessorFactory.create_processor("claude_cli")
        processed_context = processor.process_context(context)

        command = self.agent._build_claude_command(step, step.prompt, [])
        final_prompt = command[-1]

        # The final prompt should include the processed context
        assert processed_context.strip() in final_prompt

    def test_mixed_context_formats_priority(self):
        """Test behavior when step has context (should take priority over legacy files)."""
        context = StepContext(
            format=ContextFormat.FILE,
            content="priority_file.py"
        )

        step = Step(
            id="test_step",
            name="Test Step",
            prompt="Test priority",
            agent=AgentType.CLAUDE_CLI,
            model="claude-3-sonnet",
            context=context
        )

        legacy_files = [Path("legacy_file.py")]

        # Mock file operations that should NOT be called
        with patch("builtins.open", side_effect=Exception("Legacy files should not be read!")):
            command = self.agent._build_claude_command(step, step.prompt, legacy_files)

        final_prompt = command[-1]
        # Should use context, not legacy file reading
        assert "@priority_file.py" in final_prompt
        assert "Context Files:" in final_prompt
        # Should not include legacy file content
        assert "--- legacy_file.py ---" not in final_prompt

    def test_context_with_multiple_files(self):
        """Test context with multiple files in CSV format."""
        context = StepContext(
            format=ContextFormat.FILE,
            content="file1.py,file2.py,file3.py"
        )

        step = Step(
            id="test_step",
            name="Test Step",
            prompt="Review multiple files",
            agent=AgentType.CLAUDE_CLI,
            model="claude-3-sonnet",
            context=context
        )

        command = self.agent._build_claude_command(step, step.prompt, [])
        final_prompt = command[-1]

        # All files should be referenced with @ syntax
        assert "@file1.py" in final_prompt
        assert "@file2.py" in final_prompt
        assert "@file3.py" in final_prompt
        assert "Context Files:" in final_prompt

    def test_context_with_files_containing_spaces(self):
        """Test context with files that have spaces in names."""
        context = StepContext(
            format=ContextFormat.FILE,
            content="file with spaces.py,another file.py"
        )

        step = Step(
            id="test_step",
            name="Test Step",
            prompt="Review files with spaces",
            agent=AgentType.CLAUDE_CLI,
            model="claude-3-sonnet",
            context=context
        )

        command = self.agent._build_claude_command(step, step.prompt, [])
        final_prompt = command[-1]

        # Files with spaces should be properly handled
        assert "@file with spaces.py" in final_prompt
        assert "@another file.py" in final_prompt

    def test_backward_compatibility_without_context_system(self):
        """Test that legacy file handling still works when context is not used."""
        step = Step(
            id="test_step",
            name="Test Step",
            prompt="Legacy analysis",
            agent=AgentType.CLAUDE_CLI,
            model="claude-3-sonnet"
            # No context - should use legacy behavior
        )

        # Mock successful file reading
        file_content = "def main():\n    print('Hello World')"
        with patch("builtins.open", mock_open(read_data=file_content)):
            with patch("pathlib.Path.exists", return_value=True):
                with patch("pathlib.Path.is_file", return_value=True):
                    with patch("pathlib.Path.stat") as mock_stat:
                        mock_stat.return_value.st_size = len(file_content)

                        legacy_files = [Path("legacy.py")]
                        command = self.agent._build_claude_command(step, step.prompt, legacy_files)

        final_prompt = command[-1]
        # Should use legacy behavior - reading file content
        assert "--- legacy.py ---" in final_prompt
        assert "def main():" in final_prompt
        assert "print('Hello World')" in final_prompt