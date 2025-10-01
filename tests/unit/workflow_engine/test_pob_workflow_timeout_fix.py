"""Test POB workflow timeout handling after fixes."""

import pytest
from pathlib import Path

from workflow_engine.infrastructure.parsers.yaml_parser import YamlParser


class TestPOBWorkflowTimeoutFix:
    """Test that POB workflow timeout configuration is correct after fixes."""

    @pytest.fixture
    def workflow_parser(self):
        """Create workflow parser."""
        return YamlParser()

    def test_pob_workflow_step_timeouts_are_sufficient(self, workflow_parser):
        """Test that POB workflow step timeouts are set to reasonable values."""
        # Read the POB workflow file
        pob_workflow_path = "/Users/sagarpratapsingh/dev/highpair/agentic-workflows/product-development/workflows/wf-product-opportunity-brief.yaml"

        if not Path(pob_workflow_path).exists():
            pytest.skip("POB workflow file not found")

        # Parse the workflow
        with open(pob_workflow_path, 'r') as f:
            workflow_content = f.read()

        workflow = workflow_parser.parse(workflow_content)

        # Verify workflow timeout settings
        assert workflow.settings.max_duration == 7200  # 2 hours
        assert workflow.settings.max_duration_type.value == "seconds"

        # Verify step timeouts are sufficient for complex operations
        pob_generator_step = None
        pob_reviewer_step = None

        for step in workflow.steps:
            if step.id == "pob_generator":
                pob_generator_step = step
            elif step.id == "pob_reviewer":
                pob_reviewer_step = step

        assert pob_generator_step is not None, "POB generator step not found"
        assert pob_reviewer_step is not None, "POB reviewer step not found"

        # Verify sufficient timeouts for complex IDEATE command execution
        assert pob_generator_step.timeout >= 900, f"POB generator timeout {pob_generator_step.timeout}s is too low for IDEATE command"
        assert pob_reviewer_step.timeout >= 600, f"POB reviewer timeout {pob_reviewer_step.timeout}s is too low for analysis"

    def test_workflow_timeout_is_sufficient_for_multiple_iterations(self, workflow_parser):
        """Test that overall workflow timeout allows for multiple iterations."""
        pob_workflow_path = "/Users/sagarpratapsingh/dev/highpair/agentic-workflows/product-development/workflows/wf-product-opportunity-brief.yaml"

        if not Path(pob_workflow_path).exists():
            pytest.skip("POB workflow file not found")

        with open(pob_workflow_path, 'r') as f:
            workflow_content = f.read()

        workflow = workflow_parser.parse(workflow_content)

        # Calculate total step timeout per iteration
        total_step_timeout_per_iteration = sum(step.timeout or 300 for step in workflow.steps)

        # Verify workflow timeout allows for at least max_iterations with some buffer
        max_iterations = workflow.settings.max_iterations
        workflow_timeout = workflow.settings.max_duration

        # Should allow for all iterations plus 50% buffer
        minimum_required_timeout = total_step_timeout_per_iteration * max_iterations * 1.5

        assert workflow_timeout >= minimum_required_timeout, (
            f"Workflow timeout {workflow_timeout}s is insufficient for {max_iterations} iterations "
            f"(need at least {minimum_required_timeout}s)"
        )

    def test_config_default_timeout_supports_complex_operations(self):
        """Test that config default timeout supports complex operations."""
        from workflow_engine.config import settings

        # Default agent timeout should be sufficient for complex operations
        assert settings.AGENT_COMMAND_TIMEOUT_SECONDS >= 3600, (
            f"Default agent timeout {settings.AGENT_COMMAND_TIMEOUT_SECONDS}s is too low for complex operations"
        )

    def test_claude_cli_agent_default_timeout_is_reasonable(self):
        """Test that Claude CLI agent default timeout is reasonable."""
        from workflow_engine.infrastructure.agents.claude_cli_agent import DEFAULT_TIMEOUT_SECONDS

        # Default timeout should be at least 15 minutes for complex operations
        assert DEFAULT_TIMEOUT_SECONDS >= 900, (
            f"Claude CLI agent default timeout {DEFAULT_TIMEOUT_SECONDS}s is too low"
        )