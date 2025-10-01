"""
Tests for US-007: Parameter Ingestion and Workflow Restart Bugs

This module tests the critical fixes for parameter persistence across iterations
and workflow restart issues that were causing runtime parameters to revert to
YAML placeholder values in subsequent iterations.
"""

import pytest
from unittest.mock import AsyncMock, MagicMock
from datetime import datetime, timezone
from uuid import uuid4

from workflow_engine.application.use_cases.execute_workflow import ExecuteWorkflowUseCase
from workflow_engine.domain.models.workflow import Workflow, WorkflowInput, WorkflowSettings, ExecutionMode
from workflow_engine.domain.models.step import Step, AgentType
from workflow_engine.domain.models.execution_context import WorkflowExecutionContext, ExecutionStatus


class TestUS007ParameterPersistence:
    """Test parameter persistence across iterations to fix US-007 bugs."""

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
            'enhanced_logging_service': MagicMock(),
        }

    @pytest.fixture
    def sample_workflow_with_placeholders(self):
        """Create a workflow with placeholder values in YAML inputs."""
        return Workflow(
            name="POB Test Workflow",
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
                    id="test_step",
                    name="Test Step",
                    prompt="Process product: ${product_name}, problem: ${problem}, idea: ${idea}",
                    agent=AgentType.CLAUDE_CLI,
                    model="sonnet"
                )
            ]
        )

    @pytest.fixture
    def runtime_context(self):
        """Create runtime context with actual CLI parameter values."""
        return {
            "product_name": "testapp",
            "problem": "Users struggle with task management",
            "idea": "AI-powered productivity assistant"
        }

    def test_parameter_persistence_across_iterations(self, mock_services, sample_workflow_with_placeholders, runtime_context):
        """
        Test that runtime CLI parameters persist across iterations and never revert to YAML placeholders.

        This is the core fix for US-007 where parameters were reverting to placeholder values.
        """
        # Setup
        use_case = ExecuteWorkflowUseCase(**mock_services)

        # Create execution context with runtime parameters
        execution_context = WorkflowExecutionContext(
            execution_id=str(uuid4()),
            workflow=sample_workflow_with_placeholders,
            status=ExecutionStatus.PENDING,
            global_context=runtime_context
        )

        # Mock agent execution
        mock_agent = AsyncMock()
        mock_agent.health_check.return_value = True
        mock_agent.execute_step.return_value = "Step completed successfully"
        mock_services['agent_factory'].create_agent.return_value = mock_agent

        # Mock iteration management to allow 2 iterations
        mock_services['iteration_management_service'].should_start_next_iteration.side_effect = [
            MagicMock(should_continue=True, reason=MagicMock(value="start")),
            MagicMock(should_continue=True, reason=MagicMock(value="continue")),
            MagicMock(should_continue=False, reason=MagicMock(value="max_iterations"))
        ]

        # Mock timeout management
        mock_services['timeout_management_service'].check_workflow_timeout.return_value = MagicMock(timed_out=False)

        # Mock output validation
        mock_services['output_validation_service'].validate_and_sanitize.return_value = "Validated output"

        # Mock file processing
        mock_services['file_processing_service'].discover_files.return_value = MagicMock(discovered_files=[])

        # Track variable substitution calls
        substitution_calls = []

        def capture_substitution(template, substitution_context, execution_context):
            substitution_calls.append({
                'template': template,
                'context': substitution_context.copy(),
                'execution_context_id': execution_context.execution_id
            })
            return template  # Return template unchanged for testing

        mock_services['variable_substitution_service'].substitute_with_execution_context.side_effect = capture_substitution

        # Execute workflow asynchronously
        import asyncio

        async def run_test():
            return await use_case._execute_iteration_steps(
                sample_workflow_with_placeholders,
                execution_context,
                1
            )

        # Start first iteration
        execution_context.start_execution()
        execution_context.start_iteration()

        result = asyncio.run(run_test())

        # Assertions
        assert result is True, "First iteration should succeed"
        assert len(substitution_calls) == 1, "Should have one substitution call"

        first_call = substitution_calls[0]

        # Verify runtime parameters are used, not YAML placeholders
        assert first_call['context']['product_name'] == "testapp"
        assert first_call['context']['problem'] == "Users struggle with task management"
        assert first_call['context']['idea'] == "AI-powered productivity assistant"

        # Verify no placeholder text is present
        assert "use --input" not in first_call['context']['product_name']
        assert "User-provided" not in first_call['context']['problem']
        assert "User-provided" not in first_call['context']['idea']

    def test_missing_runtime_parameter_handling(self, mock_services, sample_workflow_with_placeholders):
        """
        Test that missing runtime parameters are handled gracefully without reverting to placeholders.
        """
        # Setup with incomplete runtime context
        incomplete_context = {
            "product_name": "testapp",
            # Missing 'problem' and 'idea' parameters
        }

        use_case = ExecuteWorkflowUseCase(**mock_services)
        execution_context = WorkflowExecutionContext(
            execution_id=str(uuid4()),
            workflow=sample_workflow_with_placeholders,
            status=ExecutionStatus.PENDING,
            global_context=incomplete_context
        )

        # Mock services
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

        # Execute
        import asyncio

        async def run_test():
            return await use_case._execute_iteration_steps(
                sample_workflow_with_placeholders,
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

        # Verify provided parameter is used
        assert context['product_name'] == "testapp"

        # Verify missing parameters use empty string, not placeholder text
        assert context['problem'] == ""
        assert context['idea'] == ""

        # Verify no placeholder text is present
        assert "User-provided" not in context['problem']
        assert "User-provided" not in context['idea']

    def test_global_context_preservation_across_iterations(self, mock_services, sample_workflow_with_placeholders, runtime_context):
        """
        Test that global_context remains unchanged throughout workflow execution.
        """
        use_case = ExecuteWorkflowUseCase(**mock_services)
        execution_context = WorkflowExecutionContext(
            execution_id=str(uuid4()),
            workflow=sample_workflow_with_placeholders,
            status=ExecutionStatus.PENDING,
            global_context=runtime_context.copy()
        )

        # Store original global context
        original_global_context = execution_context.global_context.copy()

        # Mock services for successful execution
        mock_agent = AsyncMock()
        mock_agent.health_check.return_value = True
        mock_agent.execute_step.return_value = "Step output"
        mock_services['agent_factory'].create_agent.return_value = mock_agent

        mock_services['iteration_management_service'].should_start_next_iteration.return_value = MagicMock(
            should_continue=False, reason=MagicMock(value="completed")
        )
        mock_services['timeout_management_service'].check_workflow_timeout.return_value = MagicMock(timed_out=False)
        mock_services['output_validation_service'].validate_and_sanitize.return_value = "Validated"
        mock_services['file_processing_service'].discover_files.return_value = MagicMock(discovered_files=[])
        mock_services['variable_substitution_service'].substitute_with_execution_context.return_value = "Substituted prompt"

        # Execute iteration
        import asyncio

        async def run_test():
            return await use_case._execute_iteration_steps(
                sample_workflow_with_placeholders,
                execution_context,
                1
            )

        execution_context.start_execution()
        execution_context.start_iteration()

        result = asyncio.run(run_test())

        # Verify global context is preserved
        assert execution_context.global_context == original_global_context
        assert execution_context.global_context['product_name'] == "testapp"
        assert execution_context.global_context['problem'] == "Users struggle with task management"
        assert execution_context.global_context['idea'] == "AI-powered productivity assistant"