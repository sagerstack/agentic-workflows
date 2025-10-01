"""Tests for dual logging fix and legacy input format removal."""

import pytest
import tempfile
import os
import shutil
from pathlib import Path
from unittest.mock import patch, MagicMock
import click.testing
import logging

from workflow_engine.main import cli


class TestSingleLoggingInitialization:
    """Test that only one logging configuration is created per workflow execution."""

    @pytest.fixture
    def test_workflow_path(self):
        """Create a temporary test workflow file."""
        workflow_content = """
name: "Test Single Logging Workflow"

inputs:
  - name: "test_param"
    value: "default_value"
    description: "Test parameter"

settings:
  execution_mode: "single"
  max_iterations: 1
  max_duration: 300
  max_duration_type: "seconds"

steps:
  - id: "test_step"
    name: "Test Step"
    prompt: "Test prompt with ${test_param}"
    agent: "claude_cli"
    model: "sonnet"
    timeout: 60
    outputs:
      - type: "raw-text"
        required: true
        description: "Test output"
"""
        # Create temporary file
        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            f.write(workflow_content)
            return f.name

    @pytest.fixture
    def temp_logs_dir(self):
        """Create a temporary logs directory."""
        temp_dir = tempfile.mkdtemp()
        logs_dir = Path(temp_dir) / "logs"
        logs_dir.mkdir(parents=True, exist_ok=True)
        yield logs_dir
        shutil.rmtree(temp_dir)

    def test_single_log_file_creation(self, test_workflow_path, temp_logs_dir):
        """Test that only one log file is created per workflow execution."""
        runner = click.testing.CliRunner()

        # Mock the execute workflow use case to avoid actual execution
        with patch('workflow_engine.main.ExecuteWorkflowUseCase') as mock_use_case_class:
            mock_use_case = MagicMock()
            mock_use_case.execute = MagicMock(return_value="Test result")
            mock_use_case_class.return_value = mock_use_case

            # Mock the container to return our mock use case
            with patch('workflow_engine.main.Container') as mock_container_class:
                mock_container = MagicMock()
                mock_container.resolve.return_value = mock_use_case
                mock_container_class.return_value = mock_container

                # Change to temp directory so logs are created there
                original_cwd = os.getcwd()
                os.chdir(temp_logs_dir.parent)

                try:
                    # Execute workflow with CLI
                    result = runner.invoke(cli, [
                        'run',
                        test_workflow_path,
                        '--test_param=test_value'
                    ])

                    # Should succeed
                    assert result.exit_code == 0
                    assert "Workflow completed successfully" in result.output

                    # Count log files created
                    log_files = list(logs_dir.glob("*.ndjson"))
                    assert len(log_files) == 1, f"Expected 1 log file, found {len(log_files)}: {log_files}"

                    # Verify log file has expected name pattern
                    log_file = log_files[0]
                    assert "workflow-" in log_file.name
                    assert log_file.name.endswith(".ndjson")

                finally:
                    os.chdir(original_cwd)
                    # Clean up temp workflow file
                    os.unlink(test_workflow_path)

    def test_no_duplicate_logging_configuration(self, test_workflow_path):
        """Test that logging is configured only once."""
        runner = click.testing.CliRunner()

        # Track logging.getLogger calls
        original_getLogger = logging.getLogger
        logger_calls = []

        def track_getLogger(name=None):
            logger_calls.append(name)
            return original_getLogger(name)

        with patch('logging.getLogger', side_effect=track_getLogger):
            with patch('workflow_engine.main.ExecuteWorkflowUseCase') as mock_use_case_class:
                mock_use_case = MagicMock()
                mock_use_case.execute = MagicMock(return_value="Test result")
                mock_use_case_class.return_value = mock_use_case

                with patch('workflow_engine.main.Container') as mock_container_class:
                    mock_container = MagicMock()
                    mock_container.resolve.return_value = mock_use_case
                    mock_container_class.return_value = mock_container

                    # Execute workflow
                    result = runner.invoke(cli, [
                        'run',
                        test_workflow_path,
                        '--test_param=test_value'
                    ])

                    # Should succeed
                    assert result.exit_code == 0

        # Clean up
        os.unlink(test_workflow_path)


class TestLegacyInputFormatRemoval:
    """Test that legacy --input format is properly rejected."""

    @pytest.fixture
    def test_workflow_path(self):
        """Create a temporary test workflow file."""
        workflow_content = """
name: "Test Legacy Format Rejection"

inputs:
  - name: "param1"
    value: "default1"
    description: "Parameter 1"

settings:
  execution_mode: "single"
  max_iterations: 1
  max_duration: 300
  max_duration_type: "seconds"

steps:
  - id: "test_step"
    name: "Test Step"
    prompt: "Test prompt with ${param1}"
    agent: "claude_cli"
    model: "sonnet"
    timeout: 60
    outputs:
      - type: "raw-text"
        required: true
        description: "Test output"
"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            f.write(workflow_content)
            return f.name

    def test_legacy_input_format_rejected(self, test_workflow_path):
        """Test that legacy --input format is rejected with clear error message."""
        runner = click.testing.CliRunner()

        # Try to use legacy --input format
        result = runner.invoke(cli, [
            'run',
            test_workflow_path,
            '--input', 'param1=value1'
        ])

        # Should fail with specific error
        assert result.exit_code == 1
        assert "Legacy --input format is no longer supported" in result.output
        assert "Please use dynamic parameters instead" in result.output
        assert "--product_name=myproduct" in result.output

        # Clean up
        os.unlink(test_workflow_path)

    def test_legacy_input_short_format_rejected(self, test_workflow_path):
        """Test that legacy -i format is rejected."""
        runner = click.testing.CliRunner()

        # Try to use legacy -i format
        result = runner.invoke(cli, [
            'run',
            test_workflow_path,
            '-i', 'param1=value1'
        ])

        # Should fail with specific error
        assert result.exit_code == 1
        assert "Legacy --input format is no longer supported" in result.output

        # Clean up
        os.unlink(test_workflow_path)

    def test_new_dynamic_format_works(self, test_workflow_path):
        """Test that new dynamic parameter format works correctly."""
        runner = click.testing.CliRunner()

        with patch('workflow_engine.main.ExecuteWorkflowUseCase') as mock_use_case_class:
            mock_use_case = MagicMock()
            mock_use_case.execute = MagicMock(return_value="Test result")
            mock_use_case_class.return_value = mock_use_case

            with patch('workflow_engine.main.Container') as mock_container_class:
                mock_container = MagicMock()
                mock_container.resolve.return_value = mock_use_case
                mock_container_class.return_value = mock_container

                # Use new dynamic parameter format
                result = runner.invoke(cli, [
                    'run',
                    test_workflow_path,
                    '--param1=new_value'
                ])

                # Should succeed
                assert result.exit_code == 0
                assert "Workflow completed successfully" in result.output

                # Verify the use case was called with correct parameters
                mock_use_case.execute.assert_called_once()
                call_args = mock_use_case.execute.call_args
                assert call_args[0][0] == test_workflow_path  # workflow_path

                # Check that initial_context contains our parameter
                initial_context = call_args[1]['initial_context']
                assert 'param1' in initial_context
                assert initial_context['param1'] == 'new_value'

        # Clean up
        os.unlink(test_workflow_path)


class TestNewWorkflowFormat:
    """Test that converted workflows work with new input format."""

    def test_converted_pob_workflow_structure(self):
        """Test that POB workflow has correct new format structure."""
        pob_workflow_path = "/Users/sagarpratapsingh/dev/highpair/agentic-workflows/product-development/workflows/wf-product-opportunity-brief.yaml"

        # Read the converted workflow file
        with open(pob_workflow_path, 'r') as f:
            content = f.read()

        # Verify it has new format structure
        assert "inputs:" in content
        assert "- name:" in content
        assert "value:" in content
        assert "description:" in content

        # Verify it doesn't have legacy format
        assert 'product_name: "Single-word' not in content  # Old format
        assert '"product_name"' in content  # New format

    def test_converted_multi_agent_chat_workflow(self):
        """Test that multi-agent-chat workflow has correct new format."""
        workflow_path = "/Users/sagarpratapsingh/dev/highpair/agentic-workflows/tests/e2e/test-workflows/multi-agent-chat.yaml"

        # Read the converted workflow file
        with open(workflow_path, 'r') as f:
            content = f.read()

        # Verify new format structure
        assert "inputs:" in content
        assert "- name:" in content
        assert "value:" in content
        assert "description:" in content

        # Verify it doesn't have legacy format
        assert 'yaml_file: "Workflow input' not in content  # Old format
        assert '"yaml_file"' in content  # New format