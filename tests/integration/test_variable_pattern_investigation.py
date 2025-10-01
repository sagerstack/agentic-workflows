"""
Variable Pattern Investigation Test

This test investigates the specific default value handling behavior to understand
why ${cursor_storyteller.output:$} resolves to "" instead of "$".
"""

import pytest
from workflow_engine.domain.services.variable_substitution_service import VariableSubstitutionService
from workflow_engine.domain.models.execution_context import WorkflowExecutionContext
from workflow_engine.domain.models.workflow import Workflow, WorkflowSettings, ExecutionMode, DurationType
from workflow_engine.domain.models.step import Step


class TestVariablePatternInvestigation:
    """Investigate variable pattern behavior and default value handling."""

    @pytest.fixture
    def substitution_service(self):
        return VariableSubstitutionService(debug=True, correlation_id="pattern-investigation")

    @pytest.fixture
    def mock_workflow(self):
        settings = WorkflowSettings(
            execution_mode=ExecutionMode.LOOP,
            max_iterations=2,
            max_duration=10,
            max_duration_type=DurationType.MINUTES
        )

        step = Step(
            id="test_step",
            name="Test Step",
            agent="test_agent",
            model="test_model",
            prompt="Test prompt"
        )

        return Workflow(
            name="test-workflow",
            description="Test workflow",
            steps=[step],
            settings=settings,
            inputs=[]
        )

    @pytest.fixture
    def empty_execution_context(self, mock_workflow):
        context = WorkflowExecutionContext(workflow=mock_workflow)
        context.start_execution()
        context.start_iteration()
        return context

    def test_default_value_patterns(self, substitution_service):
        """Test various default value patterns."""
        print("\n=== Testing Default Value Patterns ===")

        # Test basic default value syntax
        test_cases = [
            ("${missing_var:default}", {}, "default"),
            ("${missing_var:$}", {}, "$"),
            ("${missing_var:}", {}, ""),
            ("${existing_var:default}", {"existing_var": "actual"}, "actual"),
        ]

        for template, context, expected in test_cases:
            result = substitution_service.substitute(template, context)
            print(f"Template: {template}")
            print(f"Context: {context}")
            print(f"Expected: '{expected}'")
            print(f"Actual: '{result}'")
            print(f"Match: {result == expected}")
            print("---")
            assert result == expected, f"Failed for template '{template}': expected '{expected}', got '{result}'"

    def test_step_output_patterns(self, substitution_service, empty_execution_context):
        """Test step output patterns with different contexts."""
        print("\n=== Testing Step Output Patterns ===")

        test_cases = [
            # Pattern, context, execution_context, expected
            ("${cursor_storyteller.output}", {}, ""),
            ("${cursor_storyteller.output:$}", {}, "$"),
            ("${cursor_storyteller.output:default}", {}, "default"),
            ("${cursor_storyteller.output}", {"cursor_storyteller.output": "story"}, "story"),
            ("${cursor_storyteller.output:$}", {"cursor_storyteller.output": "story"}, "story"),
        ]

        for template, context, expected in test_cases:
            result = substitution_service.substitute_with_execution_context(
                template, context, empty_execution_context
            )
            print(f"Template: {template}")
            print(f"Context: {context}")
            print(f"Expected: '{expected}'")
            print(f"Actual: '{result}'")
            print(f"Match: {result == expected}")
            print("---")
            # Note: This might fail - we're investigating the current behavior

    def test_step_output_resolution_priority(self, substitution_service, empty_execution_context):
        """Test the priority order for step output resolution."""
        print("\n=== Testing Step Output Resolution Priority ===")

        # When step output is missing, what should happen?
        template = "${cursor_storyteller.output:$}"
        context = {}  # No step output in context

        result = substitution_service.substitute_with_execution_context(
            template, context, empty_execution_context
        )

        print(f"Template: {template}")
        print(f"Context: {context}")
        print(f"Result: '{result}'")

        # According to the production logs, this should resolve to "$"
        # Let's see what actually happens

    def test_variable_pattern_regex(self, substitution_service):
        """Test the regex patterns used by the service."""
        print("\n=== Testing Regex Patterns ===")

        # Test the variable pattern
        pattern = substitution_service.variable_pattern
        print(f"Variable pattern: {pattern.pattern}")

        test_strings = [
            "${cursor_storyteller.output:$}",
            "${cursor_storyteller.output}",
            "${variable_name}",
            "{old_pattern}",  # Should not match new pattern
        ]

        for test_string in test_strings:
            matches = pattern.findall(test_string)
            print(f"String: {test_string}")
            print(f"Matches: {matches}")
            print("---")

        # Test default pattern
        default_pattern = substitution_service.default_pattern
        print(f"Default pattern: {default_pattern.pattern}")

        default_tests = [
            "cursor_storyteller.output:$",
            "variable_name:default_value",
            "cursor_storyteller.output",  # Should not match
        ]

        for test_string in default_tests:
            match = default_pattern.match(test_string)
            if match:
                print(f"String: {test_string}")
                print(f"Base var: {match.group(1)}")
                print(f"Default: {match.group(2)}")
            else:
                print(f"String: {test_string} - No match")
            print("---")

    def test_step_output_pattern_matching(self, substitution_service):
        """Test step output pattern matching."""
        print("\n=== Testing Step Output Pattern Matching ===")

        step_pattern = substitution_service.step_output_pattern
        print(f"Step output pattern: {step_pattern.pattern}")

        test_cases = [
            "cursor_storyteller.output",
            "claude_storyteller.output",
            "step_id.output",
            "cursor_storyteller.input",  # Should not match
            "cursor_storyteller",  # Should not match
        ]

        for test_case in test_cases:
            match = step_pattern.match(test_case)
            if match:
                print(f"'{test_case}' matches - step_id: {match.group(1)}")
            else:
                print(f"'{test_case}' does not match")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])