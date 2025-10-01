"""
Test suite for Variable Pattern Bug Fix

Tests the critical bug where variable substitution service expects ${variable} format
but workflow templates use {variable} format (without $), causing variables to not be substituted.

Following TDD: RED (failing test) -> GREEN (fix) -> REFACTOR (improve)
"""

import pytest
from workflow_engine.domain.services.variable_substitution_service import VariableSubstitutionService
from workflow_engine.domain.exceptions import VariableSubstitutionError


class TestVariablePatternBugFix:
    """Test variable pattern matching for both ${variable} and {variable} formats"""

    def setup_method(self):
        """Set up the variable substitution service for testing"""
        self.service = VariableSubstitutionService(debug=True)

    def test_variable_substitution_with_dollar_prefix_works(self):
        """
        Verify that the current ${variable} format works correctly
        """
        template = "Problem: ${problem}, Idea: ${idea}"
        context = {
            "problem": "Test Problem",
            "idea": "Test Idea"
        }

        result = self.service.substitute(template, context)
        assert result == "Problem: Test Problem, Idea: Test Idea"

    def test_variable_substitution_without_dollar_prefix_now_works(self):
        """
        FIXED: Variables without $ prefix are now substituted correctly

        This test confirms that the bug has been fixed and the {variable} format
        (commonly used in templates) is now recognized by the variable substitution service.

        Fixed behavior: Variables are substituted regardless of $ prefix
        """
        template = "Problem: {problem}, Idea: {idea}"
        context = {
            "problem": "Test Problem",
            "idea": "Test Idea"
        }

        # FIXED: This now correctly substitutes variables without $ prefix
        result = self.service.substitute(template, context)

        # After fix: Variables ARE substituted
        assert result == "Problem: Test Problem, Idea: Test Idea"

    def test_variable_substitution_should_support_both_formats(self):
        """
        EXPECTED BEHAVIOR: Variable substitution should work with both formats

        This test shows what we want to achieve - support for both ${variable} and {variable}
        """
        # Test ${variable} format (should already work)
        template_with_dollar = "Problem: ${problem}, Idea: ${idea}"
        context = {
            "problem": "Test Problem",
            "idea": "Test Idea"
        }

        result_dollar = self.service.substitute(template_with_dollar, context)
        assert result_dollar == "Problem: Test Problem, Idea: Test Idea"

        # Test {variable} format (currently broken, should work after fix)
        template_without_dollar = "Problem: {problem}, Idea: {idea}"

        # This will FAIL until we fix the regex pattern
        result_no_dollar = self.service.substitute(template_without_dollar, context)

        # After fix, both should produce the same result
        assert result_no_dollar == "Problem: Test Problem, Idea: Test Idea"

    def test_mixed_variable_formats_should_work(self):
        """
        Test that mixed variable formats work in the same template
        """
        template = "Problem: {problem}, Idea: ${idea}, Solution: {solution}"
        context = {
            "problem": "Mixed Problem",
            "idea": "Mixed Idea",
            "solution": "Mixed Solution"
        }

        result = self.service.substitute(template, context)
        assert result == "Problem: Mixed Problem, Idea: Mixed Idea, Solution: Mixed Solution"

    def test_step_output_variables_without_dollar_prefix(self):
        """
        Test that step output variables work without $ prefix
        """
        template = "Previous result: {step1.output}, Current input: {problem}"
        context = {
            "step1.output": "Previous output content",
            "problem": "Current problem"
        }

        result = self.service.substitute(template, context)
        assert result == "Previous result: Previous output content, Current input: Current problem"

    def test_real_world_workflow_template_example(self):
        """
        Test with a real-world example from the user's logs
        """
        template = 'ideate --problem="{problem}" --idea="{idea}" --target-segments="{target_segments}" --known-competitors="{known_competitors}" --capabilities="{capabilities}"'
        context = {
            "problem": "Small businesses struggle with manual processes",
            "idea": "AI-powered workflow automation",
            "target_segments": "SME, startups",
            "known_competitors": "Zapier, Monday.com",
            "capabilities": "Process automation, AI integration"
        }

        result = self.service.substitute(template, context)
        expected = 'ideate --problem="Small businesses struggle with manual processes" --idea="AI-powered workflow automation" --target-segments="SME, startups" --known-competitors="Zapier, Monday.com" --capabilities="Process automation, AI integration"'

        assert result == expected

    def test_environment_variables_without_dollar_prefix(self):
        """
        Test that environment variables work without $ prefix
        """
        import os

        # Set a test environment variable
        os.environ["TEST_ENV_VAR"] = "test_value"

        template = "Environment: {TEST_ENV_VAR}, Problem: {problem}"
        context = {
            "problem": "Test problem"
        }

        try:
            result = self.service.substitute(template, context)
            assert result == "Environment: test_value, Problem: Test problem"
        finally:
            # Clean up
            del os.environ["TEST_ENV_VAR"]

    def test_variable_with_default_values_without_dollar_prefix(self):
        """
        Test that default values work without $ prefix
        """
        template = "Problem: {problem:Default Problem}, Idea: {missing_var:Default Idea}"
        context = {
            "problem": "Actual Problem"
            # missing_var is not provided, should use default
        }

        result = self.service.substitute(template, context)
        assert result == "Problem: Actual Problem, Idea: Default Idea"