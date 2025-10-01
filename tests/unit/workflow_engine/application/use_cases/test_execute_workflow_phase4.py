"""
Test Phase 4 enhancements for ExecuteWorkflowUseCase.

Tests the enhanced context_variables field implementation for variable resolution transparency.
"""

import pytest
from unittest.mock import Mock
from datetime import datetime, timezone

from workflow_engine.application.use_cases.execute_workflow import ExecuteWorkflowUseCase
from workflow_engine.domain.models.execution_context import ExecutionStatus


class TestPhase4ContextVariablesEnhancement:
    """Test Phase 4 enhancement of context_variables field in ExecuteWorkflowUseCase."""

    @pytest.fixture
    def use_case_with_enhanced_logging(self):
        """Create ExecuteWorkflowUseCase with enhanced logging service."""
        workflow_parser = Mock()
        agent_factory = Mock()
        file_system = Mock()
        variable_substitution_service = Mock()
        iteration_management_service = Mock()
        output_validation_service = Mock()
        file_processing_service = Mock()
        metrics_service = Mock()
        timeout_management_service = Mock()
        conversation_markdown_service = Mock()
        enhanced_logging_service = Mock()

        return ExecuteWorkflowUseCase(
            workflow_parser=workflow_parser,
            agent_factory=agent_factory,
            file_system=file_system,
            variable_substitution_service=variable_substitution_service,
            iteration_management_service=iteration_management_service,
            output_validation_service=output_validation_service,
            file_processing_service=file_processing_service,
            metrics_service=metrics_service,
            timeout_management_service=timeout_management_service,
            conversation_markdown_service=conversation_markdown_service,
            enhanced_logging_service=enhanced_logging_service,
        )

    def test_enhanced_context_variables_includes_workflow_inputs(self, use_case_with_enhanced_logging):
        """Test that enhanced context variables include workflow input names."""
        # Create mock workflow with inputs
        workflow_input1 = Mock()
        workflow_input1.name = "story_theme"
        workflow_input2 = Mock()
        workflow_input2.name = "initial_prompt"

        workflow = Mock()
        workflow.inputs = [workflow_input1, workflow_input2]

        context = Mock()
        context.execution_id = "exec-123"
        context.workflow = workflow
        context.global_context = {"story_theme": "space exploration", "initial_prompt": "Start a story"}
        context.iteration_results = []

        # Test enhanced context variables extraction
        enhanced_context = use_case_with_enhanced_logging._extract_enhanced_context_variables(context)

        assert "workflow_inputs" in enhanced_context
        assert "story_theme" in enhanced_context["workflow_inputs"]
        assert "initial_prompt" in enhanced_context["workflow_inputs"]

    def test_enhanced_context_variables_includes_step_outputs(self, use_case_with_enhanced_logging):
        """Test that enhanced context variables include step output names."""
        workflow = Mock()
        workflow.inputs = []

        # Create mock iteration with step results
        step_result1 = Mock()
        step_result1.step_id = "claude_storyteller"
        step_result1.status = ExecutionStatus.COMPLETED

        step_result2 = Mock()
        step_result2.step_id = "cursor_storyteller"
        step_result2.status = ExecutionStatus.COMPLETED

        iteration_result = Mock()
        iteration_result.step_results = [step_result1, step_result2]

        context = Mock()
        context.execution_id = "exec-123"
        context.workflow = workflow
        context.global_context = {}
        context.iteration_results = [iteration_result]

        # Test enhanced context variables extraction
        enhanced_context = use_case_with_enhanced_logging._extract_enhanced_context_variables(context)

        assert "step_outputs" in enhanced_context
        assert "claude_storyteller.output" in enhanced_context["step_outputs"]
        assert "cursor_storyteller.output" in enhanced_context["step_outputs"]

    def test_enhanced_context_variables_includes_iteration_variables(self, use_case_with_enhanced_logging):
        """Test that enhanced context variables include iteration-specific variables."""
        workflow = Mock()
        workflow.inputs = []

        context = Mock()
        context.execution_id = "exec-123"
        context.workflow = workflow
        context.global_context = {}
        context.iteration_results = []
        context.current_iteration = 2

        # Test enhanced context variables extraction
        enhanced_context = use_case_with_enhanced_logging._extract_enhanced_context_variables(context)

        assert "iteration_variables" in enhanced_context
        assert "current_iteration" in enhanced_context["iteration_variables"]

    def test_enhanced_context_variables_includes_variable_sources(self, use_case_with_enhanced_logging):
        """Test that enhanced context variables include variable source tracking."""
        workflow_input = Mock()
        workflow_input.name = "story_theme"

        workflow = Mock()
        workflow.inputs = [workflow_input]

        step_result = Mock()
        step_result.step_id = "claude_storyteller"
        step_result.status = ExecutionStatus.COMPLETED

        iteration_result = Mock()
        iteration_result.step_results = [step_result]
        iteration_result.iteration_number = 1

        context = Mock()
        context.execution_id = "exec-123"
        context.workflow = workflow
        context.global_context = {"story_theme": "space exploration"}
        context.iteration_results = [iteration_result]
        context.current_iteration = 2

        # Test enhanced context variables extraction
        enhanced_context = use_case_with_enhanced_logging._extract_enhanced_context_variables(context)

        assert "variable_sources" in enhanced_context
        assert "story_theme" in enhanced_context["variable_sources"]
        assert enhanced_context["variable_sources"]["story_theme"] == "workflow_input"
        assert "claude_storyteller.output" in enhanced_context["variable_sources"]
        assert enhanced_context["variable_sources"]["claude_storyteller.output"] == "step_output_iteration_1"

    def test_logs_enhanced_context_variables_during_execution(self, use_case_with_enhanced_logging):
        """Test that enhanced context variables are logged during step execution."""
        # This will be tested when we integrate the enhanced context logging
        # into the actual execution flow
        workflow = Mock()
        workflow.inputs = []

        context = Mock()
        context.execution_id = "exec-123"
        context.workflow = workflow
        context.global_context = {}
        context.iteration_results = []

        # Verify that log_enhanced_context_variables would be called
        enhanced_context = use_case_with_enhanced_logging._extract_enhanced_context_variables(context)

        # The actual logging call will be tested in integration
        assert "workflow_inputs" in enhanced_context
        assert "step_outputs" in enhanced_context
        assert "iteration_variables" in enhanced_context
        assert "variable_sources" in enhanced_context


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])