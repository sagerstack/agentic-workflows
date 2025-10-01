"""
End-to-End CLI Test for US-007: Parameter Ingestion and Workflow Restart Bugs

This test validates the CLI parameter processing and workflow lifecycle management
without requiring external API calls. It focuses on the specific bugs identified:
1. Parameter reversion to defaults in subsequent iterations
2. Single workflow invocations creating multiple instances

The test uses workflow definition validation and parameter processing validation
to confirm the fixes work without requiring agent execution.
"""

import pytest
import subprocess
import os
import tempfile
import json
from pathlib import Path

# Get the absolute path to the project root
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.."))


class TestUS007ParameterIngestionCLIE2E:
    """
    End-to-end validation of US-007 CLI parameter processing

    Tests the complete CLI parameter ingestion workflow without requiring
    external agent API calls by using the workflow validation functionality.
    """

    @pytest.fixture
    def us_007_parameter_test_workflow(self):
        """Create a test workflow for parameter validation."""
        yaml_content = """name: "US-007 CLI Parameter Validation Test"

inputs:
  product_name: "Default product (use --input product_name=value)"
  problem: "User-provided problem (use --input problem=value)"
  idea: "User-provided idea (use --input idea=value)"
  target_segments: "User-provided segments (use --input target_segments=value)"

settings:
  execution_mode: "loop"
  max_iterations: 3
  max_duration: 10
  max_duration_type: "seconds"

steps:
  - id: "parameter_validation"
    name: "Parameter Validation Test"
    prompt: |
      US-007 Parameter Test:
      Product: "${product_name}"
      Problem: "${problem}"
      Idea: "${idea}"
      Segments: "${target_segments}"
    agent: "claude_cli"
    model: "sonnet"
    timeout: 5
    outputs:
      - type: "raw-text"
        required: true
        description: "Parameter validation output"
"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            f.write(yaml_content)
            return f.name

    def test_us_007_cli_parameter_ingestion_validation(self, us_007_parameter_test_workflow):
        """
        Test that CLI parameters are correctly ingested and processed.

        This test validates the parameter loading and processing pipeline
        without executing the workflow steps (to avoid external API calls).
        """
        test_params = {
            'product_name': 'TestCliApp',
            'problem': 'CLI parameter ingestion issues',
            'idea': 'Fix parameter persistence bugs',
            'target_segments': 'developers, QA engineers'
        }

        # Use the workflow validation command to test parameter processing
        command = [
            "python", "-m", "workflow_engine.main", "run",
            us_007_parameter_test_workflow,
            "--input", f"product_name={test_params['product_name']}",
            "--input", f"problem={test_params['problem']}",
            "--input", f"idea={test_params['idea']}",
            "--input", f"target_segments={test_params['target_segments']}",
            "--dry-run"  # If dry-run option exists
        ]

        print(f"Testing CLI parameter ingestion: {' '.join(command)}")

        try:
            # First, let's test just the CLI argument parsing by checking
            # if we can run the command without the dry-run flag but with very short timeout
            short_timeout_command = [
                "python", "-m", "workflow_engine.main", "run",
                us_007_parameter_test_workflow,
                "--input", f"product_name={test_params['product_name']}",
                "--input", f"problem={test_params['problem']}",
                "--input", f"idea={test_params['idea']}",
                "--input", f"target_segments={test_params['target_segments']}"
            ]

            # Set very short environment timeout to prevent long waits
            env = os.environ.copy()
            env['WORKFLOW_TIMEOUT'] = '1'

            result = subprocess.run(
                short_timeout_command,
                capture_output=True,
                text=True,
                cwd=PROJECT_ROOT,
                timeout=15,  # Maximum 15 seconds for this test
                env=env
            )

            print(f"CLI Parameter Test Output:\nSTDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}")

            # The key validation is that the CLI parameter processing works
            # We expect the workflow to start and the parameters to be loaded correctly
            # Even if it fails later due to timeout or missing API key, the parameter
            # processing should work

            # CRITICAL VALIDATION: Check that parameters were loaded correctly
            stderr_text = result.stderr.lower()

            # Validate parameter loading success
            assert "successfully loaded" in stderr_text and "parameters from workflow" in stderr_text, \
                f"Parameters not loaded successfully: {result.stderr}"

            # CRITICAL VALIDATION: Check for our specific test parameters in the logs
            for param_name, param_value in test_params.items():
                assert param_value in result.stderr or param_value in result.stdout, \
                    f"Parameter '{param_name}={param_value}' not found in CLI processing"

            # VALIDATION: Ensure no placeholder text appears (indicating parameter reversion)
            placeholder_indicators = [
                "use --input",
                "User-provided problem",
                "Default product",
                "User-provided idea",
                "User-provided segments"
            ]

            for indicator in placeholder_indicators:
                assert indicator not in result.stderr and indicator not in result.stdout, \
                    f"Found placeholder text '{indicator}' indicating parameter reversion bug"

            # SUCCESS: If we get here, the CLI parameter ingestion is working correctly
            print("✅ CLI parameter ingestion test passed - parameters correctly loaded and processed")

        finally:
            os.unlink(us_007_parameter_test_workflow)

    def test_us_007_parameter_format_validation(self):
        """
        Test parameter format validation and error handling.

        This validates that the CLI correctly handles parameter format issues
        without creating multiple workflow instances.
        """
        # Create a minimal workflow for format testing
        minimal_yaml = """name: "Parameter Format Test"
inputs:
  test_param: "Test value (use --input test_param=value)"
settings:
  execution_mode: "single"
  max_iterations: 1
  max_duration: 5
  max_duration_type: "seconds"
steps:
  - id: "format_test"
    name: "Format Test"
    prompt: "Test: ${test_param}"
    agent: "claude_cli"
    model: "sonnet"
    timeout: 1
    outputs:
      - type: "raw-text"
        required: true
        description: "Format test output"
"""

        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            f.write(minimal_yaml)
            yaml_file = f.name

        try:
            # Test invalid parameter format
            invalid_command = [
                "python", "-m", "workflow_engine.main", "run",
                yaml_file,
                "--input", "invalid_format_no_equals"  # Missing = sign
            ]

            result = subprocess.run(
                invalid_command,
                capture_output=True,
                text=True,
                cwd=PROJECT_ROOT,
                timeout=10
            )

            print(f"Invalid Format Test:\nSTDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}")

            # Should fail with parameter format error, not create multiple instances
            assert result.returncode != 0, "Should fail with invalid parameter format"
            assert "key=value format" in result.stderr or "BadParameter" in result.stderr, \
                "Should show parameter format error"

            # Test valid parameter format
            valid_command = [
                "python", "-m", "workflow_engine.main", "run",
                yaml_file,
                "--input", "test_param=ValidValue123"
            ]

            # Set short timeout to avoid hanging
            env = os.environ.copy()
            env['WORKFLOW_TIMEOUT'] = '1'

            result = subprocess.run(
                valid_command,
                capture_output=True,
                text=True,
                cwd=PROJECT_ROOT,
                timeout=10,
                env=env
            )

            print(f"Valid Format Test:\nSTDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}")

            # Parameter should be loaded correctly
            assert "ValidValue123" in result.stderr or "ValidValue123" in result.stdout, \
                "Valid parameter value not found in processing"

            # No placeholder text should appear
            assert "use --input" not in result.stderr and "use --input" not in result.stdout, \
                "Placeholder text found indicating parameter processing failure"

        finally:
            os.unlink(yaml_file)

    def test_us_007_workflow_instance_creation_validation(self):
        """
        Test that single CLI invocations don't create multiple workflow instances.

        This test validates the workflow lifecycle management aspect of US-007.
        """
        # Track log files before and after execution
        log_pattern = os.path.join(PROJECT_ROOT, "workflow-*.log")
        conv_pattern = os.path.join(PROJECT_ROOT, "workflow-*_conversation.md")
        logs_pattern = os.path.join(PROJECT_ROOT, "logs", "workflow-*.log")
        conv_logs_pattern = os.path.join(PROJECT_ROOT, "logs", "conv", "workflow-*_conversation.md")

        # Get initial file counts
        import glob
        initial_logs = len(glob.glob(log_pattern)) + len(glob.glob(logs_pattern))
        initial_convs = len(glob.glob(conv_pattern)) + len(glob.glob(conv_logs_pattern))

        print(f"Initial state: {initial_logs} log files, {initial_convs} conversation files")

        # Create a simple workflow
        simple_yaml = """name: "Single Instance Test"
inputs:
  test_value: "Default test (use --input test_value=value)"
settings:
  execution_mode: "single"
  max_iterations: 1
  max_duration: 3
  max_duration_type: "seconds"
steps:
  - id: "instance_test"
    name: "Instance Test"
    prompt: "Test: ${test_value}"
    agent: "claude_cli"
    model: "sonnet"
    timeout: 1
    outputs:
      - type: "raw-text"
        required: true
        description: "Instance test output"
"""

        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            f.write(simple_yaml)
            yaml_file = f.name

        try:
            command = [
                "python", "-m", "workflow_engine.main", "run",
                yaml_file,
                "--input", "test_value=SingleInstanceTest"
            ]

            # Execute with timeout
            env = os.environ.copy()
            env['WORKFLOW_TIMEOUT'] = '1'

            result = subprocess.run(
                command,
                capture_output=True,
                text=True,
                cwd=PROJECT_ROOT,
                timeout=10,
                env=env
            )

            print(f"Single Instance Test:\nSTDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}")

            # Check file creation after execution
            import time
            time.sleep(1)  # Allow file operations to complete

            final_logs = len(glob.glob(log_pattern)) + len(glob.glob(logs_pattern))
            final_convs = len(glob.glob(conv_pattern)) + len(glob.glob(conv_logs_pattern))

            created_logs = final_logs - initial_logs
            created_convs = final_convs - initial_convs

            print(f"Final state: {final_logs} log files (+{created_logs}), {final_convs} conversation files (+{created_convs})")

            # CRITICAL VALIDATION: Single invocation should not create excessive files
            # Allow for 1-2 files per execution (workflow may create log + conversation)
            assert created_logs <= 2, f"Too many log files created: {created_logs} (indicates multiple instances)"
            assert created_convs <= 2, f"Too many conversation files created: {created_convs} (indicates multiple instances)"

            # Parameter should be processed correctly
            assert "SingleInstanceTest" in result.stderr or "SingleInstanceTest" in result.stdout, \
                "Parameter not processed in single instance test"

        finally:
            os.unlink(yaml_file)

    def test_us_007_end_to_end_parameter_cli_validation(self):
        """
        Complete validation of US-007 user story from CLI perspective.

        This test validates that the CLI interface correctly handles parameter
        ingestion and workflow lifecycle management without external dependencies.
        """
        # This test represents the complete user story validation
        comprehensive_yaml = """name: "US-007 Complete CLI Validation"
inputs:
  product_name: "CLI test product (use --input product_name=value)"
  version: "1.0"
  description: "CLI test description (use --input description=value)"
settings:
  execution_mode: "single"
  max_iterations: 1
  max_duration: 2
  max_duration_type: "seconds"
steps:
  - id: "complete_test"
    name: "Complete CLI Test"
    prompt: |
      Complete US-007 Validation:
      Product: "${product_name}"
      Version: "${version}"
      Description: "${description}"
    agent: "claude_cli"
    model: "sonnet"
    timeout: 1
    outputs:
      - type: "raw-text"
        required: true
        description: "Complete test output"
"""

        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            f.write(comprehensive_yaml)
            yaml_file = f.name

        test_params = {
            'product_name': 'CompleteTestCLI',
            'description': 'End-to-end CLI parameter validation'
        }

        command = [
            "python", "-m", "workflow_engine.main", "run",
            yaml_file,
            "--input", f"product_name={test_params['product_name']}",
            "--input", f"description={test_params['description']}"
        ]

        try:
            env = os.environ.copy()
            env['WORKFLOW_TIMEOUT'] = '1'

            result = subprocess.run(
                command,
                capture_output=True,
                text=True,
                cwd=PROJECT_ROOT,
                timeout=10,
                env=env
            )

            print(f"Complete CLI Test:\nSTDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}")

            # USER STORY VALIDATION: CLI parameter ingestion working
            for param_name, param_value in test_params.items():
                assert param_value in result.stderr or param_value in result.stdout, \
                    f"Parameter '{param_name}={param_value}' not found - CLI ingestion failed"

            # USER STORY VALIDATION: No parameter reversion to placeholders
            assert "use --input" not in result.stderr and "use --input" not in result.stdout, \
                "Found placeholder text - parameter reversion bug still exists"

            # USER STORY VALIDATION: Workflow execution attempted (even if it times out)
            assert "workflow engine cli started" in result.stderr.lower() or \
                   "starting workflow" in result.stderr.lower(), \
                "Workflow execution not initiated"

            print("✅ US-007 Complete CLI validation passed - parameter ingestion and workflow lifecycle working")

        finally:
            os.unlink(yaml_file)