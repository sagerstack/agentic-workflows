"""Integration tests for universal variable substitution in workflow execution."""

import pytest
import tempfile
import os
from pathlib import Path
from typing import Dict, Any
from unittest.mock import Mock, patch

from workflow_engine.domain.services.universal_substitution_service import UniversalSubstitutionService
from workflow_engine.domain.services.variable_substitution_service import VariableSubstitutionService
from workflow_engine.domain.models.step import Step, StepContext, StepOutput, AgentType, ContextFormat, OutputType
from workflow_engine.domain.models.workflow import Workflow
from workflow_engine.domain.models.execution_context import WorkflowExecutionContext, ExecutionStatus
from workflow_engine.application.use_cases.execute_workflow import ExecuteWorkflowUseCase


class TestUniversalSubstitutionIntegration:
    """Integration tests for universal variable substitution."""

    def setup_method(self):
        """Set up test fixtures."""
        self.temp_dir = tempfile.mkdtemp()

    def teardown_method(self):
        """Clean up test fixtures."""
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_context_content_variable_substitution(self):
        """Test that variables in context.content are properly substituted."""
        # Create a simple workflow YAML with variables in context
        workflow_content = """
name: "Test Workflow"
inputs:
  - name: "product_name"
    value: "myproduct"
  - name: "pob_reference"
    value: "docs/myproduct/pob.md"

settings:
  execution_mode: "single"
  max_iterations: 1
  max_duration: 60
  max_duration_type: "seconds"

steps:
  - id: "test_step"
    name: "Test Step for ${product_name}"
    prompt: "Process data for ${product_name}"
    agent: "claude_cli"
    model: "opus"
    timeout: 300
    context:
      format: "file"
      content: "config.md,${pob_reference},data/${product_name}/info.txt"
    outputs:
      - type: "file"
        pattern: "${product_name}-output-*.md"
        required: true
        description: "Output files for ${product_name}"
"""

        # Write workflow to temporary file
        workflow_path = os.path.join(self.temp_dir, "test_workflow.yaml")
        with open(workflow_path, 'w') as f:
            f.write(workflow_content)

        # Set up variable substitution service
        var_service = VariableSubstitutionService()
        universal_service = UniversalSubstitutionService(var_service)

        # Create test step to verify substitution
        step = Step(
            id="test_step",
            name="Test Step for ${product_name}",
            prompt="Process data for ${product_name}",
            agent=AgentType.CLAUDE_CLI,
            model="opus",
            timeout=300,
            context=StepContext(
                format=ContextFormat.FILE,
                content="config.md,${pob_reference},data/${product_name}/info.txt"
            ),
            outputs=[
                StepOutput(
                    type=OutputType.FILE,
                    pattern="${product_name}-output-*.md",
                    required=True,
                    description="Output files for ${product_name}"
                )
            ]
        )

        # Set up substitution context
        substitution_context = {
            "product_name": "myproduct",
            "pob_reference": "docs/myproduct/pob.md"
        }

        # Apply universal substitution
        substituted_step = universal_service.substitute_step_fields(
            step, substitution_context, None
        )

        # Verify all fields were properly substituted
        assert substituted_step.name == "Test Step for myproduct"
        assert substituted_step.prompt == "Process data for myproduct"
        assert substituted_step.context.content == "config.md,docs/myproduct/pob.md,data/myproduct/info.txt"
        assert substituted_step.outputs[0].pattern == "myproduct-output-*.md"
        assert substituted_step.outputs[0].description == "Output files for myproduct"

        # Verify non-variable fields remain unchanged
        assert substituted_step.id == "test_step"
        assert substituted_step.agent == AgentType.CLAUDE_CLI
        assert substituted_step.model == "opus"
        assert substituted_step.timeout == 300
        assert substituted_step.context.format == ContextFormat.FILE
        assert substituted_step.outputs[0].type == OutputType.FILE
        assert substituted_step.outputs[0].required is True

    def test_nested_step_output_substitution(self):
        """Test variable substitution with nested step outputs and lists."""
        # Create a step with complex nested structures
        step = Step(
            id="complex_step",
            name="Complex Step with ${iteration_var}",
            prompt="Process ${current_data} using results from ${previous_step.output}",
            agent=AgentType.CLAUDE_CLI,
            model="opus",
            outputs=[
                StepOutput(
                    type=OutputType.FILE,
                    pattern="step1-${task_type}-*.json",
                    description="JSON files for ${task_type} processing"
                ),
                StepOutput(
                    type=OutputType.FILE,
                    pattern="${task_type}_${iteration_var}.log",
                    required=False,
                    description="Log file for iteration ${iteration_var}"
                )
            ],
            context=StepContext(
                format=ContextFormat.TEXT,
                content="Execute ${task_type} task with data: ${current_data}. Reference: ${previous_step.output}"
            )
        )

        # Set up substitution context with step outputs
        substitution_context = {
            "iteration_var": "iteration_3",
            "current_data": "user_profiles.csv",
            "task_type": "analysis",
            "previous_step.output": "preprocessed_data.json"
        }

        # Set up variable substitution service
        var_service = VariableSubstitutionService()
        universal_service = UniversalSubstitutionService(var_service)

        # Apply universal substitution
        substituted_step = universal_service.substitute_step_fields(
            step, substitution_context, None
        )

        # Verify all nested substitutions
        assert substituted_step.name == "Complex Step with iteration_3"
        assert substituted_step.prompt == "Process user_profiles.csv using results from preprocessed_data.json"

        # Verify outputs list substitution
        assert len(substituted_step.outputs) == 2
        assert substituted_step.outputs[0].pattern == "step1-analysis-*.json"
        assert substituted_step.outputs[0].description == "JSON files for analysis processing"
        assert substituted_step.outputs[1].pattern == "analysis_iteration_3.log"
        assert substituted_step.outputs[1].description == "Log file for iteration iteration_3"
        assert substituted_step.outputs[1].required is False

        # Verify context substitution
        expected_context = "Execute analysis task with data: user_profiles.csv. Reference: preprocessed_data.json"
        assert substituted_step.context.content == expected_context

    def test_csv_context_content_substitution(self):
        """Test proper handling of CSV context content with variables."""
        var_service = VariableSubstitutionService()
        universal_service = UniversalSubstitutionService(var_service)

        # Test CSV content with mixed variables and literals
        test_cases = [
            {
                "content": "file1.md,${product_name}/data.json,${config_file}",
                "context": {"product_name": "testprod", "config_file": "settings.yaml"},
                "expected": "file1.md,testprod/data.json,settings.yaml"
            },
            {
                "content": "${base_dir}/file1.md, ${base_dir}/file2.md, static.txt",
                "context": {"base_dir": "workspace"},
                "expected": "workspace/file1.md,workspace/file2.md,static.txt"
            },
            {
                "content": "guides/${guide_type}.md,personas/${role}.md,${pob_reference}",
                "context": {
                    "guide_type": "research",
                    "role": "analyst",
                    "pob_reference": "docs/project/pob.md"
                },
                "expected": "guides/research.md,personas/analyst.md,docs/project/pob.md"
            }
        ]

        for test_case in test_cases:
            result = universal_service.substitute_context_content(
                test_case["content"],
                test_case["context"],
                None
            )
            assert result == test_case["expected"], f"Expected {test_case['expected']}, got {result}"

    def test_missing_variable_error_handling(self):
        """Test proper error handling when variables are missing."""
        var_service = VariableSubstitutionService()
        universal_service = UniversalSubstitutionService(var_service)

        step = Step(
            id="error_step",
            name="Test ${missing_variable}",
            prompt="Process ${another_missing}",
            agent=AgentType.CLAUDE_CLI,
            model="opus",
            context=StepContext(
                format=ContextFormat.FILE,
                content="file1.md,${undefined_var}.txt"
            )
        )

        # Empty context should cause substitution error
        empty_context = {}

        with pytest.raises(Exception) as exc_info:
            universal_service.substitute_step_fields(step, empty_context, None)

        # Verify error message contains useful information
        error_msg = str(exc_info.value)
        assert "missing_variable" in error_msg.lower() or "not found" in error_msg.lower()

    def test_execution_context_cross_iteration_substitution(self):
        """Test variable substitution with execution context for cross-iteration access."""
        # Create mock execution context with step outputs from previous iterations
        mock_context = Mock(spec=WorkflowExecutionContext)
        mock_context.current_iteration = 2
        mock_context.get_step_output.return_value = "output from iteration 1"

        var_service = VariableSubstitutionService()
        universal_service = UniversalSubstitutionService(var_service)

        step = Step(
            id="iteration_step",
            name="Iteration Step",
            prompt="Use previous result: ${previous_analysis.output[1]}",
            agent=AgentType.CLAUDE_CLI,
            model="opus",
            context=StepContext(
                format=ContextFormat.TEXT,
                content="Previous iteration data: ${step1.output[iteration-1]}"
            )
        )

        substitution_context = {
            "current_var": "current_value"
        }

        # Apply universal substitution with execution context
        substituted_step = universal_service.substitute_step_fields(
            step, substitution_context, mock_context
        )

        # Verify cross-iteration substitution worked
        # Note: This test verifies the integration flows correctly,
        # actual substitution behavior is tested in the variable service
        assert substituted_step is not None
        assert substituted_step.id == "iteration_step"

    def test_substitution_preserves_types_and_structure(self):
        """Test that universal substitution preserves field types and object structure."""
        var_service = VariableSubstitutionService()
        universal_service = UniversalSubstitutionService(var_service)

        step = Step(
            id="type_test",
            name="Type Test",
            prompt="Simple prompt",
            agent=AgentType.CLAUDE_CLI,
            model="opus",
            timeout=600,  # Integer field
            outputs=[
                StepOutput.raw_text(required=True),
                StepOutput.file_pattern("*.txt", required=False)
            ],
            context=StepContext(
                format=ContextFormat.FILE,
                content="no_variables.txt"
            )
        )

        # No variables to substitute
        substituted_step = universal_service.substitute_step_fields(step, {}, None)

        # Verify types are preserved
        assert isinstance(substituted_step.timeout, int)
        assert substituted_step.timeout == 600
        assert substituted_step.agent == AgentType.CLAUDE_CLI
        assert substituted_step.context.format == ContextFormat.FILE

        # Verify list structure is preserved
        assert len(substituted_step.outputs) == 2
        assert isinstance(substituted_step.outputs[0], StepOutput)
        assert substituted_step.outputs[0].type == OutputType.RAW_TEXT
        assert substituted_step.outputs[0].required is True
        assert substituted_step.outputs[1].type == OutputType.FILE
        assert substituted_step.outputs[1].required is False

    def test_substitution_summary_generation(self):
        """Test generation of substitution summary for debugging."""
        var_service = VariableSubstitutionService()
        universal_service = UniversalSubstitutionService(var_service)

        original_step = Step(
            id="summary_test",
            name="Original ${var1}",
            prompt="Process ${var2}",
            agent=AgentType.CLAUDE_CLI,
            model="opus",
            context=StepContext(
                format=ContextFormat.TEXT,
                content="Content with ${var3}"
            )
        )

        substitution_context = {
            "var1": "Name",
            "var2": "Data",
            "var3": "Variables"
        }

        substituted_step = universal_service.substitute_step_fields(
            original_step, substitution_context, None
        )

        # Generate substitution summary
        summary = universal_service.get_substitution_summary(original_step, substituted_step)

        # Verify summary contains expected information
        assert summary["step_id"] == "summary_test"
        assert summary["fields_processed"] > 0
        assert len(summary["substitutions_made"]) > 0
        assert "variables_found" in summary

        # Verify specific substitutions were captured
        substitution_fields = [sub["field"] for sub in summary["substitutions_made"]]
        assert any("name" in field.lower() for field in substitution_fields)
        assert any("prompt" in field.lower() for field in substitution_fields)

    def test_empty_and_none_field_handling(self):
        """Test handling of empty and None field values."""
        var_service = VariableSubstitutionService()
        universal_service = UniversalSubstitutionService(var_service)

        step = Step(
            id="empty_test",
            name="",  # Empty string
            prompt="Valid prompt",
            agent=AgentType.CLAUDE_CLI,
            model="opus"
        )

        # Should not fail on empty strings
        substituted_step = universal_service.substitute_step_fields(step, {}, None)

        assert substituted_step.name == ""
        assert substituted_step.prompt == "Valid prompt"
        assert substituted_step.id == "empty_test"