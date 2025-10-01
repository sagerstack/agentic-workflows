"""Integration tests for CLI parameter processing fix."""

import pytest
from unittest.mock import Mock, patch, MagicMock
from pathlib import Path
import tempfile
import yaml

from workflow_engine.main import (
    parse_cli_args_for_dynamic_params,
    load_dynamic_parameters,
    cli
)
from workflow_engine.infrastructure.cli.dynamic_parameter_service import (
    ParameterDefinition,
    ParameterType
)


class TestCLIArgumentParsing:
    """Test CLI argument parsing functions."""

    def test_parse_cli_args_equals_format(self):
        """Test parsing --param=value format."""
        args = ["--problem=AI automation", "--idea=workflow engine", "--max_iterations=5"]

        result = parse_cli_args_for_dynamic_params(args)

        assert result == {
            "problem": "AI automation",
            "idea": "workflow engine",
            "max_iterations": "5"
        }

    def test_parse_cli_args_space_format(self):
        """Test parsing --param value format."""
        args = ["--problem", "AI automation", "--idea", "workflow engine"]

        result = parse_cli_args_for_dynamic_params(args)

        assert result == {
            "problem": "AI automation",
            "idea": "workflow engine"
        }

    def test_parse_cli_args_mixed_format(self):
        """Test parsing mixed --param=value and --param value formats."""
        args = ["--problem=AI automation", "--idea", "workflow engine", "--max_iterations=5"]

        result = parse_cli_args_for_dynamic_params(args)

        assert result == {
            "problem": "AI automation",
            "idea": "workflow engine",
            "max_iterations": "5"
        }

    def test_parse_cli_args_with_flags(self):
        """Test parsing with flags that have no values."""
        args = ["--problem=AI automation", "--verbose", "--idea", "workflow engine"]

        result = parse_cli_args_for_dynamic_params(args)

        assert result == {
            "problem": "AI automation",
            "idea": "workflow engine"
        }

    def test_parse_cli_args_empty(self):
        """Test parsing empty arguments."""
        args = []

        result = parse_cli_args_for_dynamic_params(args)

        assert result == {}

    def test_parse_cli_args_with_spaces_in_values(self):
        """Test parsing arguments with spaces in values."""
        args = ["--problem=Small e-commerce businesses struggle", "--idea=AI-powered solution"]

        result = parse_cli_args_for_dynamic_params(args)

        assert result == {
            "problem": "Small e-commerce businesses struggle",
            "idea": "AI-powered solution"
        }


class TestLoadDynamicParameters:
    """Test dynamic parameter loading functionality."""

    def test_load_dynamic_parameters_success(self):
        """Test successful loading of dynamic parameters."""
        # Create a temporary workflow file
        workflow_content = {
            "name": "Test Workflow",
            "inputs": {
                "problem": "Default problem",
                "idea": "Default idea",
                "max_iterations": 5
            },
            "settings": {
                "execution_mode": "single"
            },
            "steps": []
        }

        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            yaml.dump(workflow_content, f)
            temp_path = f.name

        try:
            # Test loading parameters
            parameters, service = load_dynamic_parameters(temp_path)

            assert len(parameters) == 3

            # Check parameter details
            param_names = [p.name for p in parameters]
            assert "problem" in param_names
            assert "idea" in param_names
            assert "max_iterations" in param_names

            # Check parameter types are detected correctly
            problem_param = next(p for p in parameters if p.name == "problem")
            assert problem_param.parameter_type == ParameterType.STRING
            assert problem_param.default_value == "Default problem"
            assert not problem_param.required

            max_iter_param = next(p for p in parameters if p.name == "max_iterations")
            assert max_iter_param.parameter_type == ParameterType.INTEGER
            assert max_iter_param.default_value == 5

        finally:
            Path(temp_path).unlink()

    def test_load_dynamic_parameters_file_not_found(self):
        """Test loading parameters from non-existent file."""
        with pytest.raises(FileNotFoundError):
            load_dynamic_parameters("nonexistent.yaml")


class TestCLIIntegrationFixed:
    """Test the fixed CLI integration with dynamic parameter processing."""

    @pytest.fixture
    def mock_workflow_file(self):
        """Create a mock workflow file for testing."""
        workflow_content = {
            "name": "Test POB Workflow",
            "inputs": {
                "problem": "User-provided problem description",
                "idea": "User-provided solution idea",
                "target_segments": "User-provided target segments"
            },
            "settings": {
                "execution_mode": "single"
            },
            "steps": [
                {
                    "id": "test_step",
                    "name": "Test Step",
                    "prompt": "Test prompt with {problem} and {idea}",
                    "agent": "claude_code",
                    "model": "claude-3-5-sonnet-20241022"
                }
            ]
        }

        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            yaml.dump(workflow_content, f)
            return f.name

    @patch('workflow_engine.main.Container')
    def test_dynamic_parameter_processing_success(self, mock_container, mock_workflow_file):
        """Test successful dynamic parameter processing."""
        from click.testing import CliRunner

        # Mock the use case with AsyncMock for async methods
        mock_use_case = Mock()

        # Use AsyncMock for the execute method
        from unittest.mock import AsyncMock
        mock_use_case.execute = AsyncMock(return_value="test_result")

        mock_container_instance = Mock()
        mock_container_instance.resolve = Mock(return_value=mock_use_case)
        mock_container.return_value = mock_container_instance

        runner = CliRunner()

        # Test with dynamic parameters
        result = runner.invoke(cli, [
            'run',
            mock_workflow_file,
            '--problem=AI automation challenge',
            '--idea=Intelligent workflow engine'
        ], catch_exceptions=False)

        # Verify the command succeeded
        assert result.exit_code == 0

        # Verify the use case was called with correct parameters
        mock_use_case.execute.assert_called_once()
        call_args = mock_use_case.execute.call_args

        # Check that workflow path is correct
        assert call_args[0][0] == mock_workflow_file

        # Check that initial_context contains our dynamic parameters
        initial_context = call_args[1]['initial_context']
        assert initial_context['problem'] == 'AI automation challenge'
        assert initial_context['idea'] == 'Intelligent workflow engine'

        # Clean up
        Path(mock_workflow_file).unlink()

    @patch('workflow_engine.main.Container')
    def test_legacy_input_format_processing(self, mock_container, mock_workflow_file):
        """Test legacy --input format processing."""
        from click.testing import CliRunner

        # Mock the use case with AsyncMock for async methods
        mock_use_case = Mock()

        # Use AsyncMock for the execute method
        from unittest.mock import AsyncMock
        mock_use_case.execute = AsyncMock(return_value="test_result")

        mock_container_instance = Mock()
        mock_container_instance.resolve = Mock(return_value=mock_use_case)
        mock_container.return_value = mock_container_instance

        runner = CliRunner()

        # Test with legacy input format
        result = runner.invoke(cli, [
            'run',
            mock_workflow_file,
            '--input', 'problem=Legacy problem input',
            '--input', 'idea=Legacy idea input'
        ], catch_exceptions=False)

        # Verify the command succeeded
        assert result.exit_code == 0

        # Verify the use case was called with correct parameters
        mock_use_case.execute.assert_called_once()
        call_args = mock_use_case.execute.call_args

        # Check that initial_context contains our legacy parameters
        initial_context = call_args[1]['initial_context']
        assert initial_context['problem'] == 'Legacy problem input'
        assert initial_context['idea'] == 'Legacy idea input'

        # Clean up
        Path(mock_workflow_file).unlink()

    @patch('workflow_engine.main.Container')
    def test_mixed_legacy_and_dynamic_parameters(self, mock_container, mock_workflow_file):
        """Test mixed legacy and dynamic parameter processing."""
        from click.testing import CliRunner

        # Mock the use case with AsyncMock for async methods
        mock_use_case = Mock()

        # Use AsyncMock for the execute method
        from unittest.mock import AsyncMock
        mock_use_case.execute = AsyncMock(return_value="test_result")

        mock_container_instance = Mock()
        mock_container_instance.resolve = Mock(return_value=mock_use_case)
        mock_container.return_value = mock_container_instance

        runner = CliRunner()

        # Test with mixed format (dynamic parameters should take precedence)
        result = runner.invoke(cli, [
            'run',
            mock_workflow_file,
            '--input', 'problem=Legacy problem',
            '--idea=Dynamic idea override'
        ], catch_exceptions=False)

        # Verify the command succeeded
        assert result.exit_code == 0

        # Verify the use case was called
        mock_use_case.execute.assert_called_once()
        call_args = mock_use_case.execute.call_args

        # Check precedence: dynamic parameters should override legacy
        initial_context = call_args[1]['initial_context']
        assert initial_context['problem'] == 'Legacy problem'  # From legacy input
        assert initial_context['idea'] == 'Dynamic idea override'  # From dynamic param

        # Clean up
        Path(mock_workflow_file).unlink()

    @patch('workflow_engine.main.Container')
    def test_default_parameter_values_used(self, mock_container, mock_workflow_file):
        """Test that default parameter values are used when no CLI args provided."""
        from click.testing import CliRunner

        # Mock the use case with AsyncMock for async methods
        mock_use_case = Mock()

        # Use AsyncMock for the execute method
        from unittest.mock import AsyncMock
        mock_use_case.execute = AsyncMock(return_value="test_result")

        mock_container_instance = Mock()
        mock_container_instance.resolve = Mock(return_value=mock_use_case)
        mock_container.return_value = mock_container_instance

        runner = CliRunner()

        # Test with no additional parameters
        result = runner.invoke(cli, [
            'run',
            mock_workflow_file
        ], catch_exceptions=False)

        # Verify the command succeeded
        assert result.exit_code == 0

        # Verify the use case was called
        mock_use_case.execute.assert_called_once()
        call_args = mock_use_case.execute.call_args

        # Check that default values are used
        initial_context = call_args[1]['initial_context']
        assert initial_context['problem'] == 'User-provided problem description'
        assert initial_context['idea'] == 'User-provided solution idea'
        assert initial_context['target_segments'] == 'User-provided target segments'

        # Clean up
        Path(mock_workflow_file).unlink()


class TestErrorHandling:
    """Test error handling in the fixed CLI parameter processing."""

    def test_invalid_workflow_file_handling(self):
        """Test handling of invalid workflow files."""
        from click.testing import CliRunner

        runner = CliRunner()

        # Test with non-existent file
        result = runner.invoke(cli, [
            'run',
            'nonexistent.yaml',
            '--problem=test'
        ], catch_exceptions=False)

        # Should fail with file not found
        assert result.exit_code != 0

    @patch('workflow_engine.main.load_dynamic_parameters')
    @patch('workflow_engine.main.Container')
    def test_dynamic_parameter_loading_failure_fallback(self, mock_container, mock_load_params):
        """Test fallback behavior when dynamic parameter loading fails."""
        from click.testing import CliRunner

        # Mock parameter loading to fail
        mock_load_params.side_effect = Exception("Parameter loading failed")

        # Mock the use case with AsyncMock for async methods
        mock_use_case = Mock()

        # Use AsyncMock for the execute method
        from unittest.mock import AsyncMock
        mock_use_case.execute = AsyncMock(return_value="test_result")

        mock_container_instance = Mock()
        mock_container_instance.resolve = Mock(return_value=mock_use_case)
        mock_container.return_value = mock_container_instance

        # Create a temporary file (content doesn't matter since we're mocking the loading)
        with tempfile.NamedTemporaryFile(suffix='.yaml', delete=False) as f:
            f.write(b"name: test")
            temp_path = f.name

        try:
            runner = CliRunner()

            # Should still work but fall back to legacy mode
            result = runner.invoke(cli, [
                'run',
                temp_path,
                '--input', 'problem=legacy input'
            ], catch_exceptions=False)

            # Should succeed despite parameter loading failure
            assert result.exit_code == 0

            # Should have called the use case with legacy inputs
            mock_use_case.execute.assert_called_once()

        finally:
            Path(temp_path).unlink()


class TestRegressionPrevention:
    """Regression tests to ensure the fix doesn't break existing functionality."""

    def test_dynamic_parameter_discovery_still_works(self):
        """Ensure dynamic parameter discovery still functions correctly."""
        # Create test workflow content
        workflow_content = {
            "name": "Regression Test Workflow",
            "inputs": {
                "param1": "default1",
                "param2": 42,
                "param3": True
            },
            "settings": {"execution_mode": "single"},
            "steps": []
        }

        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            yaml.dump(workflow_content, f)
            temp_path = f.name

        try:
            # Test that parameter discovery works
            parameters, service = load_dynamic_parameters(temp_path)

            assert len(parameters) == 3

            # Check that types are detected correctly
            types_map = {p.name: p.parameter_type for p in parameters}
            assert types_map["param1"] == ParameterType.STRING
            assert types_map["param2"] == ParameterType.INTEGER
            assert types_map["param3"] == ParameterType.BOOLEAN

        finally:
            Path(temp_path).unlink()

    def test_cli_args_parsing_edge_cases(self):
        """Test edge cases in CLI argument parsing."""
        # Test empty values
        result = parse_cli_args_for_dynamic_params(["--param="])
        assert result == {"param": ""}

        # Test values with special characters
        result = parse_cli_args_for_dynamic_params(["--param=value with spaces and-dashes"])
        assert result == {"param": "value with spaces and-dashes"}

        # Test multiple equals signs
        result = parse_cli_args_for_dynamic_params(["--param=key=value=extra"])
        assert result == {"param": "key=value=extra"}

        # Test parameters without values at end of args
        result = parse_cli_args_for_dynamic_params(["--param1=value1", "--param2"])
        assert result == {"param1": "value1"}


if __name__ == "__main__":
    pytest.main([__file__, "-v"])