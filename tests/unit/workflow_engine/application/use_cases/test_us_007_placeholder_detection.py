"""
Tests for US-007 Placeholder Detection Feature

This module tests the intelligent placeholder detection that distinguishes
between actual YAML defaults and placeholder instructions, ensuring that
POB workflow placeholders like "User-provided problem description (use --input problem=value)"
are treated as placeholders rather than fallback defaults.
"""

import pytest
from unittest.mock import AsyncMock, MagicMock
from datetime import datetime, timezone
from uuid import uuid4

from workflow_engine.application.use_cases.execute_workflow import ExecuteWorkflowUseCase
from workflow_engine.domain.models.workflow import Workflow, WorkflowInput, WorkflowSettings, ExecutionMode
from workflow_engine.domain.models.step import Step, AgentType
from workflow_engine.domain.models.execution_context import WorkflowExecutionContext, ExecutionStatus


class TestUS007PlaceholderDetection:
    """Test intelligent placeholder detection for US-007 fix."""

    @pytest.fixture
    def mock_services(self):
        """Create mock services for testing."""
        return {
            'workflow_parser': MagicMock(),
            'agent_factory': MagicMock(),
            'file_system': MagicMock(),
            'variable_substitution_service': MagicMock(),
            'iteration_management_service': MagicMock(),
            'output_validation_service': MagicMock(),
            'file_processing_service': MagicMock(),
            'metrics_service': MagicMock(),
            'timeout_management_service': MagicMock(),
            'conversation_markdown_service': MagicMock(),
        }

    @pytest.fixture
    def pob_workflow_with_placeholders(self):
        """Create POB workflow with actual placeholder instructions."""
        return Workflow(
            name="POB Iterative Refinement Workflow",
            inputs=[
                WorkflowInput(
                    name="product_name",
                    value="Single-word product identifier (use --input product_name=value)"
                ),
                WorkflowInput(
                    name="problem",
                    value="User-provided problem description (use --input problem=value)"
                ),
                WorkflowInput(
                    name="idea",
                    value="User-provided solution idea (use --input idea=value)"
                )
            ],
            settings=WorkflowSettings(
                execution_mode=ExecutionMode.LOOP,
                max_iterations=2
            ),
            steps=[
                Step(
                    id="pob_generator",
                    name="POB Generator - IDEATE Command",
                    prompt='IDEATE: "${product_name}" - "${problem}" -> "${idea}"',
                    agent=AgentType.CLAUDE_CLI,
                    model="sonnet"
                )
            ]
        )

    @pytest.fixture
    def workflow_with_actual_defaults(self):
        """Create workflow with actual default values (not placeholders)."""
        return Workflow(
            name="Workflow with Real Defaults",
            inputs=[
                WorkflowInput(
                    name="environment",
                    value="development"  # Real default value
                ),
                WorkflowInput(
                    name="timeout",
                    value="300"  # Real default value
                ),
                WorkflowInput(
                    name="debug_mode",
                    value="false"  # Real default value
                )
            ],
            settings=WorkflowSettings(
                execution_mode=ExecutionMode.SINGLE,
                max_iterations=1
            ),
            steps=[
                Step(
                    id="config_step",
                    name="Configuration Step",
                    prompt='Environment: ${environment}, Timeout: ${timeout}, Debug: ${debug_mode}',
                    agent=AgentType.CLAUDE_CLI,
                    model="sonnet"
                )
            ]
        )

    def test_pob_placeholders_are_detected_and_emptied(self, mock_services, pob_workflow_with_placeholders):
        """
        Test that POB workflow placeholders are detected and substituted with empty strings.

        This is the core fix for US-007: placeholder instructions should not be used as values.
        """
        # Setup use case
        use_case = ExecuteWorkflowUseCase(**mock_services)

        # Create execution context with partial CLI parameters
        runtime_context = {
            "product_name": "testapp",
            # Missing 'problem' and 'idea' to test placeholder handling
        }

        execution_context = WorkflowExecutionContext(
            execution_id=str(uuid4()),
            workflow=pob_workflow_with_placeholders,
            status=ExecutionStatus.PENDING,
            global_context=runtime_context
        )

        # Mock services for successful execution
        mock_agent = AsyncMock()
        mock_agent.health_check.return_value = True
        mock_agent.execute_step.return_value = "Step completed"
        mock_services['agent_factory'].create_agent.return_value = mock_agent

        mock_services['iteration_management_service'].should_start_next_iteration.return_value = MagicMock(
            should_continue=False, reason=MagicMock(value="max_iterations")
        )
        mock_services['timeout_management_service'].check_workflow_timeout.return_value = MagicMock(timed_out=False)
        mock_services['output_validation_service'].validate_and_sanitize.return_value = "Validated output"
        mock_services['file_processing_service'].discover_files.return_value = MagicMock(discovered_files=[])

        # Capture substitution context
        substitution_calls = []

        def capture_substitution(template, substitution_context, execution_context):
            substitution_calls.append(substitution_context.copy())
            return template

        mock_services['variable_substitution_service'].substitute_with_execution_context.side_effect = capture_substitution

        # Execute iteration
        import asyncio

        async def run_test():
            return await use_case._execute_iteration_steps(
                pob_workflow_with_placeholders,
                execution_context,
                1
            )

        execution_context.start_execution()
        execution_context.start_iteration()

        result = asyncio.run(run_test())

        # Assertions
        assert result is True
        assert len(substitution_calls) == 1

        context = substitution_calls[0]

        # CLI parameter should be preserved
        assert context['product_name'] == "testapp"

        # Placeholders should be converted to empty strings, not used as values
        assert context['problem'] == ""
        assert context['idea'] == ""

        # Verify no placeholder instructions are present in the context
        assert "User-provided problem description" not in context['problem']
        assert "User-provided solution idea" not in context['idea']
        assert "use --input" not in context['problem']
        assert "use --input" not in context['idea']

    def test_actual_defaults_are_preserved_as_fallbacks(self, mock_services, workflow_with_actual_defaults):
        """
        Test that actual default values (not placeholders) are used as fallbacks when CLI parameters are missing.
        """
        # Setup use case
        use_case = ExecuteWorkflowUseCase(**mock_services)

        # Create execution context with partial CLI parameters
        runtime_context = {
            "environment": "production",  # Override default
            # Missing 'timeout' and 'debug_mode' to test fallback behavior
        }

        execution_context = WorkflowExecutionContext(
            execution_id=str(uuid4()),
            workflow=workflow_with_actual_defaults,
            status=ExecutionStatus.PENDING,
            global_context=runtime_context
        )

        # Mock services
        mock_agent = AsyncMock()
        mock_agent.health_check.return_value = True
        mock_agent.execute_step.return_value = "Step completed"
        mock_services['agent_factory'].create_agent.return_value = mock_agent

        mock_services['iteration_management_service'].should_start_next_iteration.return_value = MagicMock(
            should_continue=False, reason=MagicMock(value="completed")
        )
        mock_services['timeout_management_service'].check_workflow_timeout.return_value = MagicMock(timed_out=False)
        mock_services['output_validation_service'].validate_and_sanitize.return_value = "Validated"
        mock_services['file_processing_service'].discover_files.return_value = MagicMock(discovered_files=[])

        # Capture substitution context
        substitution_calls = []

        def capture_substitution(template, substitution_context, execution_context):
            substitution_calls.append(substitution_context.copy())
            return template

        mock_services['variable_substitution_service'].substitute_with_execution_context.side_effect = capture_substitution

        # Execute iteration
        import asyncio

        async def run_test():
            return await use_case._execute_iteration_steps(
                workflow_with_actual_defaults,
                execution_context,
                1
            )

        execution_context.start_execution()
        execution_context.start_iteration()

        result = asyncio.run(run_test())

        # Assertions
        assert result is True
        assert len(substitution_calls) == 1

        context = substitution_calls[0]

        # CLI parameter should override default
        assert context['environment'] == "production"

        # Missing CLI parameters should fallback to actual YAML defaults
        assert context['timeout'] == "300"
        assert context['debug_mode'] == "false"

    def test_placeholder_detection_patterns(self, mock_services):
        """
        Test the specific patterns used to detect placeholders vs actual defaults.
        """
        test_cases = [
            # Placeholder patterns (should result in empty string)
            ("User-provided problem description (use --input problem=value)", True),
            ("Single-word product identifier (use --input product_name=value)", True),
            ("use --input idea=value", True),
            ("{arg1}", True),
            ("{variable_name}", True),
            ("USER-PROVIDED value description", True),

            # Actual default patterns (should be preserved)
            ("development", False),
            ("300", False),
            ("false", False),
            ("default_value", False),
            ("some actual default", False),
            ("http://localhost:8080", False),
        ]

        workflow_inputs = []
        for i, (value, is_placeholder) in enumerate(test_cases):
            workflow_inputs.append(WorkflowInput(name=f"param_{i}", value=value))

        workflow = Workflow(
            name="Placeholder Detection Test",
            inputs=workflow_inputs,
            settings=WorkflowSettings(execution_mode=ExecutionMode.SINGLE, max_iterations=1),
            steps=[
                Step(
                    id="test_step",
                    name="Test Step",
                    prompt="Test prompt",
                    agent=AgentType.CLAUDE_CLI,
                    model="sonnet"
                )
            ]
        )

        use_case = ExecuteWorkflowUseCase(**mock_services)

        # Empty runtime context to test all fallback behaviors
        execution_context = WorkflowExecutionContext(
            execution_id=str(uuid4()),
            workflow=workflow,
            status=ExecutionStatus.PENDING,
            global_context={}
        )

        # Mock services
        mock_agent = AsyncMock()
        mock_agent.health_check.return_value = True
        mock_agent.execute_step.return_value = "Completed"
        mock_services['agent_factory'].create_agent.return_value = mock_agent

        mock_services['iteration_management_service'].should_start_next_iteration.return_value = MagicMock(
            should_continue=False, reason=MagicMock(value="completed")
        )
        mock_services['timeout_management_service'].check_workflow_timeout.return_value = MagicMock(timed_out=False)
        mock_services['output_validation_service'].validate_and_sanitize.return_value = "Validated"
        mock_services['file_processing_service'].discover_files.return_value = MagicMock(discovered_files=[])

        # Capture substitution context
        substitution_calls = []

        def capture_substitution(template, substitution_context, execution_context):
            substitution_calls.append(substitution_context.copy())
            return template

        mock_services['variable_substitution_service'].substitute_with_execution_context.side_effect = capture_substitution

        # Execute
        import asyncio

        async def run_test():
            return await use_case._execute_iteration_steps(workflow, execution_context, 1)

        execution_context.start_execution()
        execution_context.start_iteration()

        result = asyncio.run(run_test())

        # Verify behavior for each test case
        assert result is True
        assert len(substitution_calls) == 1

        context = substitution_calls[0]

        for i, (value, should_be_placeholder) in enumerate(test_cases):
            param_name = f"param_{i}"
            if should_be_placeholder:
                # Placeholder should result in empty string
                assert context[param_name] == "", f"Expected empty string for placeholder '{value}', got '{context[param_name]}'"
            else:
                # Actual default should be preserved
                assert context[param_name] == value, f"Expected default value '{value}' to be preserved, got '{context[param_name]}'"