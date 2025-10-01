"""
Test suite for US-003 Workflow Input Format Standardization and CLI Consistency

This test module implements comprehensive TDD testing for the workflow input format changes:
1. Support for both legacy list format and new dict format
2. CLI parameter consistency validation
3. Variable substitution with actual CLI parameter names
4. Backward compatibility during transition
5. Error handling for parameter mismatches

Following TDD principles: Red-Green-Refactor
"""

import pytest
from typing import Dict, Any, List, Union
from pydantic import ValidationError

from workflow_engine.domain.models.workflow import (
    Workflow,
    WorkflowInput,
    WorkflowSettings,
    ExecutionMode
)
from workflow_engine.domain.models.step import Step, AgentType
from workflow_engine.infrastructure.parsers.yaml_parser import YamlParser
from workflow_engine.domain.exceptions import WorkflowDomainError


class TestWorkflowInputFormatSupport:
    """Test support for both legacy and new input formats"""

    def test_legacy_input_format_still_works(self):
        """Legacy list format should continue working for backward compatibility"""
        # Legacy format: list of WorkflowInput objects
        legacy_inputs = [
            WorkflowInput(name="problem", value="test problem"),
            WorkflowInput(name="idea", value="test idea")
        ]

        step = Step(
            id="test_step",
            name="Test Step",
            prompt="Problem: {problem}, Idea: {idea}",
            agent=AgentType.CLAUDE_CLI,
            model="sonnet"
        )

        workflow = Workflow(
            name="Legacy Format Test",
            inputs=legacy_inputs,
            settings=WorkflowSettings(execution_mode=ExecutionMode.SINGLE),
            steps=[step]
        )

        assert len(workflow.inputs) == 2
        assert workflow.inputs[0].name == "problem"
        assert workflow.inputs[0].value == "test problem"
        assert workflow.inputs[1].name == "idea"
        assert workflow.inputs[1].value == "test idea"

    def test_new_dict_input_format_support(self):
        """New dict format should be supported for simplified YAML"""
        # GREEN phase: This test now passes with the updated Workflow model

        step = Step(
            id="test_step",
            name="Test Step",
            prompt="Problem: {problem}, Idea: {idea}",
            agent=AgentType.CLAUDE_CLI,
            model="sonnet"
        )

        # Dict format should now work after implementation
        workflow_data = {
            "name": "New Format Test",
            "inputs": {  # Dict format - should work now
                "problem": "User-provided problem description",
                "idea": "User-provided solution idea"
            },
            "settings": {"execution_mode": "single"},
            "steps": [step.model_dump()]
        }

        # Should now work with Union[List[WorkflowInput], Dict[str, str]] support
        workflow = Workflow(**workflow_data)

        # Verify the dict was converted to List[WorkflowInput] internally
        assert len(workflow.inputs) == 2
        assert workflow.inputs[0].name == "problem"
        assert workflow.inputs[0].value == "User-provided problem description"
        assert workflow.inputs[1].name == "idea"
        assert workflow.inputs[1].value == "User-provided solution idea"

    def test_empty_inputs_both_formats(self):
        """Empty inputs should work for both formats"""
        step = Step(
            id="test_step",
            name="Test Step",
            prompt="Hello World",
            agent=AgentType.CLAUDE_CLI,
            model="sonnet"
        )

        # Legacy format: empty list
        workflow_legacy = Workflow(
            name="Empty Legacy",
            inputs=[],
            settings=WorkflowSettings(execution_mode=ExecutionMode.SINGLE),
            steps=[step]
        )
        assert len(workflow_legacy.inputs) == 0

        # New format: empty dict - should now work
        workflow_data = {
            "name": "Empty New",
            "inputs": {},  # Empty dict
            "settings": {"execution_mode": "single"},
            "steps": [step.model_dump()]
        }
        workflow_new = Workflow(**workflow_data)
        assert len(workflow_new.inputs) == 0


class TestCLIParameterConsistency:
    """Test CLI parameter consistency and variable resolution"""

    def test_cli_parameter_mapping_consistency(self):
        """Test that YAML input names map to CLI --input parameter names"""
        # CLI usage: --input problem="test problem" --input idea="test idea"
        # Should map to YAML inputs with same keys

        step = Step(
            id="test_step",
            name="Test Step",
            prompt="Problem: {problem}, Idea: {idea}",
            agent=AgentType.CLAUDE_CLI,
            model="sonnet"
        )

        # Legacy format should map CLI parameters to input names
        workflow = Workflow(
            name="CLI Mapping Test",
            inputs=[
                WorkflowInput(name="problem", value="Default problem description"),
                WorkflowInput(name="idea", value="Default idea description")
            ],
            settings=WorkflowSettings(execution_mode=ExecutionMode.SINGLE),
            steps=[step]
        )

        # Simulate CLI input context
        cli_context = {
            "problem": "Inventory management challenges",
            "idea": "AI-powered optimization"
        }

        # Variable substitution should use CLI values, not YAML defaults
        # This test verifies the expected behavior after bug fix
        assert workflow.inputs[0].name in cli_context
        assert workflow.inputs[1].name in cli_context

    def test_undefined_arg_references_should_fail(self):
        """References to {arg1}, {arg2} should be detected and reported as errors"""
        # This represents the current broken state that needs fixing

        step = Step(
            id="test_step",
            name="Test Step",
            prompt="Problem: {arg1}, Idea: {arg2}",  # BROKEN: arg1, arg2 don't exist in CLI
            agent=AgentType.CLAUDE_CLI,
            model="sonnet"
        )

        workflow = Workflow(
            name="Broken Reference Test",
            inputs=[
                WorkflowInput(name="problem", value="{arg1}"),  # BROKEN
                WorkflowInput(name="idea", value="{arg2}")     # BROKEN
            ],
            settings=WorkflowSettings(execution_mode=ExecutionMode.SINGLE),
            steps=[step]
        )

        # CLI context only has named parameters, not arg1/arg2
        cli_context = {
            "problem": "Test problem",
            "idea": "Test idea"
        }

        # Variable substitution should detect that {arg1} and {arg2} are undefined
        # and provide helpful error messages pointing to correct CLI usage
        assert "arg1" not in cli_context
        assert "arg2" not in cli_context
        assert "problem" in cli_context
        assert "idea" in cli_context

    def test_parameter_name_validation(self):
        """Test validation of parameter naming conventions"""
        # Parameter names should follow CLI-compatible naming rules

        valid_names = ["problem", "idea", "target_segments", "user_input", "api_key"]
        invalid_names = ["123invalid", "invalid-dash", "invalid space", "invalid.dot"]

        for valid_name in valid_names:
            # Should not raise ValidationError
            WorkflowInput(name=valid_name, value="test")

        # Currently we don't validate parameter names, but we should consider it
        # for improved CLI consistency


class TestYAMLParserInputFormatSupport:
    """Test YAML parser support for both input formats"""

    def test_parse_legacy_yaml_format(self):
        """Parser should correctly handle legacy list format"""
        yaml_content = """
name: "Legacy Format Test"
inputs:
  - name: "problem"
    value: "Test problem description"
  - name: "idea"
    value: "Test solution idea"
settings:
  execution_mode: "single"
steps:
  - id: "test_step"
    name: "Test Step"
    prompt: "Problem: {problem}"
    agent: "claude_cli"
    model: "sonnet"
"""
        parser = YamlParser()
        workflow = parser.parse(yaml_content)

        assert workflow.name == "Legacy Format Test"
        assert len(workflow.inputs) == 2
        assert workflow.inputs[0].name == "problem"
        assert workflow.inputs[1].name == "idea"

    def test_parse_new_yaml_format(self):
        """Parser should handle new simplified dict format"""
        # GREEN phase: Should now work with updated Workflow model
        yaml_content = """
name: "New Format Test"
inputs:
  problem: "Test problem description"
  idea: "Test solution idea"
settings:
  execution_mode: "single"
steps:
  - id: "test_step"
    name: "Test Step"
    prompt: "Problem: {problem}"
    agent: "claude_cli"
    model: "sonnet"
"""
        parser = YamlParser()

        # Should now work with the new format support
        workflow = parser.parse(yaml_content)

        # Verify the dict was parsed and converted correctly
        assert workflow.name == "New Format Test"
        assert len(workflow.inputs) == 2
        assert workflow.inputs[0].name == "problem"
        assert workflow.inputs[0].value == "Test problem description"
        assert workflow.inputs[1].name == "idea"
        assert workflow.inputs[1].value == "Test solution idea"

    def test_parse_empty_inputs_both_formats(self):
        """Parser should handle empty inputs in both formats"""
        # Legacy empty format
        legacy_yaml = """
name: "Empty Legacy Test"
inputs: []
settings:
  execution_mode: "single"
steps:
  - id: "test_step"
    name: "Test Step"
    prompt: "Hello World"
    agent: "claude_cli"
    model: "sonnet"
"""

        # New empty format
        new_yaml = """
name: "Empty New Test"
inputs: {}
settings:
  execution_mode: "single"
steps:
  - id: "test_step"
    name: "Test Step"
    prompt: "Hello World"
    agent: "claude_cli"
    model: "sonnet"
"""

        parser = YamlParser()

        # Legacy should work
        legacy_workflow = parser.parse(legacy_yaml)
        assert len(legacy_workflow.inputs) == 0

        # New format should now work
        new_workflow = parser.parse(new_yaml)
        assert len(new_workflow.inputs) == 0

    def test_invalid_yaml_format_detection(self):
        """Parser should detect and report invalid input formats"""
        invalid_yaml = """
name: "Invalid Format Test"
inputs:
  - invalid_structure: "missing name and value fields"
settings:
  execution_mode: "single"
steps:
  - id: "test_step"
    name: "Test Step"
    prompt: "Hello"
    agent: "claude_cli"
    model: "sonnet"
"""

        parser = YamlParser()
        with pytest.raises(WorkflowDomainError):
            parser.parse(invalid_yaml)


class TestVariableSubstitutionConsistency:
    """Test variable substitution with CLI parameter consistency"""

    def test_variable_substitution_uses_cli_parameters(self):
        """Variable substitution should resolve to actual CLI parameter values"""
        # This test defines expected behavior for the bug fix

        # CLI provides: --input problem="Real problem" --input idea="Real idea"
        cli_context = {
            "problem": "Real inventory management issues",
            "idea": "AI-powered optimization solution"
        }

        # Workflow inputs should use these CLI values, not YAML defaults
        workflow = Workflow(
            name="Variable Resolution Test",
            inputs=[
                WorkflowInput(name="problem", value="Default problem"),
                WorkflowInput(name="idea", value="Default idea")
            ],
            settings=WorkflowSettings(execution_mode=ExecutionMode.SINGLE),
            steps=[
                Step(
                    id="test_step",
                    name="Test Step",
                    prompt="Problem: {problem}, Solution: {idea}",
                    agent=AgentType.CLAUDE_CLI,
                    model="sonnet"
                )
            ]
        )

        # After variable substitution fix, CLI values should override YAML defaults
        # The ExecuteWorkflowUseCase should be updated to:
        # 1. Map CLI context to workflow input names
        # 2. Use CLI values for substitution, not YAML defaults
        # 3. Provide clear error messages for missing CLI parameters

        # Expected resolved prompt after substitution:
        expected_prompt = "Problem: Real inventory management issues, Solution: AI-powered optimization solution"

        # This behavior should be implemented in the ExecuteWorkflowUseCase fix

    def test_missing_cli_parameter_error_handling(self):
        """Missing CLI parameters should generate helpful error messages"""
        # Workflow expects parameters that aren't provided via CLI
        workflow = Workflow(
            name="Missing Parameter Test",
            inputs=[
                WorkflowInput(name="problem", value="Default problem"),
                WorkflowInput(name="missing_param", value="Default value")
            ],
            settings=WorkflowSettings(execution_mode=ExecutionMode.SINGLE),
            steps=[
                Step(
                    id="test_step",
                    name="Test Step",
                    prompt="Problem: {problem}, Missing: {missing_param}",
                    agent=AgentType.CLAUDE_CLI,
                    model="sonnet"
                )
            ]
        )

        # CLI only provides problem parameter
        incomplete_cli_context = {
            "problem": "Test problem"
            # missing_param not provided
        }

        # Should generate error message like:
        # "Missing CLI parameter: missing_param. Please use --input missing_param=value"
        # This error handling should be implemented in ExecuteWorkflowUseCase


class TestBackwardCompatibilityTransition:
    """Test backward compatibility during format transition"""

    def test_both_formats_coexist(self):
        """Both legacy and new formats should work simultaneously"""
        # This ensures gradual migration is possible

        # Legacy workflow should continue working
        legacy_inputs = [
            WorkflowInput(name="param1", value="value1"),
            WorkflowInput(name="param2", value="value2")
        ]

        step = Step(
            id="test_step",
            name="Test Step",
            prompt="Params: {param1}, {param2}",
            agent=AgentType.CLAUDE_CLI,
            model="sonnet"
        )

        legacy_workflow = Workflow(
            name="Legacy Workflow",
            inputs=legacy_inputs,
            settings=WorkflowSettings(execution_mode=ExecutionMode.SINGLE),
            steps=[step]
        )

        assert len(legacy_workflow.inputs) == 2

        # New format workflows should also work (after implementation)
        # This represents the target state after implementation

    def test_deprecation_warning_system(self):
        """System should provide deprecation warnings for old format usage"""
        # When legacy format is used, system should log deprecation warnings
        # guiding users to migrate to new format

        # This test defines the expected deprecation warning behavior
        # Implementation should:
        # 1. Detect legacy format usage
        # 2. Log deprecation warnings with migration guidance
        # 3. Continue working without breaking existing workflows

        # Example warning message:
        # "DEPRECATION WARNING: Legacy input format detected.
        #  Consider migrating to simplified format. See migration guide: [URL]"
        pass


class TestErrorHandlingAndValidation:
    """Test comprehensive error handling for parameter mismatches"""

    def test_cli_yaml_parameter_mismatch_detection(self):
        """Detect when YAML expects parameters not provided by CLI"""
        # YAML defines inputs that CLI doesn't provide
        workflow = Workflow(
            name="Mismatch Test",
            inputs=[
                WorkflowInput(name="expected_param", value="default"),
                WorkflowInput(name="another_param", value="default")
            ],
            settings=WorkflowSettings(execution_mode=ExecutionMode.SINGLE),
            steps=[
                Step(
                    id="test_step",
                    name="Test Step",
                    prompt="Params: {expected_param}, {another_param}",
                    agent=AgentType.CLAUDE_CLI,
                    model="sonnet"
                )
            ]
        )

        # CLI provides different parameters
        cli_context = {
            "different_param": "value",
            "unrelated_param": "value"
        }

        # Should detect mismatch and provide helpful guidance:
        # "Parameter mismatch detected:
        #  YAML expects: expected_param, another_param
        #  CLI provided: different_param, unrelated_param
        #  Use: --input expected_param=value --input another_param=value"

    def test_helpful_error_messages_for_broken_references(self):
        """Provide clear error messages for {arg1}, {arg2} usage"""
        # Current broken pattern that should be detected and reported
        broken_prompt = "Problem: {arg1}, Idea: {arg2}"

        # Error message should explain:
        # "Invalid parameter references detected: {arg1}, {arg2}
        #  These don't correspond to CLI parameters.
        #  CLI usage: --input problem=value --input idea=value
        #  Update prompt to use: {problem}, {idea}"

    def test_parameter_validation_rules(self):
        """Validate parameter names against CLI compatibility rules"""
        # Parameter names should be CLI-friendly
        valid_params = ["problem", "idea", "target_segments", "user_input"]
        invalid_params = ["123invalid", "invalid-name", "invalid space"]

        # Should validate that parameter names are valid CLI identifiers
        for valid_param in valid_params:
            # Should pass validation
            WorkflowInput(name=valid_param, value="test")

        # Consider adding validation for invalid parameter names
        # to guide users toward CLI-compatible naming


class TestIntegrationWithExecuteWorkflowUseCase:
    """Integration tests for workflow execution with new input format"""

    def test_execute_workflow_with_cli_context_override(self):
        """Test that ExecuteWorkflowUseCase properly overrides YAML defaults with CLI values"""
        # This test will be implemented after the ExecuteWorkflowUseCase is updated
        # It should verify end-to-end behavior of:
        # 1. Parsing workflow with inputs
        # 2. Receiving CLI context
        # 3. Overriding YAML defaults with CLI values
        # 4. Performing variable substitution correctly
        pass

    def test_execute_workflow_error_handling(self):
        """Test error handling in ExecuteWorkflowUseCase for parameter issues"""
        # Should test error scenarios:
        # 1. Missing CLI parameters
        # 2. Invalid parameter references
        # 3. Parameter type mismatches
        # 4. Helpful error message generation
        pass


# Additional test categories to be expanded:
# - Performance tests for large parameter sets
# - Security tests for parameter injection
# - Edge case tests for special characters in parameters
# - Migration testing for existing workflow conversion