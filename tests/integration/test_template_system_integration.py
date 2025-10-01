"""
Integration test for custom template system.

This test validates the template system integration without requiring actual AI agents,
focusing on the template processing and variable substitution pipeline.
"""

import asyncio
import pytest
import tempfile
import os
from unittest.mock import AsyncMock, Mock, patch
from typing import Dict, Any

from workflow_engine.container import Container
from workflow_engine.application.use_cases.execute_workflow import ExecuteWorkflowUseCase
from workflow_engine.domain.models.execution_context import WorkflowExecutionContext, ExecutionStatus
from workflow_engine.domain.services.template_service import TemplateService


class TestTemplateSystemIntegration:
    """Integration test suite for template system with mocked agents."""

    @pytest.fixture
    def container(self):
        """Create dependency injection container."""
        return Container()

    @pytest.fixture
    def template_service(self, container: Container):
        """Get TemplateService from container."""
        return container.resolve(TemplateService)

    @pytest.fixture
    def execute_workflow_use_case(self, container: Container):
        """Create ExecuteWorkflowUseCase from container."""
        return container.resolve(ExecuteWorkflowUseCase)

    @pytest.fixture
    def simple_template_workflow_yaml(self) -> str:
        """Create a simple workflow YAML for integration testing."""
        return """
name: "template_integration_test"
inputs:
  - name: "product_name"
    value: "TestProduct"
  - name: "data_source"
    value: "test_data.json"
settings:
  execution_mode: "loop"
  max_iterations: 2
  max_duration: 300
  max_duration_type: "seconds"
steps:
  - id: "conditional_step"
    name: "Conditional Step"
    agent: "claude_code"
    model: "claude-3-5-haiku-20241022"
    timeout: 60
    prompt: |
      [% if iteration_number == 1 %]
      First iteration: Process ${product_name} using ${data_source}
      [% else %]
      Later iteration: Refine ${product_name} analysis using ${conditional_step.output}
      [% endif %]
    outputs:
      - type: "raw-text"
        required: true
        description: "Step output"
"""

    async def test_template_processing_before_variable_substitution(
        self,
        execute_workflow_use_case: ExecuteWorkflowUseCase,
        simple_template_workflow_yaml: str
    ):
        """
        Test that template processing occurs before variable substitution.

        This is the core requirement of the custom template system implementation.
        """
        # Create temporary workflow file
        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            f.write(simple_template_workflow_yaml)
            workflow_path = f.name

        try:
            # Mock the agent factory to return a mock agent
            with patch.object(execute_workflow_use_case._agent_factory, 'create_agent') as mock_create_agent:
                # Create a mock agent instance
                mock_agent = AsyncMock()
                mock_agent.health_check.return_value = True
                mock_agent.execute_step.return_value = "Mock agent response for testing"
                mock_create_agent.return_value = mock_agent

                # Execute workflow
                initial_context = {
                    "product_name": "InnovativeProduct",
                    "data_source": "survey_data.csv"
                }

                result = await execute_workflow_use_case.execute(
                    workflow_path=workflow_path,
                    initial_context=initial_context
                )

                # Verify workflow executed successfully
                assert result.status == ExecutionStatus.COMPLETED
                assert len(result.iteration_results) == 2

                # Verify first iteration template processing
                first_iteration = result.iteration_results[0]
                assert first_iteration.iteration_number == 1
                assert len(first_iteration.step_results) == 1

                step_result = first_iteration.step_results[0]
                resolved_prompt = step_result.resolved_prompt

                # Template should have processed the condition for iteration 1
                assert "First iteration:" in resolved_prompt
                assert "Later iteration:" not in resolved_prompt
                # Variable substitution should have occurred after template processing
                assert "InnovativeProduct" in resolved_prompt
                assert "survey_data.csv" in resolved_prompt
                assert "${product_name}" not in resolved_prompt
                assert "${data_source}" not in resolved_prompt

                # Verify second iteration template processing
                second_iteration = result.iteration_results[1]
                assert second_iteration.iteration_number == 2
                assert len(second_iteration.step_results) == 1

                step_result = second_iteration.step_results[0]
                resolved_prompt = step_result.resolved_prompt

                # Template should have processed the condition for iteration 2
                assert "Later iteration:" in resolved_prompt
                assert "First iteration:" not in resolved_prompt
                # Variable substitution should have occurred
                assert "InnovativeProduct" in resolved_prompt
                # Cross-iteration variable reference should work
                assert "Mock agent response" in resolved_prompt or "${conditional_step.output}" not in resolved_prompt

        finally:
            # Clean up temporary file
            os.unlink(workflow_path)

    def test_template_service_direct_integration(self, template_service: TemplateService):
        """
        Test direct template service functionality that will be used in workflows.

        This tests the template variables that are specifically provided by the workflow engine.
        """
        # Test iteration_number template variable
        template = "[% if iteration_number == 1 %]First[% else %]Later[% endif %]"
        context = {"iteration_number": 1, "step_id": "test", "workflow_name": "test_wf"}
        result = template_service.process_template(template, context)
        assert result == "First"

        # Test with iteration 2
        context = {"iteration_number": 2, "step_id": "test", "workflow_name": "test_wf"}
        result = template_service.process_template(template, context)
        assert result == "Later"

        # Test step_id and workflow_name preservation
        template = "Step: ${step_id}, Workflow: ${workflow_name}"
        result = template_service.process_template(template, context)
        assert result == "Step: ${step_id}, Workflow: ${workflow_name}"  # Should be preserved for later substitution

        # Test complex conditional with variable substitution syntax preserved
        template = """[% if iteration_number <= 2 %]
Process ${input_data} in early iteration ${iteration_number}
[% else %]
Finalize ${input_data} in iteration ${iteration_number}
[% endif %]"""

        context = {"iteration_number": 1}
        result = template_service.process_template(template, context)
        assert "Process ${input_data} in early iteration ${iteration_number}" in result
        assert "Finalize" not in result

        context = {"iteration_number": 3}
        result = template_service.process_template(template, context)
        assert "Finalize ${input_data} in iteration ${iteration_number}" in result
        assert "Process" not in result

    async def test_error_handling_integration(
        self,
        execute_workflow_use_case: ExecuteWorkflowUseCase
    ):
        """
        Test error handling in template system integration.
        """
        # Create workflow with template syntax error
        error_workflow_yaml = """
name: "template_error_test"
inputs:
  - name: "test_input"
    value: "test_value"
settings:
  execution_mode: "single"
  max_iterations: 1
  max_duration: 60
  max_duration_type: "seconds"
steps:
  - id: "error_step"
    name: "Error Step"
    agent: "claude_code"
    model: "claude-3-5-haiku-20241022"
    timeout: 60
    prompt: |
      [% if iteration_number == 1 %]
      Missing endif causes template error
      Variable: ${test_input}
    outputs:
      - type: "raw-text"
        required: true
        description: "Error output"
"""

        # Create temporary workflow file
        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            f.write(error_workflow_yaml)
            workflow_path = f.name

        try:
            # Mock the agent (though we expect template error before agent execution)
            with patch.object(execute_workflow_use_case._agent_factory, 'create_agent') as mock_create_agent:
                mock_agent = AsyncMock()
                mock_agent.health_check.return_value = True
                mock_agent.execute_step.return_value = "Should not reach here"
                mock_create_agent.return_value = mock_agent

                # Execute workflow and expect graceful error handling
                result = await execute_workflow_use_case.execute(
                    workflow_path=workflow_path,
                    initial_context={"test_input": "test_value"}
                )

                # Workflow should complete successfully (template errors are logged but don't fail workflow)
                assert result.status == ExecutionStatus.COMPLETED

                # Should have completed one iteration
                assert len(result.iteration_results) == 1
                first_iteration = result.iteration_results[0]

                # The step should have completed (template error was caught and original template used)
                assert len(first_iteration.step_results) == 1
                step_result = first_iteration.step_results[0]
                assert step_result.status == ExecutionStatus.COMPLETED

                # The resolved prompt should contain the original template (fallback behavior)
                resolved_prompt = step_result.resolved_prompt
                assert "[% if iteration_number == 1 %]" in resolved_prompt
                assert "test_value" in resolved_prompt  # Variable substitution should still work

        finally:
            # Clean up temporary file
            os.unlink(workflow_path)

    def test_template_context_variables_availability(self, template_service: TemplateService):
        """
        Test that required template context variables are available.

        This validates the contract between ExecuteWorkflowUseCase and TemplateService.
        """
        # The context variables that should be provided by ExecuteWorkflowUseCase
        required_context = {
            "iteration_number": 2,
            "step_id": "analysis_step",
            "workflow_name": "market_research"
        }

        # Test that all required variables work in conditions
        template = """
[% if iteration_number == 2 %]
Iteration 2 content for step ${step_id} in workflow ${workflow_name}
[% endif %]
"""

        result = template_service.process_template(template, required_context)

        # Template condition should be processed
        assert "Iteration 2 content" in result
        # Variable substitution syntax should be preserved
        assert "${step_id}" in result
        assert "${workflow_name}" in result

    def test_template_system_performance(self, template_service: TemplateService):
        """
        Test that template processing doesn't significantly impact performance.
        """
        import time

        # Template without conditions (should be fast)
        simple_template = "Simple template with ${variable} substitution"
        context = {"iteration_number": 1}

        start_time = time.time()
        for _ in range(100):
            template_service.process_template(simple_template, context)
        simple_duration = time.time() - start_time

        # Template with conditions (should still be reasonably fast)
        complex_template = """
[% if iteration_number == 1 %]
Complex template with ${variable1} and ${variable2}
[% else %]
Alternative template with ${variable3} and ${variable4}
[% endif %]
"""

        start_time = time.time()
        for _ in range(100):
            template_service.process_template(complex_template, context)
        complex_duration = time.time() - start_time

        # Template processing should be fast (less than 1 second for 100 iterations)
        assert simple_duration < 1.0
        assert complex_duration < 1.0

        # Complex templates shouldn't be more than 10x slower than simple ones
        assert complex_duration < simple_duration * 10


if __name__ == "__main__":
    pytest.main([__file__])