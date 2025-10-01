"""
Unit tests to validate the text extraction bug fix for cross-iteration variable substitution.

This module tests the specific bug where raw ValidationResult objects were being passed
to cross-iteration variable substitution instead of extracted text content.
"""

import pytest
from datetime import datetime, timezone
from typing import Dict, Any
from unittest.mock import Mock, patch, MagicMock

from workflow_engine.application.use_cases.execute_workflow import ExecuteWorkflowUseCase
from workflow_engine.domain.models.execution_context import (
    WorkflowExecutionContext,
    IterationResult,
    StepExecutionResult,
    ExecutionStatus
)
from workflow_engine.domain.models.workflow import Workflow, WorkflowSettings, ExecutionMode, DurationType, WorkflowInput
from workflow_engine.domain.models.step import Step
from workflow_engine.domain.services.variable_substitution_service import VariableSubstitutionService


class MockValidationResult:
    """Mock ValidationResult object to simulate the corrupted data structure."""

    def __init__(self, is_valid: bool = True, validated_output: str = "", sanitized_output: str = ""):
        self.is_valid = is_valid
        self.validated_output = validated_output
        self.sanitized_output = sanitized_output

    def __str__(self):
        return f"ValidationResult(is_valid={self.is_valid}, validated_output='{self.validated_output}', sanitized_output='{self.sanitized_output}')"


class TestTextExtractionBugFix:
    """Tests that validate the text extraction bug fix for cross-iteration variable substitution."""

    @pytest.fixture
    def mock_dependencies(self):
        """Create mocked dependencies for ExecuteWorkflowUseCase."""
        return {
            'workflow_parser': Mock(),
            'agent_factory': Mock(),
            'file_system': Mock(),
            'variable_substitution_service': Mock(spec=VariableSubstitutionService),
            'iteration_management_service': Mock(),
            'output_validation_service': Mock(),
            'file_processing_service': Mock(),
            'metrics_service': Mock(),
            'timeout_management_service': Mock(),
            'conversation_markdown_service': Mock(),
        }

    @pytest.fixture
    def simple_workflow(self):
        """Create a simple workflow for testing."""
        settings = WorkflowSettings(
            execution_mode=ExecutionMode.LOOP,
            max_iterations=2,
            max_duration=10,
            max_duration_type=DurationType.MINUTES
        )

        step1 = Step(
            id="cursor_step",
            name="Cursor Step",
            agent="cursor_cli",
            model="auto",
            prompt='Write a story about space exploration'
        )

        step2 = Step(
            id="claude_step",
            name="Claude Step",
            agent="claude_cli",
            model="sonnet",
            prompt='Previous Cursor contribution: "${cursor_step.output}"'
        )

        return Workflow(
            name="test-text-extraction",
            description="Test text extraction across iterations",
            steps=[step1, step2],
            settings=settings,
            inputs=[]
        )

    def test_raw_validation_result_corruption_demonstrated(self, simple_workflow):
        """Test that demonstrates the bug: raw ValidationResult objects corrupt variable substitution."""
        context = WorkflowExecutionContext(workflow=simple_workflow)
        context.start_execution()

        # Simulate iteration 1 completion with ValidationResult output structure
        context.start_iteration()

        # This is what actually happens: ValidationResult objects are stored after output validation
        validation_result_output = MockValidationResult(
            is_valid=True,
            validated_output='The ship\'s AI, ARIA, suddenly chimed in with an urgent alert: "Captain, I\'m detecting a massive energy signature."',
            sanitized_output='Some sanitized version...'
        )

        iteration_1_results = [
            StepExecutionResult(
                step_id="cursor_step",
                status=ExecutionStatus.COMPLETED,
                output=validation_result_output,  # This is the ValidationResult output after validation
                started_at=datetime.now(timezone.utc),
                completed_at=datetime.now(timezone.utc)
            ),
            StepExecutionResult(
                step_id="claude_step",
                status=ExecutionStatus.COMPLETED,
                output="Claude's response from iteration 1",
                started_at=datetime.now(timezone.utc),
                completed_at=datetime.now(timezone.utc)
            )
        ]
        context.complete_iteration(iteration_1_results)

        # Start iteration 2
        context.start_iteration()

        # Build substitution context using the BUGGY logic (before fix)
        substitution_context = {}

        # Add step outputs from all completed iterations (BUGGY VERSION)
        all_completed_step_outputs = {}
        for iteration_result in context.iteration_results:
            if iteration_result.status == ExecutionStatus.COMPLETED:
                iteration_outputs = context.get_all_step_outputs(iteration=iteration_result.iteration_number)
                all_completed_step_outputs.update(iteration_outputs)

        # SIMULATE THE OLD BUGGY BEHAVIOR: Raw ValidationResult objects being passed directly without text extraction
        for step_id, output in all_completed_step_outputs.items():
            # OLD BUG: substitution_context[f"{step_id}.output"] = output  # ← BUG: Raw object instead of text
            # NEW FIX: actual_text = extract_text_from_agent_output(output); substitution_context[f"{step_id}.output"] = actual_text

            # For this test, we simulate what WOULD happen with the old buggy code
            raw_object_as_string = str(output)  # This is what would be passed to variable substitution
            substitution_context[f"{step_id}.output"] = raw_object_as_string

        print(f"DEBUG: Simulated buggy substitution context: {substitution_context}")

        # This demonstrates what the bug would produce: corrupted string representation
        cursor_output = substitution_context["cursor_step.output"]
        print(f"DEBUG: Corrupted output that would be received: {cursor_output}")

        # The bug manifests as this complex object dump string being passed to Claude
        assert isinstance(cursor_output, str)
        assert "ValidationResult" in cursor_output
        assert "is_valid=True" in cursor_output
        assert "validated_output=" in cursor_output  # Object representation instead of clean text

        # The output is NOT clean text - it's corrupted object representation
        clean_text = 'The ship\'s AI, ARIA, suddenly chimed in with an urgent alert: "Captain, I\'m detecting a massive energy signature."'
        assert cursor_output != clean_text
        # The corrupted string representation contains the text but wrapped in object structure
        assert clean_text in cursor_output  # The text is buried in the object representation

        # Verify that this corruption would prevent proper story continuation
        # In a real scenario, Claude would receive something like:
        # "{'success': True, 'output': <ValidationResult object at 0x...>}"
        # instead of the actual story text

    def test_text_extraction_method_works_correctly(self, mock_dependencies):
        """Test that the _extract_text_from_agent_output method correctly extracts text."""
        use_case = ExecuteWorkflowUseCase(**mock_dependencies)

        # Test cases for different output structures
        test_cases = [
            # Simple string
            ("Simple string", "Simple string"),

            # Direct ValidationResult object (most common after output validation)
            (MockValidationResult(
                validated_output='Direct ValidationResult text',
                sanitized_output='Sanitized version'
            ), "Direct ValidationResult text"),

            # Direct ValidationResult object with None validated_output
            (MockValidationResult(
                validated_output=None,
                sanitized_output='Sanitized fallback text'
            ), "Sanitized fallback text"),

            # Dictionary with ValidationResult-like object
            ({
                'success': True,
                'output': MockValidationResult(
                    validated_output='Clean extracted text',
                    sanitized_output='Sanitized version'
                )
            }, "Clean extracted text"),

            # Dictionary with string output
            ({'success': True, 'output': 'Direct string output'}, "Direct string output"),

            # Complex nested structure
            ({
                'success': True,
                'output': MockValidationResult(
                    validated_output='The ship\'s AI, ARIA, suddenly chimed in with an urgent alert: "Captain, I\'m detecting a massive energy signature."',
                    sanitized_output='Some other version'
                )
            }, 'The ship\'s AI, ARIA, suddenly chimed in with an urgent alert: "Captain, I\'m detecting a massive energy signature."'),
        ]

        for input_output, expected_text in test_cases:
            extracted = use_case._extract_text_from_agent_output(input_output)
            print(f"DEBUG: Input: {input_output}")
            print(f"DEBUG: Extracted: {extracted}")
            print(f"DEBUG: Expected: {expected_text}")
            assert extracted == expected_text, f"Failed to extract text from {input_output}"

    def test_cross_iteration_text_extraction_fix(self, simple_workflow):
        """Test that the fix properly extracts text for cross-iteration variable substitution."""
        context = WorkflowExecutionContext(workflow=simple_workflow)
        context.start_execution()

        # Simulate iteration 1 with ValidationResult output (what actually happens after output validation)
        context.start_iteration()

        validation_result_output = MockValidationResult(
            is_valid=True,
            validated_output='The ship\'s AI, ARIA, suddenly chimed in with an urgent alert: "Captain, I\'m detecting a massive energy signature emanating from that structure—it\'s reading at levels that would require the power output of an entire star." Elena\'s heart raced as she realized the implications, but before she could respond, the mysterious object began transmitting a complex mathematical sequence directly to their communication array. "It\'s trying to communicate," Dr. Chen exclaimed, his fingers flying across the console as he attempted to decode the transmission, "but this isn\'t any language I\'ve ever seen—it\'s like it\'s speaking in pure mathematics."',
            sanitized_output='Sanitized version...'
        )

        iteration_1_results = [
            StepExecutionResult(
                step_id="cursor_step",
                status=ExecutionStatus.COMPLETED,
                output=validation_result_output,
                started_at=datetime.now(timezone.utc),
                completed_at=datetime.now(timezone.utc)
            ),
            StepExecutionResult(
                step_id="claude_step",
                status=ExecutionStatus.COMPLETED,
                output="Claude's response from iteration 1",
                started_at=datetime.now(timezone.utc),
                completed_at=datetime.now(timezone.utc)
            )
        ]
        context.complete_iteration(iteration_1_results)

        # Start iteration 2
        context.start_iteration()

        # Build substitution context using the FIXED logic
        substitution_context = {}

        # Add step outputs from all completed iterations
        all_completed_step_outputs = {}
        for iteration_result in context.iteration_results:
            if iteration_result.status == ExecutionStatus.COMPLETED:
                iteration_outputs = context.get_all_step_outputs(iteration=iteration_result.iteration_number)
                all_completed_step_outputs.update(iteration_outputs)

        # THE FIX: Extract text from previous iteration outputs before adding to context
        from workflow_engine.application.use_cases.execute_workflow import ExecuteWorkflowUseCase
        mock_deps = {
            'workflow_parser': Mock(),
            'agent_factory': Mock(),
            'file_system': Mock(),
            'variable_substitution_service': Mock(),
            'iteration_management_service': Mock(),
            'output_validation_service': Mock(),
            'file_processing_service': Mock(),
            'metrics_service': Mock(),
            'timeout_management_service': Mock(),
            'conversation_markdown_service': Mock(),
        }
        temp_use_case = ExecuteWorkflowUseCase(**mock_deps)

        for step_id, output in all_completed_step_outputs.items():
            actual_text = temp_use_case._extract_text_from_agent_output(output)  # ← FIX: extract text first
            substitution_context[f"{step_id}.output"] = actual_text

        print(f"DEBUG: Fixed substitution context: {substitution_context}")

        # Now we should get clean text
        cursor_output = substitution_context["cursor_step.output"]

        print(f"DEBUG: Clean extracted text: {cursor_output}")

        # Verify we got the clean text, not the corrupted object dump
        expected_clean_text = 'The ship\'s AI, ARIA, suddenly chimed in with an urgent alert: "Captain, I\'m detecting a massive energy signature emanating from that structure—it\'s reading at levels that would require the power output of an entire star." Elena\'s heart raced as she realized the implications, but before she could respond, the mysterious object began transmitting a complex mathematical sequence directly to their communication array. "It\'s trying to communicate," Dr. Chen exclaimed, his fingers flying across the console as he attempted to decode the transmission, "but this isn\'t any language I\'ve ever seen—it\'s like it\'s speaking in pure mathematics."'

        assert cursor_output == expected_clean_text

        # Verify it's NOT the corrupted object representation
        assert "ValidationResult" not in cursor_output
        assert "is_valid=True" not in cursor_output
        assert "sanitized_output" not in cursor_output

        # Verify it IS the actual story content
        assert "Captain, I'm detecting a massive energy signature" in cursor_output
        assert "pure mathematics" in cursor_output

    def test_integration_with_variable_substitution(self, simple_workflow):
        """Test that the fix integrates properly with variable substitution service."""
        context = WorkflowExecutionContext(workflow=simple_workflow)
        context.start_execution()

        # Complete iteration 1 with ValidationResult output
        context.start_iteration()

        story_text = 'The ship\'s AI, ARIA, suddenly chimed in with an urgent alert: "Captain, I\'m detecting a massive energy signature."'
        validation_result_output = MockValidationResult(
            validated_output=story_text,
            sanitized_output='Sanitized...'
        )

        iteration_1_results = [
            StepExecutionResult(
                step_id="cursor_step",
                status=ExecutionStatus.COMPLETED,
                output=validation_result_output,
                started_at=datetime.now(timezone.utc),
                completed_at=datetime.now(timezone.utc)
            ),
            StepExecutionResult(
                step_id="claude_step",
                status=ExecutionStatus.COMPLETED,
                output="Claude's response from iteration 1",
                started_at=datetime.now(timezone.utc),
                completed_at=datetime.now(timezone.utc)
            )
        ]
        context.complete_iteration(iteration_1_results)

        # Start iteration 2
        context.start_iteration()

        # Test variable substitution with the fixed context
        substitution_service = VariableSubstitutionService(debug=True)

        # Build the fixed substitution context
        substitution_context = {}
        all_completed_step_outputs = {}
        for iteration_result in context.iteration_results:
            if iteration_result.status == ExecutionStatus.COMPLETED:
                iteration_outputs = context.get_all_step_outputs(iteration=iteration_result.iteration_number)
                all_completed_step_outputs.update(iteration_outputs)

        # Apply the fix
        from workflow_engine.application.use_cases.execute_workflow import ExecuteWorkflowUseCase
        mock_deps = {
            'workflow_parser': Mock(),
            'agent_factory': Mock(),
            'file_system': Mock(),
            'variable_substitution_service': Mock(),
            'iteration_management_service': Mock(),
            'output_validation_service': Mock(),
            'file_processing_service': Mock(),
            'metrics_service': Mock(),
            'timeout_management_service': Mock(),
            'conversation_markdown_service': Mock(),
        }
        temp_use_case = ExecuteWorkflowUseCase(**mock_deps)

        for step_id, output in all_completed_step_outputs.items():
            actual_text = temp_use_case._extract_text_from_agent_output(output)
            substitution_context[f"{step_id}.output"] = actual_text

        # Test variable substitution with Claude's prompt
        claude_step = simple_workflow.steps[1]  # claude_step
        resolved_prompt = substitution_service.substitute_with_execution_context(
            claude_step.prompt, substitution_context, context
        )

        print(f"DEBUG: Original prompt: {claude_step.prompt}")
        print(f"DEBUG: Resolved prompt: {resolved_prompt}")

        # Should contain the clean story text, not corrupted object data
        assert story_text in resolved_prompt
        assert "ValidationResult" not in resolved_prompt
        assert "is_valid=True" not in resolved_prompt

        # Should properly substitute the variable
        expected_resolved = f'Previous Cursor contribution: "{story_text}"'
        assert expected_resolved in resolved_prompt


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])