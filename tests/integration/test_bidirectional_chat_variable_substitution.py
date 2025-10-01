"""
Integration tests for bidirectional chat variable substitution.

This module contains integration tests that simulate the exact production scenario
where cross-iteration variable substitution fails in bidirectional chat workflows.
"""

import pytest
from datetime import datetime, timezone
from typing import Dict, Any, List
from unittest.mock import Mock, patch

from workflow_engine.domain.services.variable_substitution_service import VariableSubstitutionService
from workflow_engine.application.use_cases.execute_workflow import ExecuteWorkflowUseCase
from workflow_engine.domain.models.execution_context import (
    WorkflowExecutionContext,
    IterationResult,
    StepExecutionResult,
    ExecutionStatus
)
from workflow_engine.domain.models.workflow import Workflow, WorkflowSettings, ExecutionMode, DurationType, WorkflowInput
from workflow_engine.domain.models.step import Step


class TestBidirectionalChatIntegration:
    """Integration tests that replicate the production bidirectional chat scenario."""

    @pytest.fixture
    def real_bidirectional_workflow(self):
        """Create the exact workflow configuration from production."""
        settings = WorkflowSettings(
            execution_mode=ExecutionMode.LOOP,
            max_iterations=2,
            max_duration=10,
            max_duration_type=DurationType.MINUTES
        )

        # Exact prompts from the production workflow
        claude_prompt = '''You are a creative storytelling AI focused exclusively on narrative creation. Write engaging, vivid story content.

Story theme: ${story_theme}
Initial prompt: ${initial_prompt}

Previous Cursor contribution: "${cursor_storyteller.output:$}"

INSTRUCTIONS:
- If this is the first iteration (no previous Cursor contribution), create the opening of a new collaborative story about ${story_theme}
- If there is a previous Cursor contribution, continue that exact story by building naturally on it
- Add 2-3 sentences that advance the plot with vivid details and an engaging hook
- Introduce new elements (characters, challenges, discoveries) while maintaining consistency
- Create momentum for the next part of the story

Return ONLY the raw story text (2-3 sentences), not a summary or coordination message.'''

        cursor_prompt = '''You are a collaborative storytelling AI working with Claude to create an engaging story about ${story_theme}.

Claude's previous contribution: "${claude_storyteller.output}"

Continue this story by adding 2-3 sentences that:
- Build naturally on Claude's contribution
- Introduce new elements (characters, challenges, discoveries)
- Maintain consistency with the established tone and setting
- Create momentum for the next part of the story

IMPORTANT: Return ONLY the raw story text (2-3 sentences). Do NOT include any meta-commentary, analysis, or explanations about your writing process.'''

        claude_step = Step(
            id="claude_storyteller",
            name="Claude Creative Writer",
            agent="claude_cli",
            model="sonnet",
            prompt=claude_prompt
        )

        cursor_step = Step(
            id="cursor_storyteller",
            name="Cursor Creative Collaborator",
            agent="cursor_cli",
            model="auto",
            prompt=cursor_prompt
        )

        workflow_inputs = [
            WorkflowInput(name="story_theme", value="space exploration"),
            WorkflowInput(name="initial_prompt", value="Start a collaborative story about brave explorers discovering something unexpected")
        ]

        return Workflow(
            name="agentic-bidirectional-chat",
            description="Bidirectional chat workflow for creative storytelling",
            steps=[claude_step, cursor_step],
            settings=settings,
            inputs=workflow_inputs
        )

    def test_variable_substitution_context_building(self, real_bidirectional_workflow):
        """Test that the context building in ExecuteWorkflowUseCase handles cross-iteration correctly."""
        # Simulate the execute_iteration method's context building logic
        execution_context = WorkflowExecutionContext(workflow=real_bidirectional_workflow)
        execution_context.start_execution()

        # Iteration 1
        execution_context.start_iteration()

        # Simulate iteration 1 completion
        claude_output_1 = "The crystalline entity began to resonate at frequencies that made the Horizon's hull sing like a tuning fork, its faceted surface suddenly erupting in cascades of light."
        cursor_output_1 = "As Elena watched in stunned silence, the structure began to unfold itself through dimensions that her instruments couldn't even measure."

        iteration_1_results = [
            StepExecutionResult(
                step_id="claude_storyteller",
                status=ExecutionStatus.COMPLETED,
                output=claude_output_1,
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
        execution_context.complete_iteration(iteration_1_results)

        # Iteration 2 - this is where the bug manifests
        execution_context.start_iteration()

        # Test that execution context properly retrieves step outputs
        step_outputs_all = execution_context.get_all_step_outputs()
        print(f"DEBUG: get_all_step_outputs() returned: {step_outputs_all}")

        # This should be empty because we're in iteration 2 with no completed steps yet
        assert step_outputs_all == {}

        # Test accessing specific iteration
        step_outputs_iter1 = execution_context.get_all_step_outputs(iteration=1)
        print(f"DEBUG: get_all_step_outputs(iteration=1) returned: {step_outputs_iter1}")

        assert "cursor_storyteller" in step_outputs_iter1
        assert step_outputs_iter1["cursor_storyteller"] == cursor_output_1

        # Test direct step output access
        cursor_from_iter1 = execution_context.get_step_output("cursor_storyteller", iteration=1)
        assert cursor_from_iter1 == cursor_output_1

    def test_substitution_context_building_bug(self, real_bidirectional_workflow):
        """Test the exact context building that happens in ExecuteWorkflowUseCase.execute_iteration."""
        execution_context = WorkflowExecutionContext(workflow=real_bidirectional_workflow)
        execution_context.start_execution()

        # Complete iteration 1
        execution_context.start_iteration()
        claude_output_1 = "First Claude story"
        cursor_output_1 = "First Cursor story"

        iteration_1_results = [
            StepExecutionResult(
                step_id="claude_storyteller",
                status=ExecutionStatus.COMPLETED,
                output=claude_output_1,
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
        execution_context.complete_iteration(iteration_1_results)

        # Start iteration 2
        execution_context.start_iteration()

        # Simulate the exact context building logic from ExecuteWorkflowUseCase.execute_iteration
        # This is the EXACT code from lines 320-337 in execute_workflow.py
        substitution_context = {}

        # Add workflow inputs to substitution context
        for workflow_input in real_bidirectional_workflow.inputs:
            substitution_context[workflow_input.name] = workflow_input.value

        # Add step outputs from all iterations
        step_outputs = execution_context.get_all_step_outputs()
        print(f"DEBUG: step_outputs from get_all_step_outputs(): {step_outputs}")

        # Map previous iteration outputs to the {step_id}.output format expected by variable substitution
        for step_id, output in step_outputs.items():
            substitution_context[f"{step_id}.output"] = output

        print(f"DEBUG: substitution_context after adding step_outputs: {substitution_context}")

        # Add current iteration outputs that have been completed so far
        current_iteration_outputs = {}  # Empty for start of iteration 2
        # Map step outputs to the {step_id}.output format expected by variable substitution
        for step_id, output in current_iteration_outputs.items():
            # Extract actual text content from the agent output structure (simplified for test)
            substitution_context[f"{step_id}.output"] = output

        print(f"DEBUG: Final substitution_context: {substitution_context}")

        # Test variable substitution
        substitution_service = VariableSubstitutionService(debug=True)

        # Test Claude's prompt in iteration 2 (this should get Cursor's output from iteration 1)
        claude_step = real_bidirectional_workflow.steps[0]
        resolved_prompt = substitution_service.substitute_with_execution_context(
            claude_step.prompt, substitution_context, execution_context
        )

        print(f"DEBUG: Resolved Claude prompt: {resolved_prompt}")

        # THE BUG: This will likely show 'Previous Cursor contribution: "$"' instead of the actual story
        if 'Previous Cursor contribution: "$"' in resolved_prompt:
            print("BUG CONFIRMED: Cross-iteration substitution failed!")
            print(f"Expected to find cursor output from iteration 1: '{cursor_output_1}'")
            print(f"But got default value '$' instead")

            # Let's debug further
            print(f"DEBUG: Checking execution_context.get_step_output('cursor_storyteller') without iteration:")
            try:
                latest_cursor = execution_context.get_step_output("cursor_storyteller")
                print(f"DEBUG: Latest cursor output: {latest_cursor}")
            except Exception as e:
                print(f"DEBUG: Error getting latest cursor output: {e}")

            print(f"DEBUG: Checking execution_context.get_step_output('cursor_storyteller', 1):")
            try:
                cursor_iter1 = execution_context.get_step_output("cursor_storyteller", 1)
                print(f"DEBUG: Cursor output from iteration 1: {cursor_iter1}")
            except Exception as e:
                print(f"DEBUG: Error getting cursor output from iteration 1: {e}")

        # This assertion will fail, documenting the bug
        expected_correct = f'Previous Cursor contribution: "{cursor_output_1}"'
        if expected_correct not in resolved_prompt:
            pytest.fail(
                f"CRITICAL BUG: Cross-iteration variable substitution failed!\n"
                f"Expected: {expected_correct}\n"
                f"Actual prompt: {resolved_prompt}\n"
                f"Substitution context: {substitution_context}"
            )

    def test_root_cause_get_all_step_outputs_behavior(self, real_bidirectional_workflow):
        """Investigate the root cause by testing get_all_step_outputs behavior."""
        execution_context = WorkflowExecutionContext(workflow=real_bidirectional_workflow)
        execution_context.start_execution()

        # Complete iteration 1
        execution_context.start_iteration()
        claude_output_1 = "Claude story iteration 1"
        cursor_output_1 = "Cursor story iteration 1"

        iteration_1_results = [
            StepExecutionResult(
                step_id="claude_storyteller",
                status=ExecutionStatus.COMPLETED,
                output=claude_output_1,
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
        execution_context.complete_iteration(iteration_1_results)

        # Start iteration 2
        execution_context.start_iteration()

        # TEST: What does get_all_step_outputs() return without iteration parameter?
        all_outputs_default = execution_context.get_all_step_outputs()
        print(f"get_all_step_outputs() in iteration 2: {all_outputs_default}")

        # TEST: What does get_all_step_outputs(iteration=1) return?
        all_outputs_iter1 = execution_context.get_all_step_outputs(iteration=1)
        print(f"get_all_step_outputs(iteration=1): {all_outputs_iter1}")

        # HYPOTHESIS: The bug is that get_all_step_outputs() without iteration parameter
        # returns outputs from current iteration (which is empty) instead of from the latest completed iteration

        # If this is the root cause, we should see:
        # - all_outputs_default is empty (current iteration 2 has no completed steps)
        # - all_outputs_iter1 contains the step outputs from iteration 1

        assert all_outputs_iter1 == {
            "claude_storyteller": claude_output_1,
            "cursor_storyteller": cursor_output_1
        }

        # This might be the bug - get_all_step_outputs() returns empty for current iteration
        # instead of returning from the latest completed iteration
        if not all_outputs_default:
            print("POTENTIAL ROOT CAUSE: get_all_step_outputs() returns empty for current iteration")
            print("ExecuteWorkflowUseCase should use get_all_step_outputs() from previous iterations")

    def test_variable_substitution_direct_execution_context_access(self, real_bidirectional_workflow):
        """Test variable substitution service's direct access to execution context."""
        execution_context = WorkflowExecutionContext(workflow=real_bidirectional_workflow)
        execution_context.start_execution()

        # Complete iteration 1
        execution_context.start_iteration()
        cursor_output_1 = "Cursor story from iteration 1"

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
        execution_context.complete_iteration(iteration_1_results)

        # Start iteration 2
        execution_context.start_iteration()

        # Test substitution service direct execution context access
        substitution_service = VariableSubstitutionService(debug=True)

        # Test the _resolve_variable_with_execution_context method directly
        template = "${cursor_storyteller.output:$}"
        context = {}

        # Extract the variable name from the template
        import re
        pattern = re.compile(r'\{([^}]+)\}')
        match = pattern.search(template)
        var_name = match.group(1) if match else None

        assert var_name == "cursor_storyteller.output:$"

        # Test the variable resolution
        resolved_value = substitution_service._resolve_variable_with_execution_context(
            var_name, context, execution_context
        )

        print(f"Resolved value for '{var_name}': '{resolved_value}'")

        # This should resolve to the cursor output from iteration 1, not the default "$"
        if resolved_value == "$":
            print("BUG: Variable substitution service failed to access cross-iteration output")
            # Let's debug the internal logic

            # Check if it matches default pattern
            default_match = substitution_service.default_pattern.match(var_name)
            if default_match:
                base_var_name = default_match.group(1)  # Should be "cursor_storyteller.output"
                default_value = default_match.group(2)   # Should be "$"
                print(f"Default pattern matched: base='{base_var_name}', default='{default_value}'")

                # Test the step output pattern on the base variable
                step_output_match = substitution_service.step_output_pattern.match(base_var_name)
                if step_output_match:
                    step_id = step_output_match.group(1)  # Should be "cursor_storyteller"
                    print(f"Step output pattern matched: step_id='{step_id}'")

                    # Test execution context access
                    try:
                        output = execution_context.get_step_output(step_id)
                        print(f"execution_context.get_step_output('{step_id}') returned: '{output}'")
                    except Exception as e:
                        print(f"execution_context.get_step_output('{step_id}') failed: {e}")

        # The correct behavior: should return cursor output from iteration 1
        assert resolved_value == cursor_output_1, f"Expected '{cursor_output_1}', got '{resolved_value}'"


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s", "--tb=long"])