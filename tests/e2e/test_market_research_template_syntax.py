"""
End-to-end test for market research workflow template syntax migration.

Tests that the market research workflow works correctly with the new [% %] template syntax.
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


class TestMarketResearchTemplateSyntax:
    """Test the market research workflow template syntax migration."""

    def setup_method(self):
        """Set up test fixtures."""
        self.container = Container()
        self.execute_workflow_use_case = self.container.resolve(ExecuteWorkflowUseCase)

    @pytest.mark.asyncio
    async def test_market_research_template_syntax_e2e(self):
        """
        End-to-end validation of Market Research Template Syntax Migration

        Acceptance Criteria Validated:
        - AC1: Market research workflow uses new [% %] syntax instead of {% %}
        - AC2: Template conditional logic works for iteration_number == 1
        - AC3: Template conditional logic works for iteration > 1
        - AC4: Variables like ${product_name} are preserved and substituted correctly
        """
        # Setup: Create simplified market research workflow with new template syntax
        workflow_content = {
            "name": "Market Research Template Test",
            "inputs": [
                {"name": "product_name", "value": "test_product"},
                {"name": "pob_reference", "value": "test/pob.md"}
            ],
            "settings": {
                "execution_mode": "loop",
                "max_iterations": 2,
                "max_duration": 30
            },
            "steps": [
                {
                    "id": "generate_market_research",
                    "name": "Generate or Refine Market Research Document",
                    "agent": "claude_code",
                    "model": "claude-3-sonnet-20240229",
                    "prompt": "[% if iteration_number == 1 %]First iteration: Create market research for ${product_name} using POB ${pob_reference}[% else %]Later iteration: Refine market research for ${product_name} based on feedback[% endif %]"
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
            mock_agent.execute_step = AsyncMock(return_value="Mock market research output")

            # Replace agent factory with mock
            original_agent_factory = self.execute_workflow_use_case._agent_factory
            mock_agent_factory = Mock()
            mock_agent_factory.create_agent = Mock(return_value=mock_agent)
            self.execute_workflow_use_case._agent_factory = mock_agent_factory

            # Action: Execute the complete workflow
            initial_context = {
                "product_name": "GlobalDex",
                "pob_reference": "docs/globaldex/pob.md"
            }
            result_context = await self.execute_workflow_use_case.execute(
                workflow_path, initial_context
            )

            # Verify: All acceptance criteria met

            # AC1: Workflow executed successfully with new template syntax
            assert result_context.status == ExecutionStatus.COMPLETED
            assert len(result_context.iteration_results) == 2

            # AC2 & AC3: Verify conditional logic worked correctly for both iterations
            iteration_1_results = result_context.iteration_results[0]
            iteration_2_results = result_context.iteration_results[1]

            assert len(iteration_1_results.step_results) == 1
            assert len(iteration_2_results.step_results) == 1

            # Verify the agent was called with correctly processed templates
            assert mock_agent.execute_step.call_count == 2

            # Check first iteration call - should have "First iteration" content
            first_call_args = mock_agent.execute_step.call_args_list[0]
            first_step = first_call_args[0][0]  # First positional argument is the step
            assert "First iteration: Create market research for GlobalDex using POB docs/globaldex/pob.md" == first_step.prompt

            # Check second iteration call - should have "Later iteration" content
            second_call_args = mock_agent.execute_step.call_args_list[1]
            second_step = second_call_args[0][0]
            assert "Later iteration: Refine market research for GlobalDex based on feedback" == second_step.prompt

            # AC4: Verify variables were substituted correctly after template processing
            # Both calls should have the runtime value, not the YAML default
            assert "${product_name}" not in first_step.prompt  # Variable should be substituted
            assert "${product_name}" not in second_step.prompt  # Variable should be substituted
            assert "${pob_reference}" not in first_step.prompt  # Variable should be substituted
            assert "GlobalDex" in first_step.prompt
            assert "GlobalDex" in second_step.prompt
            assert "docs/globaldex/pob.md" in first_step.prompt

        finally:
            # Cleanup: Remove test artifacts
            Path(workflow_path).unlink(missing_ok=True)
            # Restore original agent factory
            self.execute_workflow_use_case._agent_factory = original_agent_factory

    def test_template_syntax_validation(self):
        """Test that the template service correctly processes the new [% %] syntax."""
        from workflow_engine.domain.services.template_service import TemplateService

        template_service = TemplateService()

        # Test the exact pattern used in market research workflow
        template = "[% if iteration_number == 1 %]First iteration content[% else %]Later iteration content[% endif %]"

        # Test first iteration
        context = {"iteration_number": 1, "step_id": "test", "workflow_name": "test"}
        result = template_service.process_template(template, context)
        assert result == "First iteration content"

        # Test later iteration
        context = {"iteration_number": 2, "step_id": "test", "workflow_name": "test"}
        result = template_service.process_template(template, context)
        assert result == "Later iteration content"

        print("✅ Market research template syntax validation successful")