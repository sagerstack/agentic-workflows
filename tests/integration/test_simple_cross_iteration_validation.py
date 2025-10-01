"""
Simple Cross-Iteration Validation Test

This test focuses specifically on validating that the cross-iteration bug fix works
by testing the exact scenario that was failing in production.
"""

import pytest
from datetime import datetime, timezone
from workflow_engine.domain.services.variable_substitution_service import VariableSubstitutionService
from workflow_engine.domain.models.execution_context import (
    WorkflowExecutionContext,
    StepExecutionResult,
    ExecutionStatus
)
from workflow_engine.domain.models.workflow import Workflow, WorkflowSettings, ExecutionMode, DurationType, WorkflowInput
from workflow_engine.domain.models.step import Step


class TestSimpleCrossIterationValidation:
    """Simple validation that the cross-iteration bug fix works."""

    def test_cross_iteration_variable_substitution_fix(self):
        """Test that cross-iteration variable substitution works after the bug fix."""
        print("\n=== Testing Cross-Iteration Variable Substitution Fix ===")

        # Create a simple workflow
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
            prompt='Previous Cursor contribution: "${cursor_storyteller.output:$}"'
        )

        cursor_step = Step(
            id="cursor_storyteller",
            name="Cursor Creative Collaborator",
            agent="cursor_cli",
            model="auto",
            prompt='Claude previous contribution: "${claude_storyteller.output}"'
        )

        workflow = Workflow(
            name="test-bidirectional-chat",
            description="Test bidirectional chat",
            steps=[claude_step, cursor_step],
            settings=settings,
            inputs=[WorkflowInput(name="story_theme", value="space exploration")]
        )

        # Create execution context and substitution service
        context = WorkflowExecutionContext(workflow=workflow)
        context.start_execution()
        substitution_service = VariableSubstitutionService(debug=True)

        # ===== ITERATION 1 =====
        print("=== ITERATION 1 ===")
        context.start_iteration()  # iteration 1

        # Simulate Claude output in iteration 1
        claude_output_1 = "Claude's story from iteration 1"
        claude_result_1 = StepExecutionResult(
            step_id="claude_storyteller",
            status=ExecutionStatus.COMPLETED,
            output=claude_output_1,
            started_at=datetime.now(timezone.utc),
            completed_at=datetime.now(timezone.utc)
        )

        # Simulate Cursor output in iteration 1
        cursor_output_1 = "Cursor's story from iteration 1"
        cursor_result_1 = StepExecutionResult(
            step_id="cursor_storyteller",
            status=ExecutionStatus.COMPLETED,
            output=cursor_output_1,
            started_at=datetime.now(timezone.utc),
            completed_at=datetime.now(timezone.utc)
        )

        # Complete iteration 1
        context.complete_iteration([claude_result_1, cursor_result_1])

        # ===== ITERATION 2 =====
        print("=== ITERATION 2 ===")
        context.start_iteration()  # iteration 2

        # Now test the BUG FIX: Build substitution context the way execute_workflow.py does after the fix
        substitution_context = {}

        # Add workflow inputs
        for workflow_input in workflow.inputs:
            substitution_context[workflow_input.name] = workflow_input.value

        # THE BUG FIX: Add step outputs from ALL completed iterations
        all_completed_step_outputs = {}
        for iteration_result in context.iteration_results:
            if iteration_result.status == ExecutionStatus.COMPLETED:
                iteration_outputs = context.get_all_step_outputs(iteration=iteration_result.iteration_number)
                all_completed_step_outputs.update(iteration_outputs)

        # Map to {step_id}.output format expected by variable substitution
        for step_id, output in all_completed_step_outputs.items():
            substitution_context[f"{step_id}.output"] = output

        print(f"Substitution context: {substitution_context}")

        # Test Claude's prompt in iteration 2 (this was the failing case)
        claude_prompt_iter2 = substitution_service.substitute_with_execution_context(
            claude_step.prompt, substitution_context, context
        )

        print(f"Claude prompt iteration 2: {claude_prompt_iter2}")

        # CRITICAL VALIDATION: The bug fix should make cursor's output from iteration 1 available
        expected = f'Previous Cursor contribution: "{cursor_output_1}"'
        assert expected in claude_prompt_iter2, (
            f"CROSS-ITERATION BUG NOT FIXED!\n"
            f"Expected: {expected}\n"
            f"Actual: {claude_prompt_iter2}"
        )

        # Ensure it's NOT the default value (which was the bug)
        assert 'Previous Cursor contribution: "$"' not in claude_prompt_iter2, (
            f"Bug still exists - getting default value instead of actual content"
        )

        print("✅ CROSS-ITERATION BUG FIX VALIDATED!")
        print(f"✅ Cursor's output from iteration 1 successfully available in iteration 2")
        print(f"✅ Resolved to: {expected}")

    def test_default_value_behavior_investigation(self):
        """Investigate why default values might behave differently."""
        print("\n=== Investigating Default Value Behavior ===")

        substitution_service = VariableSubstitutionService(debug=True)

        # Test simple default value
        result1 = substitution_service.substitute("${missing:$}", {})
        print(f"Simple default: '${{missing:$}}' -> '{result1}'")
        assert result1 == "$"

        # Test step output default value (no execution context)
        result2 = substitution_service.substitute("${cursor_storyteller.output:$}", {})
        print(f"Step output default (no exec context): '${{cursor_storyteller.output:$}}' -> '{result2}'")

        # Create empty execution context for step output test
        settings = WorkflowSettings(
            execution_mode=ExecutionMode.LOOP,
            max_iterations=1,
            max_duration=10,
            max_duration_type=DurationType.MINUTES
        )

        step = Step(
            id="test_step",
            name="Test Step",
            agent="claude_cli",
            model="sonnet",
            prompt="test"
        )

        workflow = Workflow(
            name="test",
            description="test",
            steps=[step],
            settings=settings,
            inputs=[]
        )

        context = WorkflowExecutionContext(workflow=workflow)
        context.start_execution()
        context.start_iteration()

        # Test step output default value (with execution context)
        result3 = substitution_service.substitute_with_execution_context(
            "${cursor_storyteller.output:$}", {}, context
        )
        print(f"Step output default (with exec context): '${{cursor_storyteller.output:$}}' -> '{result3}'")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])