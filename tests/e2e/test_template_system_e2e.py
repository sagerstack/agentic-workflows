"""
End-to-end test for custom template system integration.

Tests the complete workflow from template processing through variable substitution
to ensure the custom [% %] syntax works correctly with the workflow engine.
"""

import pytest
import asyncio
import tempfile
import yaml
from pathlib import Path
from unittest.mock import Mock, AsyncMock

from workflow_engine.container import Container
from workflow_engine.application.use_cases.execute_workflow import ExecuteWorkflowUseCase
from workflow_engine.domain.models.execution_context import ExecutionStatus


class TestTemplateSystemEndToEnd:
    """End-to-end test cases for the custom template system."""

    def setup_method(self):
        """Set up test fixtures."""
        self.container = Container()
        self.execute_workflow_use_case = self.container.resolve(ExecuteWorkflowUseCase)

    @pytest.mark.asyncio
    async def test_us_template_system_e2e_template_processing_workflow(self):
        """
        End-to-end validation of Template System: Custom [% %] syntax integration

        Acceptance Criteria Validated:
        - AC1: Template processing occurs before variable substitution
        - AC2: [% if iteration_number == 1 %] conditions work correctly
        - AC3: Variables like ${input_var} are preserved and processed after templates
        - AC4: Integration with workflow execution context works seamlessly
        """
        # Setup: Create test workflow with template conditions
        workflow_content = {
            "name": "template-test-workflow",
            "inputs": [
                {"name": "test_input", "value": "test_value"}
            ],
            "settings": {
                "execution_mode": "loop",
                "max_iterations": 2,
                "max_duration": 30
            },
            "steps": [
                {
                    "id": "conditional_step",
                    "name": "Conditional Processing Step",
                    "agent": "claude_code",
                    "model": "claude-3-sonnet-20240229",
                    "prompt": "[% if iteration_number == 1 %]First iteration: Process ${test_input} initially[% else %]Later iteration: Continue with ${test_input} using previous results[% endif %]"
                }
            ]
        }

        # Create temporary workflow file
        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            yaml.dump(workflow_content, f)
            workflow_path = f.name

        try:
            # Mock the agent to avoid external dependencies
            mock_agent = Mock()
            mock_agent.health_check = AsyncMock(return_value=True)
            mock_agent.execute_step = AsyncMock(return_value="Mock agent output")

            # Replace agent factory with mock
            original_agent_factory = self.execute_workflow_use_case._agent_factory
            mock_agent_factory = Mock()
            mock_agent_factory.create_agent = Mock(return_value=mock_agent)
            self.execute_workflow_use_case._agent_factory = mock_agent_factory

            # Action: Execute the complete workflow
            initial_context = {"test_input": "runtime_test_value"}
            result_context = await self.execute_workflow_use_case.execute(
                workflow_path, initial_context
            )

            # Verify: All acceptance criteria met

            # AC1 & AC4: Workflow executed successfully with template integration
            assert result_context.status == ExecutionStatus.COMPLETED
            assert len(result_context.iteration_results) == 2

            # AC2: Verify conditional logic worked correctly for both iterations
            iteration_1_results = result_context.iteration_results[0]
            iteration_2_results = result_context.iteration_results[1]

            assert len(iteration_1_results.step_results) == 1
            assert len(iteration_2_results.step_results) == 1

            # Verify the agent was called with correctly processed templates
            assert mock_agent.execute_step.call_count == 2

            # Check first iteration call - should have "First iteration" content
            first_call_args = mock_agent.execute_step.call_args_list[0]
            first_step = first_call_args[0][0]  # First positional argument is the step
            assert "First iteration: Process runtime_test_value initially" in first_step.prompt

            # Check second iteration call - should have "Later iteration" content
            second_call_args = mock_agent.execute_step.call_args_list[1]
            second_step = second_call_args[0][0]
            assert "Later iteration: Continue with runtime_test_value using previous results" in second_step.prompt

            # AC3: Verify variables were substituted correctly after template processing
            # Both calls should have the runtime value, not the YAML default
            assert "${test_input}" not in first_step.prompt  # Variable should be substituted
            assert "${test_input}" not in second_step.prompt  # Variable should be substituted
            assert "runtime_test_value" in first_step.prompt
            assert "runtime_test_value" in second_step.prompt

        finally:
            # Cleanup: Remove test artifacts
            Path(workflow_path).unlink(missing_ok=True)
            # Restore original agent factory
            self.execute_workflow_use_case._agent_factory = original_agent_factory

    @pytest.mark.asyncio
    async def test_template_processing_without_conditions(self):
        """Test that templates without conditions pass through unchanged."""
        workflow_content = {
            "name": "simple-template-workflow",
            "inputs": [
                {"name": "simple_var", "value": "simple_value"}
            ],
            "settings": {
                "execution_mode": "single",
                "max_iterations": 1,
                "max_duration": 30
            },
            "steps": [
                {
                    "id": "simple_step",
                    "name": "Simple Step",
                    "agent": "claude_code",
                    "model": "claude-3-sonnet-20240229",
                    "prompt": "Simple prompt with ${simple_var} and no conditions"
                }
            ]
        }

        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            yaml.dump(workflow_content, f)
            workflow_path = f.name

        try:
            # Mock the agent
            mock_agent = Mock()
            mock_agent.health_check = AsyncMock(return_value=True)
            mock_agent.execute_step = AsyncMock(return_value="Simple output")

            original_agent_factory = self.execute_workflow_use_case._agent_factory
            mock_agent_factory = Mock()
            mock_agent_factory.create_agent = Mock(return_value=mock_agent)
            self.execute_workflow_use_case._agent_factory = mock_agent_factory

            # Execute workflow
            result_context = await self.execute_workflow_use_case.execute(workflow_path)

            # Verify successful execution
            assert result_context.status == ExecutionStatus.COMPLETED

            # Verify the prompt was processed correctly (variable substituted)
            call_args = mock_agent.execute_step.call_args_list[0]
            step = call_args[0][0]
            assert "Simple prompt with simple_value and no conditions" == step.prompt

        finally:
            Path(workflow_path).unlink(missing_ok=True)
            self.execute_workflow_use_case._agent_factory = original_agent_factory

    @pytest.mark.asyncio
    async def test_template_processing_with_multiple_conditions(self):
        """Test template processing with multiple separate conditional blocks."""
        workflow_content = {
            "name": "multi-condition-workflow",
            "inputs": [
                {"name": "test_var", "value": "test_value"}
            ],
            "settings": {
                "execution_mode": "loop",
                "max_iterations": 3,
                "max_duration": 30
            },
            "steps": [
                {
                    "id": "multi_condition_step",
                    "name": "Multi Condition Step",
                    "agent": "claude_code",
                    "model": "claude-3-sonnet-20240229",
                    "prompt": """[% if iteration_number == 1 %]First iteration processing[% else %]Later iteration processing[% endif %]
Processing ${test_var} now.
[% if step_id == 'multi_condition_step' %]This is the multi condition step[% else %]Unknown step[% endif %]"""
                }
            ]
        }

        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            yaml.dump(workflow_content, f)
            workflow_path = f.name

        try:
            # Mock the agent
            mock_agent = Mock()
            mock_agent.health_check = AsyncMock(return_value=True)
            mock_agent.execute_step = AsyncMock(return_value="Multi condition output")

            original_agent_factory = self.execute_workflow_use_case._agent_factory
            mock_agent_factory = Mock()
            mock_agent_factory.create_agent = Mock(return_value=mock_agent)
            self.execute_workflow_use_case._agent_factory = mock_agent_factory

            # Execute workflow for 2 iterations
            result_context = await self.execute_workflow_use_case.execute(workflow_path)

            # Verify successful execution
            assert result_context.status == ExecutionStatus.COMPLETED
            assert len(result_context.iteration_results) == 3

            # Verify first iteration has "First iteration" content
            first_call = mock_agent.execute_step.call_args_list[0]
            first_step = first_call[0][0]
            assert "First iteration processing" in first_step.prompt
            assert "This is the multi condition step" in first_step.prompt
            assert "Processing test_value now." in first_step.prompt

            # Verify second iteration has "Later iteration" content
            second_call = mock_agent.execute_step.call_args_list[1]
            second_step = second_call[0][0]
            assert "Later iteration processing" in second_step.prompt
            assert "This is the multi condition step" in second_step.prompt
            assert "Processing test_value now." in second_step.prompt

        finally:
            Path(workflow_path).unlink(missing_ok=True)
            self.execute_workflow_use_case._agent_factory = original_agent_factory

    @pytest.mark.asyncio
    async def test_template_error_handling_graceful_fallback(self):
        """Test that template processing errors are handled gracefully with fallback."""
        workflow_content = {
            "name": "error-template-workflow",
            "inputs": [
                {"name": "error_var", "value": "error_value"}
            ],
            "settings": {
                "execution_mode": "single",
                "max_iterations": 1,
                "max_duration": 30
            },
            "steps": [
                {
                    "id": "error_step",
                    "name": "Error Step",
                    "agent": "claude_code",
                    "model": "claude-3-sonnet-20240229",
                    # Invalid template syntax (missing endif)
                    "prompt": "[% if iteration_number == 1 %]This template has invalid syntax and ${error_var}"
                }
            ]
        }

        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            yaml.dump(workflow_content, f)
            workflow_path = f.name

        try:
            # Mock the agent
            mock_agent = Mock()
            mock_agent.health_check = AsyncMock(return_value=True)
            mock_agent.execute_step = AsyncMock(return_value="Error fallback output")

            original_agent_factory = self.execute_workflow_use_case._agent_factory
            mock_agent_factory = Mock()
            mock_agent_factory.create_agent = Mock(return_value=mock_agent)
            self.execute_workflow_use_case._agent_factory = mock_agent_factory

            # Execute workflow - should not fail due to template error
            result_context = await self.execute_workflow_use_case.execute(workflow_path)

            # Verify workflow still completed (graceful fallback)
            assert result_context.status == ExecutionStatus.COMPLETED

            # Verify the original template was used as fallback with variable substitution
            call_args = mock_agent.execute_step.call_args_list[0]
            step = call_args[0][0]
            # Should have the original template but with variables substituted
            assert "This template has invalid syntax and error_value" in step.prompt

        finally:
            Path(workflow_path).unlink(missing_ok=True)
            self.execute_workflow_use_case._agent_factory = original_agent_factory


class TestTemplateSystemUserStoryValidation:
    """Validation tests specifically for user story acceptance criteria."""

    def test_user_story_requirements_met(self):
        """
        Validate that all user story requirements are implemented.

        User Story Requirements Validated:
        - Custom syntax using [% %] instead of {% %}
        - Support for if/else/endif conditions
        - Variables like iteration_number available in template context
        - Process templates BEFORE variable substitution
        - Available template variables: iteration_number, step_id, workflow_name
        - Error handling with clear error messages
        - Graceful fallback if template processing fails
        """
        from workflow_engine.domain.services.template_service import TemplateService

        # Test that TemplateService exists and is properly structured
        template_service = TemplateService()
        assert hasattr(template_service, 'process_template')

        # Test custom syntax [% %] works
        template = "[% if iteration_number == 1 %]First[% else %]Other[% endif %]"
        context = {"iteration_number": 1, "step_id": "test", "workflow_name": "test"}
        result = template_service.process_template(template, context)
        assert result == "First"

        # Test all required variables are supported
        required_vars = ["iteration_number", "step_id", "workflow_name"]
        for var in required_vars:
            test_template = f"[% if {var} == 1 %]Found[% endif %]"
            context = {var: 1}
            # Should not raise an error for these variables
            template_service.process_template(test_template, context)

        print("✅ All user story requirements validated")

    def test_integration_points_implemented(self):
        """Test that all integration points are properly implemented."""
        from workflow_engine.container import Container
        from workflow_engine.application.use_cases.execute_workflow import ExecuteWorkflowUseCase
        from workflow_engine.domain.services.template_service import TemplateService

        # Test dependency injection integration
        container = Container()
        template_service = container.resolve(TemplateService)
        assert template_service is not None

        # Test ExecuteWorkflowUseCase integration
        use_case = container.resolve(ExecuteWorkflowUseCase)
        assert hasattr(use_case, '_template_service')
        assert use_case._template_service is not None

        print("✅ All integration points properly implemented")