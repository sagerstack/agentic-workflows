"""
Unit tests for TemplateService.

Tests the custom template system with [% %] syntax for conditional logic,
variable substitution integration, and error handling.
"""

import pytest
from workflow_engine.domain.services.template_service import TemplateService, TemplateProcessingError


class TestTemplateService:
    """Test cases for the TemplateService."""

    def setup_method(self):
        """Set up test fixtures."""
        self.template_service = TemplateService()

    def test_simple_template_without_conditions(self):
        """Test that simple templates without conditions pass through unchanged."""
        template = "This is a simple template with ${variable}"
        context = {"iteration_number": 1, "step_id": "test_step", "workflow_name": "test_workflow"}

        result = self.template_service.process_template(template, context)

        assert result == template

    def test_if_condition_first_iteration(self):
        """Test [% if iteration_number == 1 %] condition for first iteration."""
        template = "[% if iteration_number == 1 %]First iteration content[% else %]Later iteration content[% endif %]"
        context = {"iteration_number": 1, "step_id": "test_step", "workflow_name": "test_workflow"}

        result = self.template_service.process_template(template, context)

        assert result == "First iteration content"

    def test_if_condition_later_iteration(self):
        """Test [% if iteration_number == 1 %] condition for later iterations."""
        template = "[% if iteration_number == 1 %]First iteration content[% else %]Later iteration content[% endif %]"
        context = {"iteration_number": 2, "step_id": "test_step", "workflow_name": "test_workflow"}

        result = self.template_service.process_template(template, context)

        assert result == "Later iteration content"

    def test_if_condition_with_variables(self):
        """Test template with conditions that preserve variable substitution syntax."""
        template = """[% if iteration_number == 1 %]
Process ${input_file} for the first time
[% else %]
Continue processing ${input_file} with results from ${previous_step.output}
[% endif %]"""
        context = {"iteration_number": 2, "step_id": "test_step", "workflow_name": "test_workflow"}

        result = self.template_service.process_template(template, context)

        expected = """
Continue processing ${input_file} with results from ${previous_step.output}
"""
        assert result == expected

    def test_nested_conditions_not_supported(self):
        """Test that nested conditions raise an error."""
        template = "[% if iteration_number == 1 %][% if step_id == 'test' %]nested[% endif %][% endif %]"
        context = {"iteration_number": 1, "step_id": "test_step", "workflow_name": "test_workflow"}

        with pytest.raises(TemplateProcessingError) as exc_info:
            self.template_service.process_template(template, context)

        assert "nested conditions are not supported" in str(exc_info.value).lower()

    def test_missing_endif(self):
        """Test that missing [% endif %] raises an error."""
        template = "[% if iteration_number == 1 %]First iteration content[% else %]Later iteration content"
        context = {"iteration_number": 1, "step_id": "test_step", "workflow_name": "test_workflow"}

        with pytest.raises(TemplateProcessingError) as exc_info:
            self.template_service.process_template(template, context)

        assert "missing endif" in str(exc_info.value).lower()

    def test_missing_if_statement(self):
        """Test that [% else %] without [% if %] raises an error."""
        template = "Some content[% else %]Other content[% endif %]"
        context = {"iteration_number": 1, "step_id": "test_step", "workflow_name": "test_workflow"}

        with pytest.raises(TemplateProcessingError) as exc_info:
            self.template_service.process_template(template, context)

        assert "unexpected else" in str(exc_info.value).lower()

    def test_multiple_if_conditions(self):
        """Test multiple separate if conditions in same template."""
        template = """
[% if iteration_number == 1 %]First time[% else %]Not first[% endif %]
Some content between conditions
[% if step_id == 'test_step' %]Test step content[% else %]Other step[% endif %]
"""
        context = {"iteration_number": 2, "step_id": "test_step", "workflow_name": "test_workflow"}

        result = self.template_service.process_template(template, context)

        expected = """
Not first
Some content between conditions
Test step content
"""
        assert result == expected

    def test_if_condition_without_else(self):
        """Test [% if %] condition without [% else %] clause."""
        template = "[% if iteration_number == 1 %]First iteration only[% endif %]Always shown"
        context = {"iteration_number": 1, "step_id": "test_step", "workflow_name": "test_workflow"}

        result = self.template_service.process_template(template, context)

        assert result == "First iteration onlyAlways shown"

    def test_if_condition_without_else_later_iteration(self):
        """Test [% if %] condition without [% else %] clause for later iteration."""
        template = "[% if iteration_number == 1 %]First iteration only[% endif %]Always shown"
        context = {"iteration_number": 2, "step_id": "test_step", "workflow_name": "test_workflow"}

        result = self.template_service.process_template(template, context)

        assert result == "Always shown"

    def test_comparison_operators(self):
        """Test different comparison operators in conditions."""
        test_cases = [
            ("[% if iteration_number > 1 %]Greater[% endif %]", {"iteration_number": 2}, "Greater"),
            ("[% if iteration_number > 1 %]Greater[% endif %]", {"iteration_number": 1}, ""),
            ("[% if iteration_number >= 2 %]GreaterEqual[% endif %]", {"iteration_number": 2}, "GreaterEqual"),
            ("[% if iteration_number < 3 %]Less[% endif %]", {"iteration_number": 2}, "Less"),
            ("[% if iteration_number <= 2 %]LessEqual[% endif %]", {"iteration_number": 2}, "LessEqual"),
            ("[% if iteration_number != 1 %]NotEqual[% endif %]", {"iteration_number": 2}, "NotEqual"),
        ]

        for template, context_vars, expected in test_cases:
            context = {"step_id": "test_step", "workflow_name": "test_workflow", **context_vars}
            result = self.template_service.process_template(template, context)
            assert result == expected, f"Failed for template: {template}"

    def test_string_comparisons(self):
        """Test string comparisons in conditions."""
        template = "[% if step_id == 'test_step' %]Correct step[% else %]Wrong step[% endif %]"
        context = {"iteration_number": 1, "step_id": "test_step", "workflow_name": "test_workflow"}

        result = self.template_service.process_template(template, context)

        assert result == "Correct step"

    def test_string_comparisons_mismatch(self):
        """Test string comparisons that don't match."""
        template = "[% if step_id == 'other_step' %]Correct step[% else %]Wrong step[% endif %]"
        context = {"iteration_number": 1, "step_id": "test_step", "workflow_name": "test_workflow"}

        result = self.template_service.process_template(template, context)

        assert result == "Wrong step"

    def test_invalid_condition_syntax(self):
        """Test that invalid condition syntax raises an error."""
        template = "[% if invalid syntax %]content[% endif %]"
        context = {"iteration_number": 1, "step_id": "test_step", "workflow_name": "test_workflow"}

        with pytest.raises(TemplateProcessingError) as exc_info:
            self.template_service.process_template(template, context)

        assert "invalid condition syntax" in str(exc_info.value).lower()

    def test_context_variable_missing(self):
        """Test that missing context variables are handled gracefully."""
        template = "[% if missing_var == 1 %]Found[% else %]Not found[% endif %]"
        context = {"iteration_number": 1, "step_id": "test_step", "workflow_name": "test_workflow"}

        # Should treat missing variables as None/falsy
        result = self.template_service.process_template(template, context)

        assert result == "Not found"

    def test_whitespace_handling(self):
        """Test that whitespace in conditions is handled properly."""
        template = "[%   if   iteration_number   ==   1   %]Found[%   else   %]Not found[%   endif   %]"
        context = {"iteration_number": 1, "step_id": "test_step", "workflow_name": "test_workflow"}

        result = self.template_service.process_template(template, context)

        assert result == "Found"

    def test_empty_context(self):
        """Test template processing with empty context."""
        template = "[% if iteration_number == 1 %]First[% else %]Other[% endif %]"
        context = {}

        result = self.template_service.process_template(template, context)

        assert result == "Other"

    def test_template_with_no_conditions(self):
        """Test template with no conditions returns unchanged."""
        template = "Just a regular template with ${variables} and no conditions"
        context = {"iteration_number": 1, "step_id": "test_step", "workflow_name": "test_workflow"}

        result = self.template_service.process_template(template, context)

        assert result == template


class TestTemplateProcessingError:
    """Test cases for TemplateProcessingError exception."""

    def test_template_processing_error_creation(self):
        """Test that TemplateProcessingError can be created with message and context."""
        template = "[% invalid %]"
        context = {"iteration_number": 1}

        error = TemplateProcessingError("Test error", template, context)

        assert str(error) == "Test error"
        assert error.template == template
        assert error.context == context

    def test_template_processing_error_inheritance(self):
        """Test that TemplateProcessingError inherits from appropriate base class."""
        error = TemplateProcessingError("Test error", "", {})

        assert isinstance(error, Exception)