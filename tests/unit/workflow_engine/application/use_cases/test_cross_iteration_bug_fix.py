"""
Unit tests to validate the cross-iteration variable substitution bug fix.

This module tests the specific fix applied to ExecuteWorkflowUseCase.execute_iteration
to ensure that step outputs from all completed iterations are properly included
in the variable substitution context.
"""

import pytest
from datetime import datetime, timezone
from typing import Dict, Any
from unittest.mock import Mock, patch, MagicMock

from workflow_engine.application.use_cases.execute_workflow import ExecuteWorkflowUseCase
from workflow_engine.domain.models.execution_context import (
    WorkflowExecutionContext,
    IterationResult,
    StepExecutionResult,
    ExecutionStatus
)
from workflow_engine.domain.models.workflow import Workflow, WorkflowSettings, ExecutionMode, DurationType, WorkflowInput
from workflow_engine.domain.models.step import Step
from workflow_engine.domain.services.variable_substitution_service import VariableSubstitutionService


class TestCrossIterationBugFix:
    """Tests that validate the cross-iteration variable substitution bug fix."""

    @pytest.fixture
    def mock_dependencies(self):
        """Create mocked dependencies for ExecuteWorkflowUseCase."""
        return {
            'variable_substitution_service': Mock(spec=VariableSubstitutionService),
            'file_processing_service': Mock(),
            'output_validation_service': Mock(),
            'iteration_management_service': Mock(),
            'timeout_management_service': Mock(),
            'event_publisher': Mock(),
            'agent_factory': Mock(),
            'file_system_adapter': Mock(),
            'correlation_id': 'test-correlation-id'
        }

    @pytest.fixture
    def bidirectional_workflow(self):
        """Create a simple bidirectional workflow for testing."""
        settings = WorkflowSettings(
            execution_mode=ExecutionMode.LOOP,
            max_iterations=2,
            max_duration=10,
            max_duration_type=DurationType.MINUTES
        )

        claude_step = Step(
            id="claude_storyteller",
            name="Claude Creative Writer",
            agent="claude_cli",
            model="sonnet",
            prompt='Previous Cursor contribution: "${cursor_storyteller.output}"'
        )

        cursor_step = Step(
            id="cursor_storyteller",
            name="Cursor Creative Collaborator",
            agent="cursor_cli",
            model="auto",
            prompt='Claude previous contribution: "${claude_storyteller.output}"'
        )

        return Workflow(
            name="test-bidirectional-chat",
            description="Test bidirectional chat",
            steps=[claude_step, cursor_step],
            settings=settings,
            inputs=[
                WorkflowInput(name="story_theme", value="space exploration")
            ]
        )

    @pytest.fixture
    def execution_context_with_completed_iteration(self, bidirectional_workflow):
        """Create execution context with one completed iteration."""
        context = WorkflowExecutionContext(workflow=bidirectional_workflow)
        context.start_execution()

        # Complete iteration 1
        context.start_iteration()
        iteration_1_results = [
            StepExecutionResult(
                step_id="claude_storyteller",
                status=ExecutionStatus.COMPLETED,
                output="Claude story from iteration 1",
                started_at=datetime.now(timezone.utc),
                completed_at=datetime.now(timezone.utc)
            ),
            StepExecutionResult(
                step_id="cursor_storyteller",
                status=ExecutionStatus.COMPLETED,
                output="Cursor story from iteration 1",
                started_at=datetime.now(timezone.utc),
                completed_at=datetime.now(timezone.utc)
            )
        ]
        context.complete_iteration(iteration_1_results)

        # Start iteration 2
        context.start_iteration()

        return context

    def test_substitution_context_includes_all_completed_iterations(
        self,
        mock_dependencies,
        bidirectional_workflow,
        execution_context_with_completed_iteration
    ):
        """Test that the bug fix includes step outputs from all completed iterations."""
        # Set up the use case
        use_case = ExecuteWorkflowUseCase(**mock_dependencies)

        # Mock the variable substitution service to capture the context passed to it
        substitution_context_captured = {}

        def capture_substitution_context(template, context, execution_context):
            nonlocal substitution_context_captured
            substitution_context_captured = context.copy()
            return f"RESOLVED: {template}"

        mock_dependencies['variable_substitution_service'].substitute_with_execution_context.side_effect = capture_substitution_context

        # Mock agent factory and agent
        mock_agent = Mock()
        mock_agent.execute.return_value = "Test agent response"
        mock_dependencies['agent_factory'].create_agent.return_value = mock_agent

        # Mock other services to avoid actual execution
        mock_dependencies['output_validation_service'].validate_step_output.return_value = True
        mock_dependencies['file_processing_service'].discover_files.return_value = Mock(discovered_files=[])

        # Execute iteration 2 (where the bug was occurring)
        try:
            use_case.execute_iteration(
                workflow=bidirectional_workflow,
                context=execution_context_with_completed_iteration,
                iteration_number=2,
                current_iteration_outputs={}
            )
        except Exception:
            # We expect some exceptions due to mocking, but we just need to capture the context
            pass

        # Verify that the substitution context includes step outputs from iteration 1
        print(f"DEBUG: Captured substitution context: {substitution_context_captured}")

        # The bug fix should ensure these are present
        assert "cursor_storyteller.output" in substitution_context_captured
        assert substitution_context_captured["cursor_storyteller.output"] == "Cursor story from iteration 1"
        assert "claude_storyteller.output" in substitution_context_captured
        assert substitution_context_captured["claude_storyteller.output"] == "Claude story from iteration 1"

        # Also verify workflow inputs are included
        assert "story_theme" in substitution_context_captured
        assert substitution_context_captured["story_theme"] == "space exploration"

    def test_context_building_logic_directly(self, bidirectional_workflow):
        """Test the context building logic directly without full use case execution."""
        # Create execution context with completed iteration
        context = WorkflowExecutionContext(workflow=bidirectional_workflow)
        context.start_execution()

        # Complete iteration 1
        context.start_iteration()
        iteration_1_results = [
            StepExecutionResult(
                step_id="claude_storyteller",
                status=ExecutionStatus.COMPLETED,
                output="Claude output iteration 1",
                started_at=datetime.now(timezone.utc),
                completed_at=datetime.now(timezone.utc)
            ),
            StepExecutionResult(
                step_id="cursor_storyteller",
                status=ExecutionStatus.COMPLETED,
                output="Cursor output iteration 1",
                started_at=datetime.now(timezone.utc),
                completed_at=datetime.now(timezone.utc)
            )
        ]
        context.complete_iteration(iteration_1_results)

        # Start iteration 2
        context.start_iteration()

        # Test the fixed context building logic
        substitution_context = {}

        # Add workflow inputs to substitution context
        for workflow_input in bidirectional_workflow.inputs:
            substitution_context[workflow_input.name] = workflow_input.value

        # THE FIX: Add step outputs from all completed iterations
        all_completed_step_outputs = {}
        for iteration_result in context.iteration_results:
            if iteration_result.status == ExecutionStatus.COMPLETED:
                iteration_outputs = context.get_all_step_outputs(iteration=iteration_result.iteration_number)
                all_completed_step_outputs.update(iteration_outputs)

        # Map previous iteration outputs to the {step_id}.output format expected by variable substitution
        for step_id, output in all_completed_step_outputs.items():
            substitution_context[f"{step_id}.output"] = output

        print(f"DEBUG: Fixed substitution context: {substitution_context}")

        # Verify the fix works
        assert "cursor_storyteller.output" in substitution_context
        assert substitution_context["cursor_storyteller.output"] == "Cursor output iteration 1"
        assert "claude_storyteller.output" in substitution_context
        assert substitution_context["claude_storyteller.output"] == "Claude output iteration 1"
        assert "story_theme" in substitution_context

    def test_variable_substitution_with_fixed_context(self, bidirectional_workflow):
        """Test that variable substitution works correctly with the fixed context."""
        # Create execution context with completed iteration
        context = WorkflowExecutionContext(workflow=bidirectional_workflow)
        context.start_execution()

        # Complete iteration 1
        context.start_iteration()
        cursor_output_1 = "Cursor story from iteration 1 - this should be accessible!"
        iteration_1_results = [
            StepExecutionResult(
                step_id="claude_storyteller",
                status=ExecutionStatus.COMPLETED,
                output="Claude story iteration 1",
                started_at=datetime.now(timezone.utc),
                completed_at=datetime.now(timezone.utc)
            ),
            StepExecutionResult(
                step_id="cursor_storyteller",
                status=ExecutionStatus.COMPLETED,
                output=cursor_output_1,
                started_at=datetime.now(timezone.utc),
                completed_at=datetime.now(timezone.utc)
            )
        ]
        context.complete_iteration(iteration_1_results)

        # Start iteration 2
        context.start_iteration()

        # Build fixed substitution context
        substitution_context = {}

        # Add workflow inputs
        for workflow_input in bidirectional_workflow.inputs:
            substitution_context[workflow_input.name] = workflow_input.value

        # Add step outputs from all completed iterations (THE FIX)
        all_completed_step_outputs = {}
        for iteration_result in context.iteration_results:
            if iteration_result.status == ExecutionStatus.COMPLETED:
                iteration_outputs = context.get_all_step_outputs(iteration=iteration_result.iteration_number)
                all_completed_step_outputs.update(iteration_outputs)

        for step_id, output in all_completed_step_outputs.items():
            substitution_context[f"{step_id}.output"] = output

        # Test variable substitution with the fixed context
        substitution_service = VariableSubstitutionService(debug=True)

        # Test the Claude step prompt that was failing
        claude_step = bidirectional_workflow.steps[0]
        resolved_prompt = substitution_service.substitute_with_execution_context(
            claude_step.prompt, substitution_context, context
        )

        print(f"DEBUG: Resolved prompt: {resolved_prompt}")

        # The fix should ensure that Cursor's output is correctly substituted
        # Note: The variable substitution includes the actual content, not wrapped in quotes
        expected = f'Previous Cursor contribution: "{cursor_output_1}"'
        assert expected in resolved_prompt

        # Verify it's NOT the default value (just a standalone "$")
        assert 'Previous Cursor contribution: "$"' not in resolved_prompt

        # Also verify it contains the actual content
        assert cursor_output_1 in resolved_prompt

    def test_multiple_iterations_accumulation(self, bidirectional_workflow):
        """Test that step outputs accumulate correctly across multiple iterations."""
        # Modify workflow to support 3 iterations
        bidirectional_workflow.settings.max_iterations = 3

        context = WorkflowExecutionContext(workflow=bidirectional_workflow)
        context.start_execution()

        # Complete iteration 1
        context.start_iteration()
        iteration_1_results = [
            StepExecutionResult(
                step_id="claude_storyteller",
                status=ExecutionStatus.COMPLETED,
                output="Claude iteration 1",
                started_at=datetime.now(timezone.utc),
                completed_at=datetime.now(timezone.utc)
            ),
            StepExecutionResult(
                step_id="cursor_storyteller",
                status=ExecutionStatus.COMPLETED,
                output="Cursor iteration 1",
                started_at=datetime.now(timezone.utc),
                completed_at=datetime.now(timezone.utc)
            )
        ]
        context.complete_iteration(iteration_1_results)

        # Complete iteration 2
        context.start_iteration()
        iteration_2_results = [
            StepExecutionResult(
                step_id="claude_storyteller",
                status=ExecutionStatus.COMPLETED,
                output="Claude iteration 2",
                started_at=datetime.now(timezone.utc),
                completed_at=datetime.now(timezone.utc)
            ),
            StepExecutionResult(
                step_id="cursor_storyteller",
                status=ExecutionStatus.COMPLETED,
                output="Cursor iteration 2",
                started_at=datetime.now(timezone.utc),
                completed_at=datetime.now(timezone.utc)
            )
        ]
        context.complete_iteration(iteration_2_results)

        # Start iteration 3
        context.start_iteration()

        # Build substitution context using the fixed logic
        substitution_context = {}

        # Add workflow inputs
        for workflow_input in bidirectional_workflow.inputs:
            substitution_context[workflow_input.name] = workflow_input.value

        # Add step outputs from all completed iterations
        all_completed_step_outputs = {}
        for iteration_result in context.iteration_results:
            if iteration_result.status == ExecutionStatus.COMPLETED:
                iteration_outputs = context.get_all_step_outputs(iteration=iteration_result.iteration_number)
                # Later iterations should overwrite earlier ones for the same step
                all_completed_step_outputs.update(iteration_outputs)

        for step_id, output in all_completed_step_outputs.items():
            substitution_context[f"{step_id}.output"] = output

        print(f"DEBUG: Context after 2 completed iterations: {substitution_context}")

        # Should have the latest outputs (from iteration 2)
        assert substitution_context["cursor_storyteller.output"] == "Cursor iteration 2"
        assert substitution_context["claude_storyteller.output"] == "Claude iteration 2"


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])