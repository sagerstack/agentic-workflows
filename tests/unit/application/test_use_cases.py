import pytest
import asyncio
from unittest.mock import Mock, AsyncMock
from workflow_engine.application.use_cases.execute_workflow import ExecuteWorkflowUseCase
from workflow_engine.domain.models import Workflow, Step, AgentType, WorkflowSettings, ExecutionMode
from workflow_engine.domain.services.variable_substitution_service import VariableSubstitutionService
from workflow_engine.domain.services.iteration_management_service import IterationManagementService

@pytest.fixture
def mock_workflow_parser():
    """Provides a mock workflow parser."""
    return Mock()

@pytest.fixture
def mock_agent_factory():
    """Provides a mock agent factory."""
    return Mock()

@pytest.fixture
def mock_file_system():
    """Provides a mock file system."""
    file_system = Mock()
    file_system.read_file.return_value = "workflow content"
    return file_system

@pytest.fixture
def mock_variable_substitution_service():
    """Provides a mock variable substitution service."""
    service = Mock(spec=VariableSubstitutionService)
    service.substitute_with_execution_context.return_value = "Say hello"
    return service

@pytest.fixture
def mock_iteration_management_service():
    """Provides a mock iteration management service."""
    service = Mock(spec=IterationManagementService)
    # Mock the iteration decision
    decision = Mock()
    decision.should_continue = True
    decision.reason = Mock()
    decision.reason.value = "FIRST_ITERATION"
    service.should_start_next_iteration.return_value = decision
    return service

@pytest.fixture
def mock_gemini_agent():
    """Provides a mock Gemini agent."""
    agent = AsyncMock()
    agent.execute_step.return_value = {"success": True, "output": "Success from Gemini", "error": None}
    return agent


class TestExecuteWorkflowUseCase:
    @pytest.mark.asyncio
    async def test_execute_single_step_workflow_success(
        self, 
        mock_workflow_parser, 
        mock_agent_factory, 
        mock_file_system,
        mock_variable_substitution_service,
        mock_iteration_management_service,
        mock_gemini_agent
    ):
        """ 
        Tests the successful execution of a simple, single-step workflow.
        """
        # Arrange
        workflow_path = "/path/to/workflow.yaml"
        step1 = Step(
            id="step1",
            name="Test Step 1",
            prompt="Say hello",
            agent=AgentType.GEMINI_CLI,
            model="gemini-pro"
        )
        workflow = Workflow(
            name="Test Workflow",
            inputs=[],
            settings=WorkflowSettings(execution_mode=ExecutionMode.SINGLE, max_iterations=1),
            steps=[step1]
        )

        mock_workflow_parser.parse.return_value = workflow
        mock_agent_factory.create_agent.return_value = mock_gemini_agent

        # Act
        use_case = ExecuteWorkflowUseCase(
            workflow_parser=mock_workflow_parser,
            agent_factory=mock_agent_factory,
            file_system=mock_file_system,
            variable_substitution_service=mock_variable_substitution_service,
            iteration_management_service=mock_iteration_management_service
        )
        result = await use_case.execute(workflow_path)

        # Assert
        mock_file_system.read_file.assert_called_once_with(workflow_path)
        mock_workflow_parser.parse.assert_called_once_with("workflow content")
        mock_agent_factory.create_agent.assert_called_once_with(AgentType.GEMINI_CLI)
        mock_gemini_agent.execute_step.assert_called_once()
        
        # Check that we got a WorkflowExecutionContext back
        assert result is not None
        assert hasattr(result, 'workflow_name')
        assert result.workflow_name == "Test Workflow"
        assert hasattr(result, 'current_status')
        assert result.current_status.value == "COMPLETED"
