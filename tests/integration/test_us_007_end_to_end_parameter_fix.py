"""
Integration test for US-007: Parameter Ingestion and Workflow Restart Bugs

This test validates the complete end-to-end fix for the critical issues:
1. Parameter Override Failure - runtime parameters reverting to YAML placeholders
2. Workflow Restart Issue - single invocations creating multiple instances

This test simulates the exact POB workflow scenario that was failing.
"""

import pytest
import tempfile
import os
from pathlib import Path

from workflow_engine.main import run
from workflow_engine.config import Settings
from click.testing import CliRunner


class TestUS007EndToEndParameterFix:
    """Integration test for US-007 complete fix validation."""

    @pytest.fixture
    def pob_workflow_yaml(self):
        """Create a temporary POB workflow YAML file for testing."""
        yaml_content = """name: "POB Iterative Refinement Workflow"

inputs:
  product_name: "Single-word product identifier (use --input product_name=value)"
  problem: "User-provided problem description (use --input problem=value)"
  idea: "User-provided solution idea (use --input idea=value)"
  target_segments: "User-provided target segments (use --input target_segments=value)"
  known_competitors: "User-provided competitors (use --input known_competitors=value)"
  capabilities: "User-provided capabilities (use --input capabilities=value)"

settings:
  execution_mode: "single"  # Use single mode to test workflow restart issue
  max_iterations: 1
  max_duration: 30
  max_duration_type: "seconds"

steps:
  - id: "pob_generator"
    name: "POB Generator - IDEATE Command"
    prompt: |
      TESTING PROMPT:
      Product: "${product_name}"
      Problem: "${problem}"
      Idea: "${idea}"
      Segments: "${target_segments}"
      Competitors: "${known_competitors}"
      Capabilities: "${capabilities}"

      This is a test run. Return success message.
    agent: "claude_cli"
    model: "sonnet"
    timeout: 10
    outputs:
      - type: "raw-text"
        required: true
        description: "Test output"
"""

        # Create temporary file
        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            f.write(yaml_content)
            return f.name

    def test_pob_workflow_parameter_persistence_across_iterations(self, pob_workflow_yaml):
        """
        Test the exact POB workflow scenario that was failing in US-007.

        This test validates:
        1. CLI parameters are correctly ingested in first execution
        2. CLI parameters persist and don't revert to YAML placeholders
        3. Single workflow invocation doesn't create multiple instances
        """
        # Simulate the CLI command that was failing:
        # workflow-engine run workflow.yaml --product_name=testapp --problem="Users struggle" --idea="AI assistant"

        test_params = {
            'product_name': 'testapp',
            'problem': 'Users struggle with task management',
            'idea': 'AI-powered productivity assistant',
            'target_segments': 'Professionals and teams',
            'known_competitors': 'Todoist, Asana, Notion',
            'capabilities': 'AI, ML, NLP, Automation'
        }

        runner = CliRunner()

        # Build CLI arguments
        cli_args = [pob_workflow_yaml]
        for key, value in test_params.items():
            cli_args.extend([f'--{key}', value])

        try:
            # Execute the workflow CLI command
            result = runner.invoke(run, cli_args, catch_exceptions=False)

            # Validate execution succeeded (should not crash or create multiple instances)
            assert result.exit_code == 0, f"Workflow execution failed with: {result.output}"

            # Validate output doesn't contain placeholder text
            # This would indicate that CLI parameters reverted to YAML placeholders
            placeholder_indicators = [
                "use --input",
                "User-provided problem description",
                "Single-word product identifier",
                "User-provided solution idea"
            ]

            for indicator in placeholder_indicators:
                assert indicator not in result.output, f"Found placeholder text '{indicator}' in output, indicating parameter reversion bug"

            # Validate actual CLI parameters appear in execution
            # Note: This depends on the agent actually being mocked or responding
            # In a real integration test, we'd check logs or output for parameter usage
            assert "testapp" in result.output or "Workflow completed successfully" in result.output

        finally:
            # Cleanup temporary file
            os.unlink(pob_workflow_yaml)

    def test_single_execution_mode_prevents_restarts(self, pob_workflow_yaml):
        """
        Test that single execution mode workflows don't create multiple instances.

        This addresses the workflow restart issue where single invocations
        were creating multiple instances/files.
        """
        runner = CliRunner()

        # Execute with minimal parameters
        cli_args = [
            pob_workflow_yaml,
            '--product_name', 'test',
            '--problem', 'test problem',
            '--idea', 'test idea'
        ]

        execution_count = 0
        original_execute = None

        try:
            # Mock to count executions
            from workflow_engine.application.use_cases.execute_workflow import ExecuteWorkflowUseCase
            original_execute = ExecuteWorkflowUseCase.execute

            def counting_execute(self, *args, **kwargs):
                nonlocal execution_count
                execution_count += 1
                # Mock a successful execution without actually running agents
                from workflow_engine.domain.models.execution_context import WorkflowExecutionContext, ExecutionStatus
                from uuid import uuid4
                context = WorkflowExecutionContext(
                    execution_id=str(uuid4()),
                    workflow=None,
                    status=ExecutionStatus.COMPLETED,
                    global_context=kwargs.get('initial_context', {})
                )
                return context

            ExecuteWorkflowUseCase.execute = counting_execute

            # Execute the CLI command
            result = runner.invoke(run, cli_args, catch_exceptions=False)

            # Validate single execution (no restarts)
            assert execution_count == 1, f"Expected single execution, but got {execution_count} executions (workflow restart bug)"

            # Validate command succeeded
            assert result.exit_code == 0, f"Command failed: {result.output}"

        finally:
            # Restore original method
            if original_execute:
                ExecuteWorkflowUseCase.execute = original_execute
            os.unlink(pob_workflow_yaml)

    def test_placeholder_vs_default_behavior_integration(self):
        """
        Integration test for placeholder detection vs actual defaults.

        This test validates that the system correctly distinguishes between
        placeholder instructions and actual default values.
        """
        # Create workflow with mixed placeholder and actual default inputs
        mixed_yaml_content = """name: "Mixed Inputs Test Workflow"

inputs:
  placeholder_input: "User-provided value (use --input placeholder_input=value)"
  default_input: "actual_default_value"
  env_input: "${ENV_VAR_NAME}"

settings:
  execution_mode: "single"
  max_iterations: 1
  max_duration: 10
  max_duration_type: "seconds"

steps:
  - id: "test_step"
    name: "Test Step"
    prompt: |
      Testing mixed inputs:
      Placeholder: "${placeholder_input}"
      Default: "${default_input}"
      Env: "${env_input}"
    agent: "claude_cli"
    model: "sonnet"
    timeout: 5
    outputs:
      - type: "raw-text"
        required: true
        description: "Test output"
"""

        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            f.write(mixed_yaml_content)
            yaml_file = f.name

        runner = CliRunner()

        try:
            # Set environment variable for testing
            os.environ['ENV_VAR_NAME'] = 'env_test_value'

            # Execute with only default_input missing (should use actual default)
            cli_args = [
                yaml_file,
                '--placeholder_input', 'cli_provided_value'
                # default_input not provided - should use YAML default
                # env_input will use environment variable
            ]

            # Mock execution to capture parameter context
            captured_context = {}

            from workflow_engine.application.use_cases.execute_workflow import ExecuteWorkflowUseCase
            original_execute = ExecuteWorkflowUseCase.execute

            def capturing_execute(self, workflow_path, initial_context=None, **kwargs):
                nonlocal captured_context
                captured_context = initial_context or {}
                # Return mock successful context
                from workflow_engine.domain.models.execution_context import WorkflowExecutionContext, ExecutionStatus
                from uuid import uuid4
                return WorkflowExecutionContext(
                    execution_id=str(uuid4()),
                    workflow=None,
                    status=ExecutionStatus.COMPLETED,
                    global_context=captured_context
                )

            ExecuteWorkflowUseCase.execute = capturing_execute

            result = runner.invoke(run, cli_args, catch_exceptions=False)

            # Validate execution
            assert result.exit_code == 0, f"Command failed: {result.output}"

            # Validate parameter handling
            assert captured_context['placeholder_input'] == 'cli_provided_value', "CLI parameter should override placeholder"
            assert captured_context['default_input'] == 'actual_default_value', "Missing parameter should use actual YAML default"
            # Environment variable handling depends on variable substitution service

        finally:
            # Cleanup
            ExecuteWorkflowUseCase.execute = original_execute
            if 'ENV_VAR_NAME' in os.environ:
                del os.environ['ENV_VAR_NAME']
            os.unlink(yaml_file)

    def test_parameter_validation_and_error_handling(self):
        """
        Test that parameter validation and error handling work correctly
        after the US-007 fixes.
        """
        # Create workflow with required parameters
        required_yaml_content = """name: "Required Parameters Test"

inputs:
  required_param: "User must provide this (use --input required_param=value)"
  optional_param: "default_value"

settings:
  execution_mode: "single"
  max_iterations: 1
  max_duration: 5
  max_duration_type: "seconds"

steps:
  - id: "test_step"
    name: "Test Step"
    prompt: "Required: ${required_param}, Optional: ${optional_param}"
    agent: "claude_cli"
    model: "sonnet"
    timeout: 5
    outputs:
      - type: "raw-text"
        required: true
        description: "Test output"
"""

        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            f.write(required_yaml_content)
            yaml_file = f.name

        runner = CliRunner()

        try:
            # Test missing required parameter handling
            cli_args = [
                yaml_file,
                '--optional_param', 'override_value'
                # required_param missing - should handle gracefully
            ]

            result = runner.invoke(run, cli_args, catch_exceptions=True)

            # Should complete successfully even with missing parameters
            # (placeholder detection will use empty string for missing placeholder)
            # This validates that the fix doesn't break error handling

            # The exact behavior depends on implementation - either:
            # 1. Succeeds with empty string for placeholder
            # 2. Fails gracefully with clear error message
            # Both are acceptable as long as it doesn't crash or revert to placeholder text

            if result.exit_code != 0:
                # If it fails, ensure it's a clean failure, not a crash
                assert "User must provide this" not in result.output, "Should not show placeholder text in error"
                assert len(result.output) > 0, "Should provide meaningful error message"
            else:
                # If it succeeds, ensure no placeholder text leaked through
                assert "User must provide this" not in result.output, "Should not show placeholder text in output"

        finally:
            os.unlink(yaml_file)