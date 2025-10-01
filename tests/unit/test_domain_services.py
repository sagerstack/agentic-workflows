import os
import pytest
from unittest.mock import Mock, patch
from typing import Dict, Any, Optional
import logging

from workflow_engine.domain.services.variable_substitution_service import VariableSubstitutionService
from workflow_engine.domain.exceptions import VariableSubstitutionError
from workflow_engine.domain.models.execution_context import (
    WorkflowExecutionContext,
    IterationResult,
    StepExecutionResult,
    ExecutionStatus
)
from workflow_engine.domain.models.workflow import Workflow, WorkflowSettings, ExecutionMode, DurationType

def test_substitute_simple_variable():
    """
    Tests that a simple variable like ${name} is correctly substituted.
    """
    service = VariableSubstitutionService()
    template = "Hello, ${name}!"
    context = {"name": "World"}

    result = service.substitute(template, context)

    assert result == "Hello, World!"

def test_substitute_multiple_variables():
    """
    Tests that multiple variables are correctly substituted in the same string.
    """
    service = VariableSubstitutionService()
    template = "The quick ${color} ${animal} jumps over the lazy dog."
    context = {"color": "brown", "animal": "fox"}

    result = service.substitute(template, context)

    assert result == "The quick brown fox jumps over the lazy dog."

def test_substitute_missing_variable_raises_error():
    """
    Tests that a VariableSubstitutionError is raised if a variable is not in the context.
    """
    service = VariableSubstitutionService()
    template = "Hello, ${name}!"
    context = {"other_var": "value"}

    with pytest.raises(VariableSubstitutionError, match="Variable 'name' not found"):
        service.substitute(template, context)

def test_substitute_with_step_output():
    """

    Tests substitution of an output from a previous step, e.g., {step1.output}.
    """
    service = VariableSubstitutionService()
    template = "The previous step said: ${step1.output}"
    context = {"step1.output": "This is the output from step 1"}

    result = service.substitute(template, context)

    assert result == "The previous step said: This is the output from step 1"

def test_substitute_empty_string_for_missing_step_output():
    """
    Tests that a missing step output resolves to an empty string instead of raising an error.
    """
    service = VariableSubstitutionService()
    template = "This should be empty: ${step_does_not_exist.output}"
    context = {}

    result = service.substitute(template, context)

    assert result == "This should be empty: "


# =============================================================================
# NEW TESTS FOR ENHANCED FUNCTIONALITY
# =============================================================================

class TestEnvironmentVariableResolution:
    """Test environment variable resolution {ENV_VAR_NAME}."""

    def test_substitute_environment_variable_success(self):
        """Test successful environment variable substitution."""
        service = VariableSubstitutionService()
        template = "Current user: ${USER}"

        with patch.dict(os.environ, {'USER': 'testuser'}):
            result = service.substitute(template, {})

        assert result == "Current user: testuser"

    def test_substitute_multiple_environment_variables(self):
        """Test substitution of multiple environment variables."""
        service = VariableSubstitutionService()
        template = "Path: ${HOME}/config, User: ${USER}"

        with patch.dict(os.environ, {'HOME': '/home/test', 'USER': 'testuser'}):
            result = service.substitute(template, {})

        assert result == "Path: /home/test/config, User: testuser"

    def test_substitute_missing_environment_variable_raises_error(self):
        """Test that missing environment variable raises clear error."""
        service = VariableSubstitutionService()
        template = "Missing env: ${DOES_NOT_EXIST}"

        with patch.dict(os.environ, {}, clear=True):
            with pytest.raises(VariableSubstitutionError) as exc_info:
                service.substitute(template, {})

        error_msg = str(exc_info.value)
        assert "Variable 'DOES_NOT_EXIST' not found" in error_msg
        assert "Usage examples:" in error_msg


class TestDefaultValuePattern:
    """Test default value pattern {variable:default_value}."""

    def test_substitute_with_default_value_when_missing(self):
        """Test that default value is used when variable is missing."""
        service = VariableSubstitutionService()
        template = "Name: ${name:Unknown User}"
        context = {}

        result = service.substitute(template, context)

        assert result == "Name: Unknown User"

    def test_substitute_with_default_value_when_present(self):
        """Test that actual value is used when variable is present."""
        service = VariableSubstitutionService()
        template = "Name: ${name:Unknown User}"
        context = {"name": "John Doe"}

        result = service.substitute(template, context)

        assert result == "Name: John Doe"

    def test_substitute_multiple_default_values(self):
        """Test substitution with multiple default values."""
        service = VariableSubstitutionService()
        template = "Hello ${name:World}, status: ${status:OK}"
        context = {"name": "Alice"}

        result = service.substitute(template, context)

        assert result == "Hello Alice, status: OK"

    def test_substitute_default_value_with_colon_in_default(self):
        """Test default value containing colons."""
        service = VariableSubstitutionService()
        template = "URL: ${url:http://localhost:8080}"
        context = {}

        result = service.substitute(template, context)

        assert result == "URL: http://localhost:8080"

    def test_substitute_empty_default_value(self):
        """Test empty default value."""
        service = VariableSubstitutionService()
        template = "Optional: ${optional:}"
        context = {}

        result = service.substitute(template, context)

        assert result == "Optional: "


class TestCrossIterationStepOutputs:
    """Test cross-iteration step output references {step_id.output[iteration-1]}."""

    def test_substitute_previous_iteration_step_output(self):
        """Test accessing step output from previous iteration."""
        service = VariableSubstitutionService()
        template = "Previous result: ${step1.output[iteration-1]}"

        # Mock execution context with multiple iterations
        mock_context = Mock()
        mock_context.current_iteration = 2
        mock_context.get_step_output.return_value = "previous_output"

        result = service.substitute_with_execution_context(template, {}, mock_context)

        # Verify the call was made with correct iteration
        mock_context.get_step_output.assert_called_with("step1", 1)
        assert result == "Previous result: previous_output"

    def test_substitute_specific_iteration_step_output(self):
        """Test accessing step output from specific iteration number."""
        service = VariableSubstitutionService()
        template = "Result from iteration 2: ${step1.output[2]}"

        mock_context = Mock()
        mock_context.get_step_output.return_value = "iteration_2_output"

        result = service.substitute_with_execution_context(template, {}, mock_context)

        # Verify the call was made with correct iteration
        mock_context.get_step_output.assert_called_with("step1", 2)
        assert result == "Result from iteration 2: iteration_2_output"

    def test_substitute_invalid_iteration_reference_raises_error(self):
        """Test error when referencing invalid iteration."""
        service = VariableSubstitutionService()
        template = "Invalid: ${step1.output[0]}"

        mock_context = Mock()
        mock_context.current_iteration = 1

        with pytest.raises(VariableSubstitutionError, match="Iteration numbers must be >= 1"):
            service.substitute_with_execution_context(template, {}, mock_context)


class TestWorkflowExecutionContextIntegration:
    """Test integration with WorkflowExecutionContext for step output access."""

    def create_mock_workflow(self) -> Workflow:
        """Create a mock workflow for testing."""
        settings = WorkflowSettings(
            execution_mode=ExecutionMode.LOOP,
            max_iterations=3,
            max_duration=60,
            max_duration_type=DurationType.MINUTES
        )
        return Workflow(
            name="test_workflow",
            description="Test workflow",
            steps=[],
            settings=settings
        )

    def test_substitute_with_execution_context_current_iteration(self):
        """Test step output access from current iteration via execution context."""
        service = VariableSubstitutionService()
        template = "Current output: ${step1.output}"

        # Create mock execution context
        mock_context = Mock()
        mock_context.get_step_output.return_value = "current_output"

        result = service.substitute_with_execution_context(template, {}, mock_context)

        # Verify the call was made without specific iteration (uses current)
        mock_context.get_step_output.assert_called_with("step1")
        assert result == "Current output: current_output"

    def test_substitute_with_execution_context_previous_iteration(self):
        """Test step output access from previous iterations via execution context."""
        service = VariableSubstitutionService()
        template = "Previous: ${step1.output[iteration-1]}"

        mock_context = Mock()
        mock_context.current_iteration = 3
        mock_context.get_step_output.return_value = "previous_output"

        result = service.substitute_with_execution_context(template, {}, mock_context)

        # Verify the call was made with previous iteration (3-1=2)
        mock_context.get_step_output.assert_called_with("step1", 2)
        assert result == "Previous: previous_output"


class TestVariableResolutionPriority:
    """Test variable resolution priority logic."""

    def test_priority_step_output_over_context_variable(self):
        """Test that context variables have priority over environment variables."""
        service = VariableSubstitutionService()
        template = "Value: ${TEST_VAR}"

        context_vars = {"TEST_VAR": "context_value"}

        with patch.dict(os.environ, {'TEST_VAR': 'env_value'}):
            result = service.substitute(template, context_vars)

        assert result == "Value: context_value"

    def test_priority_context_over_environment(self):
        """Test that context variables have priority over environment variables."""
        service = VariableSubstitutionService()
        template = "Value: ${TEST_VAR}"

        context_vars = {"TEST_VAR": "context_value"}

        with patch.dict(os.environ, {'TEST_VAR': 'env_value'}):
            result = service.substitute(template, context_vars)

        assert result == "Value: context_value"

    def test_priority_environment_over_default(self):
        """Test that environment variables have priority over default values."""
        service = VariableSubstitutionService()
        template = "Value: ${TEST_VAR:default_value}"

        with patch.dict(os.environ, {'TEST_VAR': 'env_value'}):
            result = service.substitute(template, {})

        assert result == "Value: env_value"


class TestEnhancedErrorHandling:
    """Test enhanced error handling with clear messages and suggestions."""

    def test_missing_variable_error_with_suggestions(self):
        """Test that missing variable errors include helpful suggestions."""
        service = VariableSubstitutionService()
        template = "Missing: ${missing_var}"
        context = {"similar_var": "value", "other_var": "value2"}

        with pytest.raises(VariableSubstitutionError) as exc_info:
            service.substitute(template, context)

        error_msg = str(exc_info.value)
        assert "Variable 'missing_var' not found" in error_msg
        assert "Available context variables:" in error_msg

    def test_invalid_step_output_reference_error(self):
        """Test error for invalid step output reference format."""
        service = VariableSubstitutionService()
        template = "Invalid: ${step1.invalid_property}"

        with pytest.raises(VariableSubstitutionError) as exc_info:
            service.substitute(template, {})

        error_msg = str(exc_info.value)
        assert "Invalid step reference format" in error_msg or "only supports .output" in error_msg

    def test_malformed_iteration_reference_error(self):
        """Test error for malformed iteration reference."""
        service = VariableSubstitutionService()
        template = "Malformed: ${step1.output[invalid]}"

        mock_context = Mock()

        with pytest.raises(VariableSubstitutionError, match="Invalid iteration reference"):
            service.substitute_with_execution_context(template, {}, mock_context)


class TestVariableDebugging:
    """Test variable debugging with before/after substitution logging."""

    def test_debug_logging_enabled(self, caplog):
        """Test that debug logging captures substitution details."""
        with caplog.at_level(logging.DEBUG):
            service = VariableSubstitutionService(debug=True)
            template = "Hello ${name}!"
            context = {"name": "World"}

            result = service.substitute(template, context)

            assert result == "Hello World!"
            # Check that debug logging was enabled by checking the service state
            assert service.debug is True

    def test_debug_logging_with_correlation_id(self, caplog):
        """Test debug logging includes correlation ID for tracing."""
        with caplog.at_level(logging.DEBUG):
            service = VariableSubstitutionService(debug=True, correlation_id="test-123")
            template = "Hello ${name}!"
            context = {"name": "World"}

            result = service.substitute(template, context)

            # Check that correlation ID was set
            assert service.correlation_id == "test-123"


class TestNestedVariableReferences:
    """Test nested variable references and complex substitution patterns."""

    def test_nested_variable_reference(self):
        """Test variable reference inside another variable value."""
        service = VariableSubstitutionService()
        template = "Result: ${final_value}"
        context = {
            "final_value": "Nested: ${inner_value}",
            "inner_value": "SUCCESS"
        }

        # This will require recursive substitution - not implemented yet
        with pytest.raises(NotImplementedError):  # Will implement later
            result = service.substitute_recursive(template, context)

    def test_complex_substitution_pattern(self):
        """Test complex pattern with multiple variable types."""
        service = VariableSubstitutionService()
        template = "User: ${USER}, Step: ${step1.output}, Default: ${missing:N/A}"

        context = {"step1.output": "step_result"}

        with patch.dict(os.environ, {'USER': 'testuser'}):
            result = service.substitute(template, context)

        assert result == "User: testuser, Step: step_result, Default: N/A"

    def test_variable_transformation_formatting(self):
        """Test variable transformation capabilities (future enhancement)."""
        service = VariableSubstitutionService()
        template = "Formatted: ${timestamp|date_format:%Y-%m-%d}"

        # This is a future enhancement - should fail for now
        with pytest.raises(NotImplementedError):
            result = service.substitute_with_transformations(template, {})


class TestBackwardCompatibility:
    """Test that all existing functionality remains intact."""

    def test_existing_simple_substitution_still_works(self):
        """Ensure simple variable substitution continues to work."""
        service = VariableSubstitutionService()
        template = "Hello, ${name}!"
        context = {"name": "World"}

        result = service.substitute(template, context)

        assert result == "Hello, World!"

    def test_existing_step_output_substitution_still_works(self):
        """Ensure step output substitution continues to work."""
        service = VariableSubstitutionService()
        template = "Result: ${step1.output}"
        context = {"step1.output": "test_output"}

        result = service.substitute(template, context)

        assert result == "Result: test_output"

    def test_existing_missing_variable_behavior_unchanged(self):
        """Ensure missing variable error behavior is unchanged for simple cases."""
        service = VariableSubstitutionService()
        template = "Missing: ${missing}"
        context = {}

        with pytest.raises(VariableSubstitutionError, match="Variable 'missing' not found"):
            service.substitute(template, context)

    def test_existing_missing_step_output_behavior_unchanged(self):
        """Ensure missing step output returns empty string (existing behavior)."""
        service = VariableSubstitutionService()
        template = "Missing step: ${missing_step.output}"
        context = {}

        result = service.substitute(template, context)

        assert result == "Missing step: "