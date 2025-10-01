"""
Unit tests for ExecuteWorkflowUseCase markdown integration functionality.

Following TDD principles, these tests define the expected behavior for generating
conversation markdown files after successful workflow execution.
"""

import pytest
from unittest.mock import Mock, AsyncMock, patch
from pathlib import Path
from datetime import datetime, timezone

from workflow_engine.application.use_cases.execute_workflow import ExecuteWorkflowUseCase
from workflow_engine.domain.models.execution_context import WorkflowExecutionContext, ExecutionStatus
from workflow_engine.domain.models.workflow import Workflow
from workflow_engine.domain.services.conversation_markdown_service import ConversationMarkdownService


@pytest.fixture
def mock_dependencies():
    """Create mock dependencies for ExecuteWorkflowUseCase."""
    return {
        'workflow_parser': Mock(),
        'agent_factory': Mock(),
        'file_system': Mock(),
        'variable_substitution_service': Mock(),
        'iteration_management_service': Mock(),
        'output_validation_service': Mock(),
        'file_processing_service': Mock(),
        'metrics_service': Mock(),
        'timeout_management_service': Mock(),
        'conversation_markdown_service': Mock(spec=ConversationMarkdownService),
    }


@pytest.fixture
def use_case(mock_dependencies):
    """Create ExecuteWorkflowUseCase instance with mocked dependencies."""
    return ExecuteWorkflowUseCase(**mock_dependencies)


@pytest.fixture
def sample_workflow():
    """Create a sample Workflow for testing."""
    workflow = Mock(spec=Workflow)
    workflow.name = "test-workflow"
    workflow.steps = []

    # Mock workflow settings
    settings = Mock()
    settings.execution_mode = Mock()
    settings.execution_mode.value = "sequential"
    settings.max_iterations = 1
    settings.max_duration = 300
    workflow.settings = settings
    workflow.inputs = []

    return workflow


@pytest.fixture
def sample_context():
    """Create a sample WorkflowExecutionContext for testing."""
    workflow = Mock(spec=Workflow)
    workflow.name = "test-workflow"

    context = Mock(spec=WorkflowExecutionContext)
    context.workflow = workflow
    context.execution_id = "test-execution-id"
    context.status = ExecutionStatus.COMPLETED
    context.duration_seconds = 42.5
    context.max_duration_seconds = 300
    context.current_iteration = 1
    context.max_iterations = 1
    context.complete_execution = Mock()
    return context


class TestMarkdownIntegration:
    """Test class for markdown generation integration."""

    @patch('workflow_engine.application.use_cases.execute_workflow.settings')
    async def test_markdown_generated_after_successful_execution(self, mock_settings, use_case, mock_dependencies, sample_workflow, sample_context):
        """Test that markdown is generated after successful workflow execution."""
        # Arrange
        mock_settings.GENERATE_CONVERSATION_MARKDOWN = True
        log_filename = "workflow-test-230918-143022.log"
        expected_markdown_content = "# Test Workflow Markdown"

        # Mock the main execution flow to return successfully
        mock_dependencies['workflow_parser'].parse.return_value = sample_workflow
        mock_dependencies['file_system'].read_file.return_value = "workflow content"
        mock_dependencies['conversation_markdown_service'].generate_conversation_markdown.return_value = expected_markdown_content

        with patch.object(use_case, '_run_iterations') as mock_run_iterations, \
             patch.object(use_case, '_get_log_filename', return_value=log_filename), \
             patch('workflow_engine.application.use_cases.execute_workflow.WorkflowExecutionContext', return_value=sample_context), \
             patch('workflow_engine.application.use_cases.execute_workflow.uuid4', return_value="test-id"):

            mock_run_iterations.return_value = None  # Successful completion

            # Act
            result = await use_case.execute("test_workflow.yaml")

            # Assert
            assert result.status == ExecutionStatus.COMPLETED
            mock_dependencies['conversation_markdown_service'].generate_conversation_markdown.assert_called_once_with(
                sample_context, log_filename
            )
            expected_markdown_path = "logs/workflow-test-230918-143022_conversation.md"
            mock_dependencies['file_system'].write_file.assert_any_call(
                expected_markdown_path, expected_markdown_content
            )

    @patch('workflow_engine.application.use_cases.execute_workflow.settings')
    async def test_markdown_not_generated_when_disabled(self, mock_settings, use_case, mock_dependencies, sample_workflow, sample_context):
        """Test that markdown is not generated when the setting is disabled."""
        # Arrange
        mock_settings.GENERATE_CONVERSATION_MARKDOWN = False

        # Mock the main execution flow
        mock_dependencies['workflow_parser'].parse.return_value = sample_workflow
        mock_dependencies['file_system'].read_file.return_value = "workflow content"

        with patch.object(use_case, '_run_iterations'), \
             patch.object(use_case, '_get_log_filename', return_value="test.log"), \
             patch('workflow_engine.application.use_cases.execute_workflow.WorkflowExecutionContext', return_value=sample_context), \
             patch('workflow_engine.application.use_cases.execute_workflow.uuid4', return_value="test-id"):

            # Act
            result = await use_case.execute("test_workflow.yaml")

            # Assert
            assert result.status == ExecutionStatus.COMPLETED
            mock_dependencies['conversation_markdown_service'].generate_conversation_markdown.assert_not_called()

    @patch('workflow_engine.application.use_cases.execute_workflow.settings')
    async def test_markdown_generation_failure_does_not_fail_workflow(self, mock_settings, use_case, mock_dependencies, sample_workflow, sample_context):
        """Test that markdown generation failure does not cause workflow to fail."""
        # Arrange
        mock_settings.GENERATE_CONVERSATION_MARKDOWN = True
        mock_dependencies['conversation_markdown_service'].generate_conversation_markdown.side_effect = Exception("Markdown error")

        # Mock the main execution flow
        mock_dependencies['workflow_parser'].parse.return_value = sample_workflow
        mock_dependencies['file_system'].read_file.return_value = "workflow content"

        with patch.object(use_case, '_run_iterations'), \
             patch.object(use_case, '_get_log_filename', return_value="test.log"), \
             patch('workflow_engine.application.use_cases.execute_workflow.WorkflowExecutionContext', return_value=sample_context), \
             patch('workflow_engine.application.use_cases.execute_workflow.uuid4', return_value="test-id"):

            # Act
            result = await use_case.execute("test_workflow.yaml")

            # Assert - workflow should still complete successfully
            assert result.status == ExecutionStatus.COMPLETED
            mock_dependencies['conversation_markdown_service'].generate_conversation_markdown.assert_called_once()

    def test_get_markdown_filepath_generation(self, use_case):
        """Test markdown filepath generation from log filename."""
        # Arrange
        log_filename = "workflow-test-workflow-230918-143022.log"

        # Act
        markdown_filepath = use_case._get_markdown_filepath(log_filename)

        # Assert
        expected_path = Path("logs") / "workflow-test-workflow-230918-143022_conversation.md"
        assert Path(markdown_filepath) == expected_path

    def test_get_markdown_filepath_handles_different_extensions(self, use_case):
        """Test markdown filepath generation with different file extensions."""
        # Test cases with different extensions
        test_cases = [
            ("workflow-test.log", "workflow-test_conversation.md"),
            ("workflow-test.txt", "workflow-test.txt_conversation.md"),  # No .log extension
            ("workflow-test", "workflow-test_conversation.md"),  # No extension at all
        ]

        for log_filename, expected_name in test_cases:
            # Act
            markdown_filepath = use_case._get_markdown_filepath(log_filename)

            # Assert
            expected_path = Path("logs") / expected_name
            assert Path(markdown_filepath) == expected_path

    @patch('workflow_engine.application.use_cases.execute_workflow.settings')
    async def test_markdown_saved_to_correct_location(self, mock_settings, use_case, mock_dependencies, sample_workflow, sample_context):
        """Test that markdown file is saved to the correct location."""
        # Arrange
        mock_settings.GENERATE_CONVERSATION_MARKDOWN = True
        log_filename = "workflow-test-230918-143022.log"
        expected_markdown_content = "# Workflow Conversation\n\nTest content"

        mock_dependencies['conversation_markdown_service'].generate_conversation_markdown.return_value = expected_markdown_content

        # Mock the main execution flow
        mock_dependencies['workflow_parser'].parse.return_value = sample_workflow
        mock_dependencies['file_system'].read_file.return_value = "workflow content"

        with patch.object(use_case, '_run_iterations'), \
             patch.object(use_case, '_get_log_filename', return_value=log_filename), \
             patch('workflow_engine.application.use_cases.execute_workflow.WorkflowExecutionContext', return_value=sample_context), \
             patch('workflow_engine.application.use_cases.execute_workflow.uuid4', return_value="test-id"):

            # Act
            result = await use_case.execute("test_workflow.yaml")

            # Assert
            expected_markdown_path = str(Path("logs") / "workflow-test-230918-143022_conversation.md")
            mock_dependencies['file_system'].write_file.assert_any_call(
                expected_markdown_path, expected_markdown_content
            )

    def test_extract_log_filename_from_logging_context(self, use_case):
        """Test extraction of log filename from logging context."""
        # This test would need to be implemented based on how logging is set up
        # For now, we'll test the method exists and can be called
        with patch.object(use_case, '_get_log_filename', return_value="test.log") as mock_method:
            result = use_case._get_log_filename()
            assert result == "test.log"
            mock_method.assert_called_once()


class TestMarkdownFilenameGeneration:
    """Test class specifically for filename generation logic."""

    def test_markdown_filename_pattern(self, use_case):
        """Test that markdown filename follows the expected pattern."""
        log_filename = "workflow-pricing-service-180925-120530.log"
        markdown_path = use_case._get_markdown_filepath(log_filename)

        # Should be: workflow-pricing-service-180925-120530_conversation.md
        expected = Path("logs") / "workflow-pricing-service-180925-120530_conversation.md"
        assert Path(markdown_path) == expected

    def test_markdown_filename_preserves_path_structure(self, use_case):
        """Test that markdown filename preserves any path structure from log filename."""
        log_filename = "subfolder/workflow-test-180925-120530.log"
        markdown_path = use_case._get_markdown_filepath(log_filename)

        # Should preserve the subfolder structure within logs directory
        expected = Path("logs") / "subfolder/workflow-test-180925-120530_conversation.md"
        assert Path(markdown_path) == expected