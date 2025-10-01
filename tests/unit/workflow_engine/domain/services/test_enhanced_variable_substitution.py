"""Tests for enhanced variable substitution with cross-iteration support."""

import pytest
import os
from unittest.mock import Mock, MagicMock
from datetime import datetime, timezone

from workflow_engine.domain.services.variable_substitution_service import VariableSubstitutionService
from workflow_engine.domain.models.execution_context import WorkflowExecutionContext, ExecutionStatus
from workflow_engine.domain.models.workflow import Workflow, WorkflowSettings, ExecutionMode
from workflow_engine.domain.models.step import Step, AgentType
from workflow_engine.domain.exceptions import VariableSubstitutionError


class TestEnhancedVariableSubstitution:
    """Test suite for enhanced variable substitution with cross-iteration support."""

    @pytest.fixture
    def substitution_service(self):
        """Create a VariableSubstitutionService instance for testing."""
        return VariableSubstitutionService(debug=True)

    @pytest.fixture
    def sample_workflow(self):
        """Create a sample workflow for testing."""
        return Workflow(
            name="Test Workflow",
            inputs=[],
            settings=WorkflowSettings(
                execution_mode=ExecutionMode.LOOP,
                max_iterations=3
            ),
            steps=[
                Step(
                    id="step1",
                    name="First Step",
                    prompt="Generate initial content",
                    agent=AgentType.CLAUDE_CODE,
                    model="claude-3-sonnet"
                ),
                Step(
                    id="step2",
                    name="Second Step",
                    prompt="Process {step1.output}",
                    agent=AgentType.GEMINI_CLI,
                    model="gemini-pro"
                )
            ]
        )

    @pytest.fixture
    def execution_context(self, sample_workflow):
        """Create a sample execution context for testing."""
        context = WorkflowExecutionContext(
            workflow_id="test-execution-123",
            workflow_name=sample_workflow.name,
            start_time=datetime.now(timezone.utc),
            initial_context={"initial_var": "test_value"},
            current_status=ExecutionStatus.RUNNING,
            workflow=sample_workflow,
        )
        
        # Add some step results for testing
        from workflow_engine.domain.models.execution_context import StepExecutionResult
        
        # Iteration 1 results
        context.start_iteration()
        context.add_step_result(StepExecutionResult(
            step_id="step1",
            iteration=1,
            output="First iteration output",
            status=ExecutionStatus.COMPLETED,
            start_time=datetime.now(timezone.utc),
            end_time=datetime.now(timezone.utc)
        ))
        context.add_step_result(StepExecutionResult(
            step_id="step2",
            iteration=1,
            output="Second iteration output",
            status=ExecutionStatus.COMPLETED,
            start_time=datetime.now(timezone.utc),
            end_time=datetime.now(timezone.utc)
        ))
        
        # Iteration 2 results
        context.start_iteration()
        context.add_step_result(StepExecutionResult(
            step_id="step1",
            iteration=2,
            output="Second iteration step1 output",
            status=ExecutionStatus.COMPLETED,
            start_time=datetime.now(timezone.utc),
            end_time=datetime.now(timezone.utc)
        ))
        
        return context

    def test_basic_variable_substitution(self, substitution_service):
        """Test basic variable substitution without execution context."""
        template = "Hello {name}, your value is {value}"
        context = {"name": "Alice", "value": 42}
        
        result = substitution_service.substitute(template, context)
        assert result == "Hello Alice, your value is 42"

    def test_step_output_substitution(self, substitution_service, execution_context):
        """Test step output substitution from current iteration."""
        template = "Processing {step1.output}"
        context = {}
        
        result = substitution_service.substitute_with_execution_context(
            template, context, execution_context
        )
        assert result == "Processing Second iteration step1 output"

    def test_cross_iteration_substitution(self, substitution_service, execution_context):
        """Test cross-iteration step output substitution."""
        template = "Previous iteration result: {step1.output[iteration-1]}"
        context = {}
        
        result = substitution_service.substitute_with_execution_context(
            template, context, execution_context
        )
        assert result == "Previous iteration result: First iteration output"

    def test_specific_iteration_substitution(self, substitution_service, execution_context):
        """Test specific iteration number substitution."""
        template = "From iteration 1: {step1.output[1]}"
        context = {}
        
        result = substitution_service.substitute_with_execution_context(
            template, context, execution_context
        )
        assert result == "From iteration 1: First iteration output"

    def test_environment_variable_substitution(self, substitution_service):
        """Test environment variable substitution."""
        # Set a test environment variable
        os.environ["TEST_VAR"] = "environment_value"
        
        try:
            template = "Environment value: {TEST_VAR}"
            context = {}
            
            result = substitution_service.substitute(template, context)
            assert result == "Environment value: environment_value"
        finally:
            # Clean up
            if "TEST_VAR" in os.environ:
                del os.environ["TEST_VAR"]

    def test_default_value_substitution(self, substitution_service):
        """Test default value substitution."""
        template = "Value: {missing_var:default_value}"
        context = {}
        
        result = substitution_service.substitute(template, context)
        assert result == "Value: default_value"

    def test_priority_order_context_over_env(self, substitution_service):
        """Test that context variables take priority over environment variables."""
        # Set environment variable
        os.environ["PRIORITY_TEST"] = "env_value"
        
        try:
            template = "Value: {PRIORITY_TEST}"
            context = {"PRIORITY_TEST": "context_value"}
            
            result = substitution_service.substitute(template, context)
            assert result == "Value: context_value"
        finally:
            if "PRIORITY_TEST" in os.environ:
                del os.environ["PRIORITY_TEST"]

    def test_complex_template_substitution(self, substitution_service, execution_context):
        """Test complex template with multiple variable types."""
        template = """
        Current iteration: {step1.output}
        Previous iteration: {step1.output[iteration-1]}
        From iteration 1: {step2.output[1]}
        Context var: {initial_var}
        Default: {missing:fallback}
        """
        context = {"initial_var": "test_value"}
        
        result = substitution_service.substitute_with_execution_context(
            template, context, execution_context
        )
        
        assert "Current iteration: Second iteration step1 output" in result
        assert "Previous iteration: First iteration output" in result
        assert "From iteration 1: Second iteration output" in result
        assert "Context var: test_value" in result
        assert "Default: fallback" in result

    def test_invalid_iteration_reference(self, substitution_service, execution_context):
        """Test error handling for invalid iteration references."""
        template = "Invalid: {step1.output[invalid]}"
        context = {}
        
        with pytest.raises(VariableSubstitutionError) as exc_info:
            substitution_service.substitute_with_execution_context(
                template, context, execution_context
            )
        
        assert "Invalid iteration reference" in str(exc_info.value)

    def test_iteration_number_too_low(self, substitution_service, execution_context):
        """Test error handling for iteration numbers < 1."""
        template = "Invalid: {step1.output[0]}"
        context = {}
        
        with pytest.raises(VariableSubstitutionError) as exc_info:
            substitution_service.substitute_with_execution_context(
                template, context, execution_context
            )
        
        assert "Iteration numbers must be >= 1" in str(exc_info.value)

    def test_missing_step_output(self, substitution_service, execution_context):
        """Test handling of missing step outputs."""
        template = "Missing: {nonexistent_step.output}"
        context = {}
        
        result = substitution_service.substitute_with_execution_context(
            template, context, execution_context
        )
        assert result == "Missing: "

    def test_missing_step_output_with_default(self, substitution_service, execution_context):
        """Test missing step output with default value."""
        template = "Missing: {nonexistent_step.output:default_output}"
        context = {}
        
        result = substitution_service.substitute_with_execution_context(
            template, context, execution_context
        )
        assert result == "Missing: default_output"

    def test_variable_not_found_error(self, substitution_service):
        """Test helpful error message for missing variables."""
        template = "Missing: {nonexistent_variable}"
        context = {"existing_var": "value"}
        
        with pytest.raises(VariableSubstitutionError) as exc_info:
            substitution_service.substitute(template, context)
        
        error_message = str(exc_info.value)
        assert "Variable 'nonexistent_variable' not found" in error_message
        assert "Available context variables" in error_message
        assert "Usage examples" in error_message

    def test_invalid_step_property_reference(self, substitution_service):
        """Test error handling for invalid step property references."""
        template = "Invalid: {step1.invalid_property}"
        context = {}
        
        with pytest.raises(VariableSubstitutionError) as exc_info:
            substitution_service.substitute(template, context)
        
        assert "Invalid step reference format" in str(exc_info.value)
        assert "only support '.output' property" in str(exc_info.value)

    def test_empty_template(self, substitution_service):
        """Test handling of empty template."""
        template = ""
        context = {"var": "value"}
        
        result = substitution_service.substitute(template, context)
        assert result == ""

    def test_template_without_variables(self, substitution_service):
        """Test template without any variables."""
        template = "This is a plain text template"
        context = {"var": "value"}
        
        result = substitution_service.substitute(template, context)
        assert result == "This is a plain text template"

    def test_nested_braces_handling(self, substitution_service):
        """Test handling of nested braces in template."""
        template = "Value: {var} and literal: {{literal}}"
        context = {"var": "test"}
        
        result = substitution_service.substitute(template, context)
        assert result == "Value: test and literal: {{literal}}"

    def test_none_value_handling(self, substitution_service):
        """Test handling of None values in context."""
        template = "Value: {var}"
        context = {"var": None}
        
        result = substitution_service.substitute(template, context)
        assert result == "Value: "

    def test_debug_logging(self, substitution_service, caplog):
        """Test that debug logging works correctly."""
        template = "Hello {name}"
        context = {"name": "Alice"}
        
        with caplog.at_level("DEBUG"):
            result = substitution_service.substitute(template, context)
        
        assert result == "Hello Alice"
        assert "Starting variable substitution" in caplog.text
        assert "Variable resolved" in caplog.text
        assert "Variable substitution completed" in caplog.text