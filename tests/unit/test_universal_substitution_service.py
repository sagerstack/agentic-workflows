"""Tests for UniversalSubstitutionService."""

import pytest
from unittest.mock import Mock, MagicMock, patch
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any

from workflow_engine.domain.services.universal_substitution_service import UniversalSubstitutionService
from workflow_engine.domain.services.variable_substitution_service import VariableSubstitutionService
from workflow_engine.domain.models.step import Step, StepContext, StepOutput, AgentType, ContextFormat, OutputType
from workflow_engine.domain.models.execution_context import WorkflowExecutionContext
from workflow_engine.domain.exceptions import VariableSubstitutionError, ExecutionErrorContext


class TestModel(BaseModel):
    """Test model for universal substitution testing."""
    id: str
    name: str
    description: Optional[str] = None
    items: List[str] = []
    metadata: Dict[str, Any] = {}


class TestUniversalSubstitutionService:
    """Test cases for UniversalSubstitutionService."""

    def setup_method(self):
        """Set up test fixtures."""
        self.mock_var_service = Mock(spec=VariableSubstitutionService)
        self.service = UniversalSubstitutionService(self.mock_var_service)

        # Mock variable pattern for _contains_variables method
        self.mock_var_service.variable_pattern = Mock()
        self.mock_var_service.variable_pattern.search = Mock()
        self.mock_var_service.variable_pattern.findall = Mock(return_value=[])

    def test_initialization(self):
        """Test service initialization."""
        assert self.service._variable_service == self.mock_var_service
        assert self.service.logger is not None

    def test_substitute_simple_string_no_variables(self):
        """Test substitution of string without variables."""
        # Setup
        self.mock_var_service.variable_pattern.search.return_value = None

        # Execute
        result = self.service._substitute_string_value(
            "simple string", {"var": "value"}, None
        )

        # Assert
        assert result == "simple string"
        self.mock_var_service.substitute.assert_not_called()

    def test_substitute_simple_string_with_variables(self):
        """Test substitution of string with variables."""
        # Setup
        self.mock_var_service.variable_pattern.search.return_value = Mock()
        self.mock_var_service.substitute.return_value = "substituted value"

        # Execute
        result = self.service._substitute_string_value(
            "${var} string", {"var": "test"}, None
        )

        # Assert
        assert result == "substituted value"
        self.mock_var_service.substitute.assert_called_once_with("${var} string", {"var": "test"})

    def test_substitute_simple_string_with_execution_context(self):
        """Test substitution of string with execution context."""
        # Setup
        self.mock_var_service.variable_pattern.search.return_value = Mock()
        self.mock_var_service.substitute_with_execution_context.return_value = "context substituted"
        mock_context = Mock(spec=WorkflowExecutionContext)

        # Execute
        result = self.service._substitute_string_value(
            "${step.output}", {"var": "test"}, mock_context
        )

        # Assert
        assert result == "context substituted"
        self.mock_var_service.substitute_with_execution_context.assert_called_once_with(
            "${step.output}", {"var": "test"}, mock_context
        )

    def test_substitute_recursive_dict(self):
        """Test recursive substitution on dictionary."""
        # Setup
        self.mock_var_service.variable_pattern.search.side_effect = [
            Mock(),  # First string has variables
            None,    # Second string has no variables
        ]
        self.mock_var_service.substitute.return_value = "substituted"

        test_dict = {
            "key1": "${var1}",
            "key2": "no variables",
            "key3": 123
        }

        # Execute
        result = self.service._substitute_recursive(test_dict, {"var1": "value1"}, None)

        # Assert
        assert result == {
            "key1": "substituted",
            "key2": "no variables",
            "key3": 123
        }
        self.mock_var_service.substitute.assert_called_once_with("${var1}", {"var1": "value1"})

    def test_substitute_recursive_list(self):
        """Test recursive substitution on list."""
        # Setup
        self.mock_var_service.variable_pattern.search.side_effect = [Mock(), None]
        self.mock_var_service.substitute.return_value = "substituted"

        test_list = ["${var1}", "no variables", 123]

        # Execute
        result = self.service._substitute_recursive(test_list, {"var1": "value1"}, None)

        # Assert
        assert result == ["substituted", "no variables", 123]

    def test_substitute_recursive_nested_structure(self):
        """Test recursive substitution on nested data structure."""
        # Setup
        self.mock_var_service.variable_pattern.search.side_effect = [Mock(), Mock(), None]
        self.mock_var_service.substitute.side_effect = ["sub1", "sub2"]

        test_data = {
            "level1": {
                "level2": ["${var1}", "${var2}", "no vars"]
            },
            "primitives": [1, True, None]
        }

        # Execute
        result = self.service._substitute_recursive(test_data, {"var1": "v1", "var2": "v2"}, None)

        # Assert
        expected = {
            "level1": {
                "level2": ["sub1", "sub2", "no vars"]
            },
            "primitives": [1, True, None]
        }
        assert result == expected

    def test_substitute_step_fields_success(self):
        """Test successful step field substitution."""
        # Setup
        step = Step(
            id="test_step",
            name="Test Step ${var1}",
            prompt="Execute ${var2}",
            agent=AgentType.CLAUDE_CLI,
            model="opus",
            timeout=300,
            context=StepContext(
                format=ContextFormat.FILE,
                content="file1.md,${var3}.md"
            )
        )

        context = {"var1": "Name", "var2": "task", "var3": "dynamic"}

        # Mock variable pattern behavior
        self.mock_var_service.variable_pattern.search.side_effect = lambda x: Mock() if "${" in x else None
        self.mock_var_service.substitute.side_effect = lambda template, ctx: template.replace("${var1}", "Name").replace("${var2}", "task").replace("${var3}", "dynamic")

        # Execute
        result = self.service.substitute_step_fields(step, context, None)

        # Assert
        assert result.id == "test_step"  # ID should not change
        assert result.name == "Test Step Name"
        assert result.prompt == "Execute task"
        assert result.context.content == "file1.md,dynamic.md"
        assert result.model == "opus"  # Non-variable field unchanged
        assert result.timeout == 300   # Non-string field unchanged

    def test_substitute_step_fields_with_execution_context(self):
        """Test step field substitution with execution context."""
        # Setup
        step = Step(
            id="test_step",
            name="Test Step",
            prompt="Previous output: ${prev_step.output}",
            agent=AgentType.CLAUDE_CLI,
            model="opus"
        )

        context = {"var": "value"}
        mock_execution_context = Mock(spec=WorkflowExecutionContext)

        # Mock variable pattern behavior
        self.mock_var_service.variable_pattern.search.side_effect = lambda x: Mock() if "${" in x else None
        self.mock_var_service.substitute_with_execution_context.return_value = "Previous output: step result"

        # Execute
        result = self.service.substitute_step_fields(step, context, mock_execution_context)

        # Assert
        assert result.prompt == "Previous output: step result"
        self.mock_var_service.substitute_with_execution_context.assert_called()

    def test_substitute_step_fields_with_outputs_list(self):
        """Test step field substitution with outputs list containing variables."""
        # Setup
        step = Step(
            id="test_step",
            name="Test Step",
            prompt="Test prompt",
            agent=AgentType.CLAUDE_CLI,
            model="opus",
            outputs=[
                StepOutput(
                    type=OutputType.FILE,
                    pattern="${product_name}-*.md",
                    description="Output for ${product_name}"
                )
            ]
        )

        context = {"product_name": "myproduct"}

        # Mock variable pattern behavior
        self.mock_var_service.variable_pattern.search.side_effect = lambda x: Mock() if "${" in x else None
        self.mock_var_service.substitute.side_effect = lambda template, ctx: template.replace("${product_name}", "myproduct")

        # Execute
        result = self.service.substitute_step_fields(step, context, None)

        # Assert
        assert len(result.outputs) == 1
        assert result.outputs[0].pattern == "myproduct-*.md"
        assert result.outputs[0].description == "Output for myproduct"

    def test_substitute_step_fields_variable_substitution_error(self):
        """Test error handling during step field substitution."""
        # Setup
        step = Step(
            id="test_step",
            name="Test ${missing_var}",
            prompt="Test prompt",
            agent=AgentType.CLAUDE_CLI,
            model="opus"
        )

        context = {}

        # Mock variable pattern - only return True for strings with variables
        def mock_search(value):
            return Mock() if "${" in value else None

        self.mock_var_service.variable_pattern.search.side_effect = mock_search

        # Create proper error context
        error_context = ExecutionErrorContext(
            execution_id="test_exec",
            workflow_name="test_workflow"
        )

        # Only raise error for strings with variables
        def mock_substitute(template, ctx):
            if "${missing_var}" in template:
                raise VariableSubstitutionError(
                    message="Variable not found",
                    context=error_context,
                    template=template,
                    missing_variables=["missing_var"]
                )
            return template

        self.mock_var_service.substitute.side_effect = mock_substitute

        # Execute & Assert
        with pytest.raises(VariableSubstitutionError):
            self.service.substitute_step_fields(step, context, None)

    def test_substitute_step_fields_unexpected_error(self):
        """Test handling of unexpected errors during substitution."""
        # Setup
        step = Step(
            id="test_step",
            name="Test Step",
            prompt="Test ${var}",
            agent=AgentType.CLAUDE_CLI,
            model="opus"
        )

        context = {"var": "value"}

        # Mock variable pattern - only return True for strings with variables
        def mock_search(value):
            return Mock() if "${" in value else None

        self.mock_var_service.variable_pattern.search.side_effect = mock_search

        # Only raise error for strings with variables
        def mock_substitute(template, ctx):
            if "${var}" in template:
                raise RuntimeError("Unexpected error")
            return template

        self.mock_var_service.substitute.side_effect = mock_substitute

        # Execute & Assert
        with pytest.raises(VariableSubstitutionError) as exc_info:
            self.service.substitute_step_fields(step, context, None)

        assert "Universal substitution failed for step test_step" in str(exc_info.value)

    def test_contains_variables_true(self):
        """Test _contains_variables returns True for strings with variables."""
        # Setup
        self.mock_var_service.variable_pattern.search.return_value = Mock()

        # Execute & Assert
        assert self.service._contains_variables("${var}") is True

    def test_contains_variables_false(self):
        """Test _contains_variables returns False for strings without variables."""
        # Setup
        self.mock_var_service.variable_pattern.search.return_value = None

        # Execute & Assert
        assert self.service._contains_variables("no variables") is False

    def test_substitute_context_content_csv(self):
        """Test substitution of CSV context content."""
        # Setup
        content = "file1.md, ${product_name}/file2.md, ${pob_reference}"
        context = {"product_name": "myproduct", "pob_reference": "docs/pob.md"}

        # Mock variable pattern behavior
        self.mock_var_service.variable_pattern.search.side_effect = lambda x: Mock() if "${" in x else None

        def mock_substitute(template, ctx):
            return template.replace("${product_name}", "myproduct").replace("${pob_reference}", "docs/pob.md")

        self.mock_var_service.substitute.side_effect = mock_substitute

        # Execute
        result = self.service.substitute_context_content(content, context, None)

        # Assert
        assert result == "file1.md,myproduct/file2.md,docs/pob.md"

    def test_substitute_context_content_single_file(self):
        """Test substitution of single file context content."""
        # Setup
        content = "${pob_reference}"
        context = {"pob_reference": "docs/pob.md"}

        # Mock variable pattern behavior
        self.mock_var_service.variable_pattern.search.return_value = Mock()
        self.mock_var_service.substitute.return_value = "docs/pob.md"

        # Execute
        result = self.service.substitute_context_content(content, context, None)

        # Assert
        assert result == "docs/pob.md"

    def test_substitute_context_content_no_variables(self):
        """Test context content with no variables."""
        # Setup
        content = "file1.md,file2.md"
        context = {"var": "value"}

        # Mock variable pattern behavior
        self.mock_var_service.variable_pattern.search.return_value = None

        # Execute
        result = self.service.substitute_context_content(content, context, None)

        # Assert
        assert result == "file1.md,file2.md"
        self.mock_var_service.substitute.assert_not_called()

    def test_get_substitution_summary(self):
        """Test generation of substitution summary."""
        # Setup - create two steps with differences
        original_step = Step(
            id="test_step",
            name="Original ${var1}",
            prompt="Original prompt with ${var2}",
            agent=AgentType.CLAUDE_CLI,
            model="opus"
        )

        substituted_step = Step(
            id="test_step",
            name="Original Value1",
            prompt="Original prompt with Value2",
            agent=AgentType.CLAUDE_CLI,
            model="opus"
        )

        # Mock variable pattern behavior for summary
        self.mock_var_service.variable_pattern.findall.return_value = ["var1", "var2"]
        self.mock_var_service.variable_pattern.search.side_effect = lambda x: Mock() if "${" in x else None

        # Execute
        summary = self.service.get_substitution_summary(original_step, substituted_step)

        # Assert
        assert summary["step_id"] == "test_step"
        assert len(summary["substitutions_made"]) == 2  # name and prompt changed
        assert summary["fields_processed"] >= 2
        assert "variables_found" in summary

    def test_non_string_fields_preserved(self):
        """Test that non-string fields are preserved without modification."""
        # Setup
        step = Step(
            id="test_step",
            name="Test Step",
            prompt="Test prompt",
            agent=AgentType.CLAUDE_CLI,
            model="opus",
            timeout=600,  # Integer field
            outputs=[    # List field
                StepOutput.raw_text(required=True)
            ]
        )

        context = {"var": "value"}

        # Mock no variables found
        self.mock_var_service.variable_pattern.search.return_value = None

        # Execute
        result = self.service.substitute_step_fields(step, context, None)

        # Assert
        assert result.timeout == 600
        assert len(result.outputs) == 1
        assert result.outputs[0].required is True
        assert result.agent == AgentType.CLAUDE_CLI

    def test_empty_string_handling(self):
        """Test handling of empty and None string values."""
        # Setup - Mock no variables found for empty strings
        self.mock_var_service.variable_pattern.search.return_value = None

        test_cases = [
            ("", ""),
            ("  ", "  ")  # Whitespace-only
        ]

        for input_val, expected in test_cases:
            # Execute
            result = self.service._substitute_string_value(input_val, {"var": "value"}, None)

            # Assert
            assert result == expected

        # Test None handling separately since it has different type handling
        result = self.service._substitute_string_value(None, {"var": "value"}, None)
        assert result is None

    def test_step_context_substitution(self):
        """Test substitution within StepContext objects."""
        # Setup
        step = Step(
            id="test_step",
            name="Test Step",
            prompt="Test prompt",
            agent=AgentType.CLAUDE_CLI,
            model="opus",
            context=StepContext(
                format=ContextFormat.TEXT,
                content="Instructions for ${product_name}: ${instructions}"
            )
        )

        context = {"product_name": "myproduct", "instructions": "follow guidelines"}

        # Mock variable pattern behavior
        self.mock_var_service.variable_pattern.search.side_effect = lambda x: Mock() if "${" in x else None

        def mock_substitute(template, ctx):
            result = template
            for key, value in ctx.items():
                result = result.replace(f"${{{key}}}", value)
            return result

        self.mock_var_service.substitute.side_effect = mock_substitute

        # Execute
        result = self.service.substitute_step_fields(step, context, None)

        # Assert
        assert result.context.content == "Instructions for myproduct: follow guidelines"
        assert result.context.format == ContextFormat.TEXT  # Enum preserved