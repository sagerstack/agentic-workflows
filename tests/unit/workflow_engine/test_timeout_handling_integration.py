"""Test timeout handling integration to reproduce and fix the POB workflow timeout issue."""

import asyncio
import pytest
from unittest.mock import Mock, AsyncMock, patch
from pathlib import Path
from datetime import datetime, timezone

from workflow_engine.application.use_cases.execute_workflow import ExecuteWorkflowUseCase
from workflow_engine.domain.models.execution_context import WorkflowExecutionContext, ExecutionStatus
from workflow_engine.domain.models.workflow import Workflow, WorkflowSettings, ExecutionMode, DurationType
from workflow_engine.domain.models.step import Step, AgentType
from workflow_engine.domain.exceptions import ExecutionTimeoutError, IterationTimeoutError
from workflow_engine.application.services import WorkflowParser, AgentFactory, FileSystem
from workflow_engine.domain.services.variable_substitution_service import VariableSubstitutionService
from workflow_engine.domain.services.iteration_management_service import IterationManagementService
from workflow_engine.domain.services.output_validation_service import OutputValidationService
from workflow_engine.domain.services.file_processing_service import FileProcessingService
from workflow_engine.domain.services.metrics_service import MetricsService
from workflow_engine.domain.services.timeout_management_service import TimeoutManagementService
from workflow_engine.domain.services.conversation_markdown_service import ConversationMarkdownService


class TestTimeoutHandlingIntegration:
    """Test timeout handling integration to reproduce and fix timeout issues."""

    @pytest.fixture
    def workflow_settings(self):
        """Workflow settings similar to POB workflow."""
        return WorkflowSettings(
            execution_mode=ExecutionMode.LOOP,
            max_iterations=3,
            max_duration=1800,  # 30 minutes
            max_duration_type=DurationType.SECONDS
        )

    @pytest.fixture
    def test_workflow(self, workflow_settings):
        """Test workflow with long timeout configuration."""
        steps = [
            Step(
                id="step1",
                name="Test Step 1",
                prompt="Test prompt 1",
                agent=AgentType.CLAUDE_CLI,
                model="sonnet",
                timeout=300  # 5 minutes step timeout
            ),
            Step(
                id="step2",
                name="Test Step 2",
                prompt="Test prompt 2",
                agent=AgentType.CURSOR_CLI,
                model="auto",
                timeout=240  # 4 minutes step timeout
            )
        ]

        return Workflow(
            name="Test Long Running Workflow",
            inputs={},
            settings=workflow_settings,
            steps=steps
        )

    @pytest.fixture
    def mock_services(self):
        """Mock all required services."""
        workflow_parser = Mock(spec=WorkflowParser)
        agent_factory = Mock(spec=AgentFactory)
        file_system = Mock(spec=FileSystem)
        variable_substitution_service = Mock(spec=VariableSubstitutionService)
        iteration_management_service = Mock(spec=IterationManagementService)
        output_validation_service = Mock(spec=OutputValidationService)
        file_processing_service = Mock(spec=FileProcessingService)
        metrics_service = Mock(spec=MetricsService)
        timeout_management_service = TimeoutManagementService()  # Real service
        conversation_markdown_service = Mock(spec=ConversationMarkdownService)

        return {
            'workflow_parser': workflow_parser,
            'agent_factory': agent_factory,
            'file_system': file_system,
            'variable_substitution_service': variable_substitution_service,
            'iteration_management_service': iteration_management_service,
            'output_validation_service': output_validation_service,
            'file_processing_service': file_processing_service,
            'metrics_service': metrics_service,
            'timeout_management_service': timeout_management_service,
            'conversation_markdown_service': conversation_markdown_service
        }

    @pytest.fixture
    def execute_workflow_use_case(self, mock_services):
        """Execute workflow use case with mocked dependencies."""
        return ExecuteWorkflowUseCase(**mock_services)

    @pytest.mark.asyncio
    async def test_workflow_timeout_calculation_is_correct(self, test_workflow, mock_services):
        """Test that workflow timeout calculation matches expected values from POB workflow."""
        use_case = ExecuteWorkflowUseCase(**mock_services)

        # Mock the workflow parser to return our test workflow
        mock_services['workflow_parser'].parse.return_value = test_workflow
        mock_services['file_system'].read_file.return_value = "mock_yaml_content"

        # Create execution context
        context = WorkflowExecutionContext(
            execution_id="test-execution",
            workflow=test_workflow,
            status=ExecutionStatus.PENDING,
            global_context={}
        )

        # Verify that max_duration_seconds is calculated correctly
        assert context.max_duration_seconds == 1800, f"Expected 1800s, got {context.max_duration_seconds}s"

    @pytest.mark.asyncio
    async def test_long_running_workflow_does_not_timeout_prematurely(self, test_workflow, mock_services):
        """Test that a workflow with 30min timeout does not timeout prematurely."""
        use_case = ExecuteWorkflowUseCase(**mock_services)

        # Mock workflow parser
        mock_services['workflow_parser'].parse.return_value = test_workflow
        mock_services['file_system'].read_file.return_value = "mock_yaml_content"

        # Mock a workflow that runs for a reasonable time (under the 30min limit)
        async def mock_run_iterations(workflow, context):
            await asyncio.sleep(0.1)  # Short execution time

        with patch.object(use_case, '_run_iterations', side_effect=mock_run_iterations):
            context = await use_case.execute(
                workflow_path="test_workflow.yaml",
                initial_context={}
            )

            # Should complete successfully, not timeout
            assert context.status != ExecutionStatus.TIMEOUT

    @pytest.mark.asyncio
    async def test_asyncio_timeout_triggers_correctly(self, test_workflow, mock_services):
        """Test that asyncio timeout is triggered when execution exceeds workflow timeout."""
        use_case = ExecuteWorkflowUseCase(**mock_services)

        # Create workflow with very short timeout
        short_timeout_workflow = Workflow(
            name="Short Timeout Workflow",
            inputs={},
            settings=WorkflowSettings(
                execution_mode=ExecutionMode.SINGLE,
                max_iterations=1,
                max_duration=1,  # 1 second timeout
                max_duration_type=DurationType.SECONDS
            ),
            steps=[
                Step(
                    id="step1",
                    name="Test Step",
                    prompt="Test prompt",
                    agent=AgentType.CLAUDE_CLI,
                    timeout=300
                )
            ]
        )

        # Mock workflow parser
        mock_services['workflow_parser'].parse.return_value = short_timeout_workflow
        mock_services['file_system'].read_file.return_value = "mock_yaml_content"

        # Mock a long-running iteration
        async def mock_long_run_iterations(workflow, context):
            await asyncio.sleep(3)  # Longer than 1 second timeout

        with patch.object(use_case, '_run_iterations', side_effect=mock_long_run_iterations):
            context = await use_case.execute(
                workflow_path="test_workflow.yaml",
                initial_context={}
            )

            # Should timeout due to asyncio.wait_for
            assert context.status == ExecutionStatus.TIMEOUT
            assert "timed out after 1" in context.error_message

    @pytest.mark.asyncio
    async def test_step_timeout_vs_workflow_timeout_precedence(self, mock_services):
        """Test that step timeouts are handled correctly within workflow timeout."""
        # Create workflow where step timeout is longer than workflow timeout
        problematic_workflow = Workflow(
            name="Problematic Timeout Workflow",
            inputs={},
            settings=WorkflowSettings(
                execution_mode=ExecutionMode.SINGLE,
                max_iterations=1,
                max_duration=5,  # 5 second workflow timeout
                max_duration_type=DurationType.SECONDS
            ),
            steps=[
                Step(
                    id="step1",
                    name="Long Step",
                    prompt="Test prompt",
                    agent=AgentType.CLAUDE_CLI,
                    timeout=300  # 5 minute step timeout - longer than workflow!
                )
            ]
        )

        use_case = ExecuteWorkflowUseCase(**mock_services)

        # Mock workflow parser
        mock_services['workflow_parser'].parse.return_value = problematic_workflow
        mock_services['file_system'].read_file.return_value = "mock_yaml_content"

        # Mock a long-running step execution
        mock_agent = AsyncMock()
        async def mock_long_step_execution(step, context, files=None):
            await asyncio.sleep(10)  # Longer than workflow timeout
            return {"success": True, "output": "test output"}

        mock_agent.execute_step.side_effect = mock_long_step_execution
        mock_services['agent_factory'].create_agent.return_value = mock_agent

        # Mock other services for successful flow
        mock_services['file_processing_service'].process_step_files.return_value = []
        mock_services['variable_substitution_service'].substitute_variables.side_effect = lambda prompt, context: prompt
        mock_services['output_validation_service'].validate_and_sanitize.side_effect = lambda output, step: output
        mock_services['conversation_markdown_service'].append_iteration_start.return_value = None
        mock_services['conversation_markdown_service'].append_step_execution.return_value = None

        # Mock iteration management
        iteration_service = mock_services['iteration_management_service']
        iteration_service.should_start_next_iteration.return_value = False  # Single iteration

        # Execute workflow
        context = await use_case.execute(
            workflow_path="test_workflow.yaml",
            initial_context={}
        )

        # Workflow timeout should take precedence over step timeout
        assert context.status == ExecutionStatus.TIMEOUT
        assert "timed out after 5" in context.error_message

    def test_timeout_configuration_matches_pob_workflow(self):
        """Test that timeout configuration correctly handles POB workflow values."""
        timeout_service = TimeoutManagementService()

        # Create POB-like workflow settings
        pob_settings = WorkflowSettings(
            execution_mode=ExecutionMode.LOOP,
            max_iterations=3,
            max_duration=1800,  # 30 minutes
            max_duration_type=DurationType.SECONDS
        )

        pob_workflow = Workflow(
            name="POB Iterative Refinement Workflow",
            inputs={},
            settings=pob_settings,
            steps=[]
        )

        # Test timeout configuration creation
        timeout_config = timeout_service.create_workflow_timeout_configuration(pob_workflow)

        # Should be 1800 seconds (30 minutes)
        assert timeout_config.workflow_timeout_seconds == 1800.0

        # Verify timeout calculation
        calculated_timeout = timeout_service.calculate_timeout_seconds(1800, DurationType.SECONDS)
        assert calculated_timeout == 1800.0