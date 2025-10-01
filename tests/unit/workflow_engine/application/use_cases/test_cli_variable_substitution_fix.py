"""
Test suite for CLI Variable Substitution Fix

Tests the critical bug where CLI parameters are not being used for variable substitution.
Instead, YAML default values are used, breaking the CLI interface consistency.

Following TDD: RED (failing test) -> GREEN (fix) -> REFACTOR (improve)
"""

import pytest
from unittest.mock import Mock, AsyncMock
from typing import Dict, Any

from workflow_engine.application.use_cases.execute_workflow import ExecuteWorkflowUseCase
from workflow_engine.domain.models.workflow import Workflow, WorkflowInput, WorkflowSettings, ExecutionMode
from workflow_engine.domain.models.step import Step, AgentType
from workflow_engine.domain.services.variable_substitution_service import VariableSubstitutionService


class TestCLIVariableSubstitutionFix:
    """Test CLI parameter priority over YAML defaults in variable substitution"""

    def setup_method(self):
        """Set up mocks for testing ExecuteWorkflowUseCase"""
        self.mock_workflow_parser = Mock()
        self.mock_agent_factory = Mock()
        self.mock_file_system = Mock()
        self.mock_variable_substitution_service = Mock(spec=VariableSubstitutionService)
        self.mock_iteration_management_service = Mock()
        self.mock_output_validation_service = Mock()
        self.mock_file_processing_service = Mock()
        self.mock_metrics_service = Mock()
        self.mock_timeout_management_service = Mock()
        self.mock_conversation_markdown_service = Mock()

        # Set up the ExecuteWorkflowUseCase with mocked dependencies
        self.use_case = ExecuteWorkflowUseCase(
            workflow_parser=self.mock_workflow_parser,
            agent_factory=self.mock_agent_factory,
            file_system=self.mock_file_system,
            variable_substitution_service=self.mock_variable_substitution_service,
            iteration_management_service=self.mock_iteration_management_service,
            output_validation_service=self.mock_output_validation_service,
            file_processing_service=self.mock_file_processing_service,
            metrics_service=self.mock_metrics_service,
            timeout_management_service=self.mock_timeout_management_service,
            conversation_markdown_service=self.mock_conversation_markdown_service,
        )

    def test_cli_parameters_override_yaml_defaults_in_variable_substitution(self):
        """
        CRITICAL BUG TEST: CLI parameters should override YAML defaults in variable substitution

        This test demonstrates the current broken behavior where:
        - CLI provides: --input problem="Real CLI Problem"
        - YAML defines: inputs: [WorkflowInput(name="problem", value="YAML Default")]
        - BROKEN: Variable substitution uses "YAML Default" instead of "Real CLI Problem"
        - EXPECTED: Variable substitution should use "Real CLI Problem"
        """
        # Setup workflow with YAML default values
        workflow = Workflow(
            name="CLI Override Test",
            inputs=[
                WorkflowInput(name="problem", value="YAML Default Problem"),
                WorkflowInput(name="idea", value="YAML Default Idea")
            ],
            settings=WorkflowSettings(execution_mode=ExecutionMode.SINGLE, max_iterations=1),
            steps=[
                Step(
                    id="test_step",
                    name="Test Step",
                    prompt="Problem: {problem}, Idea: {idea}",
                    agent=AgentType.CLAUDE_CLI,
                    model="sonnet"
                )
            ]
        )

        # CLI context (what user actually provides via --input flags)
        cli_context = {
            "problem": "Real CLI Problem Description",
            "idea": "Real CLI Solution Idea"
        }

        # Expected behavior: Variable substitution should use CLI values, not YAML defaults
        expected_substitution_context = {
            "problem": "Real CLI Problem Description",  # From CLI, not YAML
            "idea": "Real CLI Solution Idea"           # From CLI, not YAML
        }

        # This test will capture what substitution context is actually passed
        actual_substitution_context = None

        def capture_substitution_context(prompt, context, execution_context=None):
            nonlocal actual_substitution_context
            actual_substitution_context = context.copy()
            return "substituted_prompt"

        self.mock_variable_substitution_service.substitute_with_execution_context.side_effect = capture_substitution_context

        # Mock other dependencies for minimal test execution
        self.mock_file_system.read_file.return_value = "mock yaml content"
        self.mock_workflow_parser.parse.return_value = workflow

        # Mock agent for health check and execution
        mock_agent = AsyncMock()
        mock_agent.health_check.return_value = True
        mock_agent.execute_step.return_value = "mock output"
        self.mock_agent_factory.create_agent.return_value = mock_agent

        # Mock iteration management to run single iteration
        mock_decision = Mock()
        mock_decision.should_continue = True
        self.mock_iteration_management_service.should_start_next_iteration.side_effect = [
            mock_decision,  # Start first iteration
            Mock(should_continue=False)  # End after first iteration
        ]

        # Mock timeout management
        mock_timeout_result = Mock()
        mock_timeout_result.timed_out = False
        self.mock_timeout_management_service.check_workflow_timeout.return_value = mock_timeout_result

        # Mock output validation
        self.mock_output_validation_service.validate_and_sanitize.return_value = "validated output"

        # Execute the workflow with CLI context
        import asyncio

        async def run_test():
            try:
                await self.use_case.execute("test_workflow.yaml", initial_context=cli_context)
            except Exception as e:
                # We expect some exceptions due to mocking, but we care about the substitution context
                pass

        asyncio.run(run_test())

        # CRITICAL ASSERTION: Variable substitution should use CLI values, not YAML defaults
        assert actual_substitution_context is not None, "Variable substitution was not called"

        # BUG: This will currently FAIL because ExecuteWorkflowUseCase uses workflow_input.value
        # instead of CLI context values
        assert actual_substitution_context["problem"] == "Real CLI Problem Description", \
            f"Expected CLI value 'Real CLI Problem Description' but got '{actual_substitution_context.get('problem')}'"

        assert actual_substitution_context["idea"] == "Real CLI Solution Idea", \
            f"Expected CLI value 'Real CLI Solution Idea' but got '{actual_substitution_context.get('idea')}'"

    def test_cli_parameters_take_precedence_when_yaml_has_arg_references(self):
        """
        Test the broken {arg1}, {arg2} pattern that should be replaced with CLI parameters

        Current broken state:
        - YAML: WorkflowInput(name="problem", value="{arg1}")
        - CLI: --input problem="Real Value"
        - BROKEN: Variable substitution tries to resolve {arg1} which doesn't exist
        - EXPECTED: Variable substitution should use CLI value "Real Value"
        """
        # Setup workflow with broken {arg1}, {arg2} references
        workflow = Workflow(
            name="Broken Arg Reference Test",
            inputs=[
                WorkflowInput(name="problem", value="{arg1}"),  # BROKEN reference
                WorkflowInput(name="idea", value="{arg2}")     # BROKEN reference
            ],
            settings=WorkflowSettings(execution_mode=ExecutionMode.SINGLE, max_iterations=1),
            steps=[
                Step(
                    id="test_step",
                    name="Test Step",
                    prompt="Problem: {problem}, Idea: {idea}",
                    agent=AgentType.CLAUDE_CLI,
                    model="sonnet"
                )
            ]
        )

        # CLI context (actual working parameters)
        cli_context = {
            "problem": "Working CLI Problem",
            "idea": "Working CLI Idea"
        }

        actual_substitution_context = None

        def capture_substitution_context(prompt, context, execution_context=None):
            nonlocal actual_substitution_context
            actual_substitution_context = context.copy()
            return "substituted_prompt"

        self.mock_variable_substitution_service.substitute_with_execution_context.side_effect = capture_substitution_context

        # Mock dependencies (minimal setup)
        self.mock_file_system.read_file.return_value = "mock yaml"
        self.mock_workflow_parser.parse.return_value = workflow

        mock_agent = AsyncMock()
        mock_agent.health_check.return_value = True
        mock_agent.execute_step.return_value = "mock output"
        self.mock_agent_factory.create_agent.return_value = mock_agent

        mock_decision = Mock()
        mock_decision.should_continue = True
        self.mock_iteration_management_service.should_start_next_iteration.side_effect = [
            mock_decision,
            Mock(should_continue=False)
        ]

        mock_timeout_result = Mock()
        mock_timeout_result.timed_out = False
        self.mock_timeout_management_service.check_workflow_timeout.return_value = mock_timeout_result

        self.mock_output_validation_service.validate_and_sanitize.return_value = "validated output"

        # Execute workflow
        import asyncio

        async def run_test():
            try:
                await self.use_case.execute("test_workflow.yaml", initial_context=cli_context)
            except Exception:
                pass

        asyncio.run(run_test())

        # CRITICAL ASSERTION: Should use CLI values, not broken {arg1}, {arg2} references
        assert actual_substitution_context is not None

        # Currently this will FAIL because the code uses workflow_input.value which contains "{arg1}"
        # instead of the CLI context value
        assert actual_substitution_context["problem"] == "Working CLI Problem", \
            f"Expected CLI value but got: {actual_substitution_context.get('problem')}"

        assert actual_substitution_context["idea"] == "Working CLI Idea", \
            f"Expected CLI value but got: {actual_substitution_context.get('idea')}"

    def test_missing_cli_parameter_uses_yaml_default_as_fallback(self):
        """
        Test that YAML defaults are used as fallback when CLI parameters are missing

        Expected behavior:
        - CLI provides: --input problem="CLI Value" (but not idea)
        - YAML defines: problem="YAML Problem", idea="YAML Idea"
        - Expected: problem uses CLI, idea uses YAML default
        """
        workflow = Workflow(
            name="Fallback Test",
            inputs=[
                WorkflowInput(name="problem", value="YAML Default Problem"),
                WorkflowInput(name="idea", value="YAML Default Idea")
            ],
            settings=WorkflowSettings(execution_mode=ExecutionMode.SINGLE, max_iterations=1),
            steps=[
                Step(
                    id="test_step",
                    name="Test Step",
                    prompt="Problem: {problem}, Idea: {idea}",
                    agent=AgentType.CLAUDE_CLI,
                    model="sonnet"
                )
            ]
        )

        # CLI context with only one parameter
        cli_context = {
            "problem": "CLI Override Value"
            # idea is missing - should fallback to YAML default
        }

        actual_substitution_context = None

        def capture_substitution_context(prompt, context, execution_context=None):
            nonlocal actual_substitution_context
            actual_substitution_context = context.copy()
            return "substituted_prompt"

        self.mock_variable_substitution_service.substitute_with_execution_context.side_effect = capture_substitution_context

        # Mock dependencies
        self.mock_file_system.read_file.return_value = "mock yaml"
        self.mock_workflow_parser.parse.return_value = workflow

        mock_agent = AsyncMock()
        mock_agent.health_check.return_value = True
        mock_agent.execute_step.return_value = "mock output"
        self.mock_agent_factory.create_agent.return_value = mock_agent

        mock_decision = Mock()
        mock_decision.should_continue = True
        self.mock_iteration_management_service.should_start_next_iteration.side_effect = [
            mock_decision,
            Mock(should_continue=False)
        ]

        mock_timeout_result = Mock()
        mock_timeout_result.timed_out = False
        self.mock_timeout_management_service.check_workflow_timeout.return_value = mock_timeout_result

        self.mock_output_validation_service.validate_and_sanitize.return_value = "validated output"

        # Execute workflow
        import asyncio

        async def run_test():
            try:
                await self.use_case.execute("test_workflow.yaml", initial_context=cli_context)
            except Exception:
                pass

        asyncio.run(run_test())

        # Assertions for fallback behavior
        assert actual_substitution_context is not None

        # CLI value should override YAML default
        assert actual_substitution_context["problem"] == "CLI Override Value"

        # Missing CLI parameter should fallback to YAML default
        assert actual_substitution_context["idea"] == "YAML Default Idea"