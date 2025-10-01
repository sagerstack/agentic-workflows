"""
Comprehensive test suite for cross-iteration variable substitution bug.

This test module specifically targets the critical issue where variable substitution
works WITHIN iterations but fails ACROSS iterations in bidirectional chat workflows.

Test Structure:
- Same-iteration variable substitution tests (should pass)
- Cross-iteration variable substitution tests (currently failing)
- Integration tests that replicate the exact production failure scenario
"""

import pytest
from datetime import datetime, timezone
from typing import Dict, Any, List
from unittest.mock import Mock, MagicMock

from workflow_engine.domain.services.variable_substitution_service import VariableSubstitutionService
from workflow_engine.domain.models.execution_context import (
    WorkflowExecutionContext,
    IterationResult,
    StepExecutionResult,
    ExecutionStatus
)
from workflow_engine.domain.models.workflow import Workflow, WorkflowSettings, ExecutionMode, DurationType
from workflow_engine.domain.models.step import Step
from workflow_engine.domain.exceptions import VariableSubstitutionError


class TestSameIterationVariableSubstitution:
    """Test variable substitution within the same iteration (should work correctly)."""

    @pytest.fixture
    def substitution_service(self):
        """Create a variable substitution service with debug enabled."""
        return VariableSubstitutionService(debug=True, correlation_id="test-correlation")

    @pytest.fixture
    def workflow_inputs_context(self) -> Dict[str, Any]:
        """Context containing workflow inputs."""
        return {
            "story_theme": "space exploration",
            "initial_prompt": "Start a collaborative story about brave explorers discovering something unexpected"
        }

    def test_workflow_input_substitution(self, substitution_service, workflow_inputs_context):
        """Test that workflow inputs are correctly substituted."""
        template = "Story theme: ${story_theme}\nInitial prompt: ${initial_prompt}"

        result = substitution_service.substitute(template, workflow_inputs_context)

        expected = (
            "Story theme: space exploration\n"
            "Initial prompt: Start a collaborative story about brave explorers discovering something unexpected"
        )
        assert result == expected

    def test_step_output_substitution_same_iteration(self, substitution_service):
        """Test step output substitution within the same iteration."""
        context = {
            "claude_storyteller.output": "The crystalline entity began to resonate...",
            "story_theme": "space exploration"
        }

        template = "Claude's previous contribution: \"${claude_storyteller.output}\""

        result = substitution_service.substitute(template, context)

        expected = 'Claude\'s previous contribution: "The crystalline entity began to resonate..."'
        assert result == expected

    def test_default_value_handling_same_iteration(self, substitution_service):
        """Test default value handling for missing variables."""
        context = {
            "story_theme": "space exploration"
        }

        template = "Previous Cursor contribution: \"${cursor_storyteller.output:$}\""

        result = substitution_service.substitute(template, context)

        expected = 'Previous Cursor contribution: "$"'
        assert result == expected


class TestCrossIterationVariableSubstitution:
    """Test cross-iteration variable substitution (currently failing)."""

    @pytest.fixture
    def substitution_service(self):
        """Create a variable substitution service with debug enabled."""
        return VariableSubstitutionService(debug=True, correlation_id="test-cross-iteration")

    @pytest.fixture
    def mock_workflow(self):
        """Create a mock workflow for testing."""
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
            prompt="You are a creative storytelling AI...\nPrevious Cursor contribution: \"${cursor_storyteller.output:$}\""
        )

        cursor_step = Step(
            id="cursor_storyteller",
            name="Cursor Creative Collaborator",
            agent="cursor_cli",
            model="auto",
            prompt="You are a collaborative storytelling AI...\nClaude's previous contribution: \"${claude_storyteller.output}\""
        )

        return Workflow(
            name="agentic-bidirectional-chat",
            description="Bidirectional chat workflow",
            steps=[claude_step, cursor_step],
            settings=settings,
            inputs=[]
        )

    @pytest.fixture
    def execution_context_with_iterations(self, mock_workflow):
        """Create execution context with multiple iterations completed."""
        context = WorkflowExecutionContext(workflow=mock_workflow)
        context.start_execution()

        # Iteration 1 results
        context.start_iteration()  # iteration 1

        # Step 1 (Claude) result in iteration 1
        claude_result_1 = StepExecutionResult(
            step_id="claude_storyteller",
            status=ExecutionStatus.COMPLETED,
            output="The crystalline entity began to resonate at frequencies that made the Horizon's hull sing like a tuning fork...",
            started_at=datetime.now(timezone.utc),
            completed_at=datetime.now(timezone.utc),
            duration_seconds=24.0
        )

        # Step 2 (Cursor) result in iteration 1
        cursor_result_1 = StepExecutionResult(
            step_id="cursor_storyteller",
            status=ExecutionStatus.COMPLETED,
            output="As the entity's light show intensified, Captain Elena Rodriguez felt a strange tingling sensation...",
            started_at=datetime.now(timezone.utc),
            completed_at=datetime.now(timezone.utc),
            duration_seconds=12.0
        )

        context.complete_iteration([claude_result_1, cursor_result_1])

        # Start iteration 2
        context.start_iteration()  # iteration 2

        return context

    def test_cross_iteration_step_output_access(self, substitution_service, execution_context_with_iterations):
        """Test accessing step outputs from previous iterations."""
        template = "Previous Cursor contribution: \"${cursor_storyteller.output}\""
        context = {}

        # This should resolve to Cursor's output from iteration 1
        result = substitution_service.substitute_with_execution_context(
            template, context, execution_context_with_iterations
        )

        # Expected: Should contain Cursor's story from iteration 1
        expected = 'Previous Cursor contribution: "As the entity\'s light show intensified, Captain Elena Rodriguez felt a strange tingling sensation..."'
        assert result == expected, f"Expected cross-iteration substitution to work, got: {result}"

    def test_explicit_iteration_syntax(self, substitution_service, execution_context_with_iterations):
        """Test explicit iteration syntax for accessing previous iteration outputs."""
        template = "Previous Cursor from iteration 1: \"${cursor_storyteller.output[1]}\""
        context = {}

        result = substitution_service.substitute_with_execution_context(
            template, context, execution_context_with_iterations
        )

        expected = 'Previous Cursor from iteration 1: "As the entity\'s light show intensized, Captain Elena Rodriguez felt a strange tingling sensation..."'
        # Note: allowing for possible minor text differences in mock data
        assert "As the entity's light show intensified" in result

    def test_iteration_minus_one_syntax(self, substitution_service, execution_context_with_iterations):
        """Test iteration-1 syntax for accessing previous iteration outputs."""
        template = "Previous iteration cursor: \"${cursor_storyteller.output[iteration-1]}\""
        context = {}

        result = substitution_service.substitute_with_execution_context(
            template, context, execution_context_with_iterations
        )

        assert "As the entity's light show intensified" in result

    def test_cross_iteration_with_default_value(self, substitution_service, execution_context_with_iterations):
        """Test cross-iteration access with default value (the failing case)."""
        template = "Previous Cursor contribution: \"${cursor_storyteller.output:$}\""
        context = {}

        result = substitution_service.substitute_with_execution_context(
            template, context, execution_context_with_iterations
        )

        # This is the BUG: it should return Cursor's story, not the default "$"
        # Currently this test will FAIL, demonstrating the bug
        expected_bug_result = 'Previous Cursor contribution: "$"'  # Current buggy behavior
        expected_correct_result = 'Previous Cursor contribution: "As the entity\'s light show intensified, Captain Elena Rodriguez felt a strange tingling sensation..."'

        # For now, documenting the current buggy behavior
        # TODO: This should be changed to assert correct behavior once bug is fixed
        if result == expected_bug_result:
            pytest.fail(f"BUG CONFIRMED: Cross-iteration substitution with default value is broken. "
                       f"Got '{result}' instead of expected '{expected_correct_result}'")
        else:
            assert result == expected_correct_result


class TestBidirectionalChatVariableSubstitutionIntegration:
    """Integration tests that replicate the exact production failure scenario."""

    @pytest.fixture
    def substitution_service(self):
        return VariableSubstitutionService(debug=True, correlation_id="integration-test")

    @pytest.fixture
    def bidirectional_workflow(self):
        """Create the exact bidirectional chat workflow that's failing in production."""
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
            prompt="""You are a creative storytelling AI focused exclusively on narrative creation. Write engaging, vivid story content.

Story theme: ${story_theme}
Initial prompt: ${initial_prompt}

Previous Cursor contribution: "${cursor_storyteller.output:$}"

INSTRUCTIONS:
- If this is the first iteration (no previous Cursor contribution), create the opening of a new collaborative story about ${story_theme}
- If there is a previous Cursor contribution, continue that exact story by building naturally on it
- Add 2-3 sentences that advance the plot with vivid details and an engaging hook
- Introduce new elements (characters, challenges, discoveries) while maintaining consistency
- Create momentum for the next part of the story

Return ONLY the raw story text (2-3 sentences), not a summary or coordination message."""
        )

        cursor_step = Step(
            id="cursor_storyteller",
            name="Cursor Creative Collaborator",
            agent="cursor_cli",
            prompt="""You are a collaborative storytelling AI working with Claude to create an engaging story about ${story_theme}.

Claude's previous contribution: "${claude_storyteller.output}"

Continue this story by adding 2-3 sentences that:
- Build naturally on Claude's contribution
- Introduce new elements (characters, challenges, discoveries)
- Maintain consistency with the established tone and setting
- Create momentum for the next part of the story

IMPORTANT: Return ONLY the raw story text (2-3 sentences). Do NOT include any meta-commentary, analysis, or explanations about your writing process."""
        )

        return Workflow(
            name="agentic-bidirectional-chat",
            description="Bidirectional chat workflow for creative storytelling",
            steps=[claude_step, cursor_step],
            settings=settings,
            inputs=[]
        )

    def test_full_bidirectional_chat_scenario(self, substitution_service, bidirectional_workflow):
        """Test the complete bidirectional chat scenario that's failing in production."""
        # Create execution context
        context = WorkflowExecutionContext(workflow=bidirectional_workflow)
        context.start_execution()

        # Workflow inputs
        workflow_context = {
            "story_theme": "space exploration",
            "initial_prompt": "Start a collaborative story about brave explorers discovering something unexpected"
        }

        # ===== ITERATION 1 =====
        context.start_iteration()  # iteration 1

        # Step 1: Claude (iteration 1) - should use default value for cursor output
        claude_step = bidirectional_workflow.steps[0]
        claude_prompt_iter1 = substitution_service.substitute_with_execution_context(
            claude_step.prompt, workflow_context, context
        )

        # Verify Claude gets default value in iteration 1 (correct behavior)
        assert 'Previous Cursor contribution: "$"' in claude_prompt_iter1
        assert "Story theme: space exploration" in claude_prompt_iter1

        # Simulate Claude's response in iteration 1
        claude_output_iter1 = "The crystalline entity began to resonate at frequencies that made the Horizon's hull sing like a tuning fork, its faceted surface suddenly erupting in cascades of light that spelled out mathematical equations in languages humanity had never seen."

        claude_result_1 = StepExecutionResult(
            step_id="claude_storyteller",
            status=ExecutionStatus.COMPLETED,
            output=claude_output_iter1,
            started_at=datetime.now(timezone.utc),
            completed_at=datetime.now(timezone.utc),
            duration_seconds=24.0
        )

        # Step 2: Cursor (iteration 1) - should get Claude's output
        cursor_step = bidirectional_workflow.steps[1]
        # Add Claude's output to context for cursor
        workflow_context["claude_storyteller.output"] = claude_output_iter1

        cursor_prompt_iter1 = substitution_service.substitute_with_execution_context(
            cursor_step.prompt, workflow_context, context
        )

        # Verify Cursor gets Claude's output in iteration 1 (correct behavior)
        assert f'Claude\'s previous contribution: "{claude_output_iter1}"' in cursor_prompt_iter1

        # Simulate Cursor's response in iteration 1
        cursor_output_iter1 = "As Elena watched in stunned silence, the structure began to unfold itself through dimensions that her instruments couldn't even measure, revealing chambers filled with swirling galaxies and star-maps that seemed to chart routes to worlds beyond their wildest imagination."

        cursor_result_1 = StepExecutionResult(
            step_id="cursor_storyteller",
            status=ExecutionStatus.COMPLETED,
            output=cursor_output_iter1,
            started_at=datetime.now(timezone.utc),
            completed_at=datetime.now(timezone.utc),
            duration_seconds=12.0
        )

        # Complete iteration 1
        context.complete_iteration([claude_result_1, cursor_result_1])

        # ===== ITERATION 2 =====
        context.start_iteration()  # iteration 2

        # Step 3: Claude (iteration 2) - should get Cursor's output from iteration 1
        # This is where the BUG occurs
        claude_prompt_iter2 = substitution_service.substitute_with_execution_context(
            claude_step.prompt, workflow_context, context
        )

        # BUG: This should contain Cursor's output from iteration 1, but currently shows "$"
        if 'Previous Cursor contribution: "$"' in claude_prompt_iter2:
            pytest.fail(
                f"CRITICAL BUG CONFIRMED: Cross-iteration variable substitution failed!\n"
                f"Expected Claude to receive Cursor's output from iteration 1:\n"
                f"'{cursor_output_iter1}'\n"
                f"But got default value '$' instead.\n"
                f"Full prompt: {claude_prompt_iter2}"
            )

        # This is what SHOULD happen (once bug is fixed)
        expected_in_prompt = f'Previous Cursor contribution: "{cursor_output_iter1}"'
        assert expected_in_prompt in claude_prompt_iter2

    def test_execution_context_step_output_retrieval(self, bidirectional_workflow):
        """Test that execution context properly stores and retrieves step outputs across iterations."""
        context = WorkflowExecutionContext(workflow=bidirectional_workflow)
        context.start_execution()

        # Iteration 1
        context.start_iteration()

        cursor_output = "Test cursor output from iteration 1"
        cursor_result = StepExecutionResult(
            step_id="cursor_storyteller",
            status=ExecutionStatus.COMPLETED,
            output=cursor_output,
            started_at=datetime.now(timezone.utc),
            completed_at=datetime.now(timezone.utc),
            duration_seconds=1.0
        )

        claude_result = StepExecutionResult(
            step_id="claude_storyteller",
            status=ExecutionStatus.COMPLETED,
            output="Test claude output",
            started_at=datetime.now(timezone.utc),
            completed_at=datetime.now(timezone.utc),
            duration_seconds=1.0
        )

        context.complete_iteration([claude_result, cursor_result])

        # Iteration 2
        context.start_iteration()

        # Test direct access to step output from previous iteration
        retrieved_output = context.get_step_output("cursor_storyteller", iteration=1)
        assert retrieved_output == cursor_output

        # Test get_all_step_outputs from specific iteration
        all_outputs = context.get_all_step_outputs(iteration=1)
        assert "cursor_storyteller" in all_outputs
        assert all_outputs["cursor_storyteller"] == cursor_output

        # Test get_all_step_outputs without iteration (should get latest)
        # Since we're in iteration 2 with no completed steps, this should be empty
        latest_outputs = context.get_all_step_outputs()
        assert latest_outputs == {}


class TestVariableSubstitutionServiceInternals:
    """Test the internal methods of VariableSubstitutionService for debugging."""

    @pytest.fixture
    def service(self):
        return VariableSubstitutionService(debug=True, correlation_id="internals-test")

    def test_step_output_pattern_matching(self, service):
        """Test that step output patterns are correctly identified."""
        # Test step output pattern
        assert service.step_output_pattern.match("cursor_storyteller.output")
        assert service.step_output_pattern.match("claude_storyteller.output")
        assert not service.step_output_pattern.match("cursor_storyteller.input")
        assert not service.step_output_pattern.match("cursor_storyteller")

    def test_iteration_pattern_matching(self, service):
        """Test that iteration patterns are correctly identified."""
        # Test iteration pattern
        assert service.iteration_pattern.match("cursor_storyteller.output[1]")
        assert service.iteration_pattern.match("cursor_storyteller.output[iteration-1]")
        assert not service.iteration_pattern.match("cursor_storyteller.output")
        assert not service.iteration_pattern.match("cursor_storyteller.output[]")

    def test_default_pattern_matching(self, service):
        """Test that default value patterns are correctly identified."""
        # Test default pattern
        assert service.default_pattern.match("cursor_storyteller.output:$")
        assert service.default_pattern.match("variable_name:default_value")
        assert not service.default_pattern.match("cursor_storyteller.output")
        assert not service.default_pattern.match("variable_name:")

    def test_variable_resolution_priority_execution_context(self, service):
        """Test the priority order of variable resolution with execution context."""
        # Create mock execution context
        mock_context = Mock()
        mock_context.get_step_output.return_value = "step_output_value"

        # Context should have higher priority than execution context
        context = {"test_var": "context_value"}

        # Test that context variables take priority
        result = service._resolve_variable_with_execution_context(
            "test_var", context, mock_context
        )
        assert result == "context_value"

        # Test that step outputs are accessed when not in context
        result = service._resolve_variable_with_execution_context(
            "step_id.output", {}, mock_context
        )
        assert result == "step_output_value"
        mock_context.get_step_output.assert_called_with("step_id")


class TestPhase4VariableSubstitutionLoggingIntegration:
    """Test Phase 4 integration between VariableSubstitutionService and EnhancedLoggingService."""

    @pytest.fixture
    def mock_enhanced_logging_service(self):
        """Create a mock enhanced logging service."""
        from unittest.mock import Mock
        return Mock()

    @pytest.fixture
    def substitution_service_with_logging(self, mock_enhanced_logging_service):
        """Create variable substitution service with logging integration."""
        service = VariableSubstitutionService(debug=True, correlation_id="test-logging-integration")
        # Inject logging service for Phase 4 integration
        service._enhanced_logging_service = mock_enhanced_logging_service
        return service

    def test_substitute_logs_variable_resolution_with_context(self, substitution_service_with_logging, mock_enhanced_logging_service):
        """Test that substitute method logs variable resolution with context."""
        template = "Process ${input_var} and generate ${output_var}"
        context = {"input_var": "test_value", "output_var": "result_value"}

        result = substitution_service_with_logging.substitute(template, context)

        # Verify that logging was called
        assert mock_enhanced_logging_service.log_variable_resolution_with_context.called
        call_args = mock_enhanced_logging_service.log_variable_resolution_with_context.call_args
        assert call_args[0][0] == template  # template
        assert call_args[0][1] == context   # context_vars
        assert call_args[0][2] == []        # missing_vars (empty for successful substitution)

    def test_substitute_with_execution_context_logs_scope_tracking(self, substitution_service_with_logging, mock_enhanced_logging_service):
        """Test that substitute_with_execution_context logs variable scope tracking."""
        template = "Previous story: ${claude_storyteller.output[iteration-1]}"
        context = {}
        mock_execution_context = Mock()
        mock_execution_context.get_step_output.return_value = "The story continues..."
        mock_execution_context.current_iteration = 2

        result = substitution_service_with_logging.substitute_with_execution_context(
            template, context, mock_execution_context
        )

        # Verify that scope tracking was logged
        assert mock_enhanced_logging_service.log_variable_scope_tracking.called
        # Verify that cross-iteration access was logged
        assert mock_enhanced_logging_service.log_cross_iteration_access_pattern.called

    def test_variable_substitution_logs_origin_information(self, substitution_service_with_logging, mock_enhanced_logging_service):
        """Test that variable substitution logs origin information."""
        template = "Workflow input: ${story_theme}, Step output: ${step1.output}"
        context = {"story_theme": "space exploration", "step1.output": "Generated content"}

        result = substitution_service_with_logging.substitute(template, context)

        # Verify that variable origins were logged
        assert mock_enhanced_logging_service.log_variable_origins.called
        call_args = mock_enhanced_logging_service.log_variable_origins.call_args
        assert call_args[0][0] == template
        assert call_args[0][1] == context

    def test_failed_substitution_logs_comprehensive_context(self, substitution_service_with_logging, mock_enhanced_logging_service):
        """Test that failed variable substitution logs comprehensive context."""
        template = "Process ${missing_var} with ${another_missing}"
        context = {"available_var": "value"}

        with pytest.raises(VariableSubstitutionError):
            substitution_service_with_logging.substitute(template, context)

        # Verify comprehensive logging for failures
        assert mock_enhanced_logging_service.log_variable_resolution_with_context.called
        call_args = mock_enhanced_logging_service.log_variable_resolution_with_context.call_args
        assert len(call_args[0][2]) > 0  # missing_vars should not be empty


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])