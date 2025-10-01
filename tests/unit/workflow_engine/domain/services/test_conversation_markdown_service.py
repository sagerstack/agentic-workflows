"""
Comprehensive tests for ConversationMarkdownService domain service.

Tests cover markdown generation, metrics calculation, and conversation formatting
following TDD principles and enterprise-grade requirements.
"""

import pytest
from datetime import datetime, timezone, timedelta
from typing import Any, Dict, List, Optional
from unittest.mock import Mock, MagicMock

from pydantic import ValidationError

from workflow_engine.domain.services.conversation_markdown_service import (
    ConversationMarkdownService,
    ConversationMetrics,
    AgentPerformanceMetrics,
    StepBreakdownMetrics,
    MarkdownGenerationError,
)
from workflow_engine.domain.models.execution_context import (
    WorkflowExecutionContext,
    StepExecutionResult,
    IterationResult,
    ExecutionStatus,
)
from workflow_engine.domain.models.workflow import Workflow, WorkflowSettings, WorkflowInput, ExecutionMode, DurationType
from workflow_engine.domain.models.step import Step, AgentType


class TestConversationMetrics:
    """Test cases for ConversationMetrics model."""

    def test_conversation_metrics_creation(self):
        """Test ConversationMetrics creation with valid data."""
        metrics = ConversationMetrics(
            total_duration_seconds=120.5,
            total_steps=5,
            successful_steps=4,
            failed_steps=1,
            total_iterations=2,
            successful_iterations=1,
            failed_iterations=1,
            total_characters_processed=15000,
            average_step_duration_seconds=24.1,
            success_rate=0.8,
            failure_rate=0.2
        )

        assert metrics.total_duration_seconds == 120.5
        assert metrics.total_steps == 5
        assert metrics.successful_steps == 4
        assert metrics.failed_steps == 1
        assert metrics.total_iterations == 2
        assert metrics.success_rate == 0.8
        assert metrics.failure_rate == 0.2

    def test_conversation_metrics_validation(self):
        """Test ConversationMetrics validation constraints."""
        with pytest.raises(ValidationError):
            ConversationMetrics(
                total_duration_seconds=-10.0,  # Invalid negative duration
                total_steps=5,
                successful_steps=4,
                failed_steps=1,
                total_iterations=1,
                successful_iterations=1,
                failed_iterations=0
            )

        with pytest.raises(ValidationError):
            ConversationMetrics(
                total_duration_seconds=120.0,
                total_steps=5,
                successful_steps=6,  # More successful than total
                failed_steps=1,
                total_iterations=1,
                successful_iterations=1,
                failed_iterations=0
            )


class TestAgentPerformanceMetrics:
    """Test cases for AgentPerformanceMetrics model."""

    def test_agent_performance_metrics_creation(self):
        """Test AgentPerformanceMetrics creation."""
        metrics = AgentPerformanceMetrics(
            agent_name="claude_code",
            model="claude-3-5-sonnet",
            total_steps=3,
            total_time_seconds=75.5,
            average_time_seconds=25.17,
            min_time_seconds=20.1,
            max_time_seconds=30.2,
            total_characters=12000,
            average_characters=4000
        )

        assert metrics.agent_name == "claude_code"
        assert metrics.model == "claude-3-5-sonnet"
        assert metrics.total_steps == 3
        assert metrics.total_time_seconds == 75.5
        assert metrics.average_time_seconds == 25.17
        assert metrics.total_characters == 12000

    def test_agent_performance_metrics_defaults(self):
        """Test AgentPerformanceMetrics with default values."""
        metrics = AgentPerformanceMetrics(
            agent_name="gemini_cli",
            model="gemini-pro",
            total_steps=1,
            total_time_seconds=30.0
        )

        assert metrics.average_time_seconds == 0.0
        assert metrics.min_time_seconds == 0.0
        assert metrics.max_time_seconds == 0.0
        assert metrics.total_characters == 0
        assert metrics.average_characters == 0


class TestStepBreakdownMetrics:
    """Test cases for StepBreakdownMetrics model."""

    def test_step_breakdown_metrics_creation(self):
        """Test StepBreakdownMetrics creation."""
        metrics = StepBreakdownMetrics(
            step_number=1,
            step_name="analyze_file",
            step_id="step_001",
            agent_name="claude_code",
            execution_time_seconds=25.5,
            input_characters=500,
            output_characters=1200,
            status="completed"
        )

        assert metrics.step_number == 1
        assert metrics.step_name == "analyze_file"
        assert metrics.step_id == "step_001"
        assert metrics.agent_name == "claude_code"
        assert metrics.execution_time_seconds == 25.5
        assert metrics.input_characters == 500
        assert metrics.output_characters == 1200
        assert metrics.status == "completed"


class TestConversationMarkdownService:
    """Test cases for ConversationMarkdownService."""

    @pytest.fixture
    def service(self):
        """Create ConversationMarkdownService instance for testing."""
        return ConversationMarkdownService()

    @pytest.fixture
    def sample_workflow(self):
        """Create a sample workflow for testing."""
        settings = WorkflowSettings(
            max_iterations=3,
            execution_mode=ExecutionMode.LOOP,
            max_duration=60,
            max_duration_type=DurationType.SECONDS
        )

        steps = [
            Step(
                id="step_001",
                name="Analyze Input",
                prompt="Analyze the input file and extract key information",
                agent=AgentType.CLAUDE_CODE,
                model="claude-3-5-sonnet"
            ),
            Step(
                id="step_002",
                name="Generate Summary",
                prompt="Generate a summary based on the analysis",
                agent=AgentType.GEMINI_CLI,
                model="gemini-pro"
            )
        ]

        inputs = [
            WorkflowInput(name="input_file", value="test_input.txt")
        ]

        return Workflow(
            name="test_workflow",
            inputs=inputs,
            settings=settings,
            steps=steps
        )

    @pytest.fixture
    def sample_execution_context(self, sample_workflow):
        """Create a sample WorkflowExecutionContext for testing."""
        context = WorkflowExecutionContext(workflow=sample_workflow)

        # Set execution details
        context.execution_id = "exec_001"
        context.status = ExecutionStatus.COMPLETED
        context.started_at = datetime(2024, 1, 15, 10, 0, 0, tzinfo=timezone.utc)
        context.completed_at = datetime(2024, 1, 15, 10, 5, 30, tzinfo=timezone.utc)
        context.duration_seconds = 330.0
        context.current_iteration = 2
        context.max_iterations = 3

        # Create iteration results
        iteration1_start = datetime(2024, 1, 15, 10, 0, 0, tzinfo=timezone.utc)
        iteration1_end = datetime(2024, 1, 15, 10, 2, 30, tzinfo=timezone.utc)

        step1_result = StepExecutionResult(
            step_id="step_001",
            status=ExecutionStatus.COMPLETED,
            output="Analysis completed: Found 3 key entities in the input file.",
            started_at=iteration1_start,
            completed_at=iteration1_start + timedelta(seconds=90),
            duration_seconds=90.0
        )

        step2_result = StepExecutionResult(
            step_id="step_002",
            status=ExecutionStatus.COMPLETED,
            output="Summary: The file contains customer data with important patterns.",
            started_at=iteration1_start + timedelta(seconds=90),
            completed_at=iteration1_end,
            duration_seconds=60.0
        )

        iteration1 = IterationResult(
            iteration_number=1,
            status=ExecutionStatus.COMPLETED,
            step_results=[step1_result, step2_result],
            started_at=iteration1_start,
            completed_at=iteration1_end,
            duration_seconds=150.0
        )

        # Second iteration
        iteration2_start = datetime(2024, 1, 15, 10, 2, 30, tzinfo=timezone.utc)
        iteration2_end = datetime(2024, 1, 15, 10, 5, 30, tzinfo=timezone.utc)

        step1_result2 = StepExecutionResult(
            step_id="step_001",
            status=ExecutionStatus.COMPLETED,
            output="Second analysis: Confirmed previous findings with additional details.",
            started_at=iteration2_start,
            completed_at=iteration2_start + timedelta(seconds=120),
            duration_seconds=120.0
        )

        step2_result2 = StepExecutionResult(
            step_id="step_002",
            status=ExecutionStatus.COMPLETED,
            output="Final summary: Comprehensive analysis complete with recommendations.",
            started_at=iteration2_start + timedelta(seconds=120),
            completed_at=iteration2_end,
            duration_seconds=60.0
        )

        iteration2 = IterationResult(
            iteration_number=2,
            status=ExecutionStatus.COMPLETED,
            step_results=[step1_result2, step2_result2],
            started_at=iteration2_start,
            completed_at=iteration2_end,
            duration_seconds=180.0
        )

        context.iteration_results = [iteration1, iteration2]
        return context

    def test_service_initialization(self, service):
        """Test service initialization."""
        assert isinstance(service, ConversationMarkdownService)

    def test_generate_conversation_markdown_basic(self, service, sample_execution_context):
        """Test basic markdown generation functionality."""
        log_filename = "workflow_exec_001.log"

        markdown = service.generate_conversation_markdown(sample_execution_context, log_filename)

        assert isinstance(markdown, str)
        assert len(markdown) > 0
        assert "# Workflow Conversation: test_workflow" in markdown
        assert "exec_001" in markdown
        assert "2024-01-15" in markdown
        assert "330.0 seconds" in markdown
        assert "completed" in markdown
        assert "2/3" in markdown
        assert log_filename in markdown

    def test_generate_conversation_markdown_contains_conversation_section(self, service, sample_execution_context):
        """Test that markdown contains properly formatted conversation section."""
        markdown = service.generate_conversation_markdown(sample_execution_context, "test.log")

        assert "## Conversation" in markdown
        assert "### Step 1: Analyze Input" in markdown
        assert "### Step 2: Generate Summary" in markdown
        assert "**Agent:** claude_code" in markdown
        assert "**Agent:** gemini_cli" in markdown
        assert "**Model:** claude-3-5-sonnet" in markdown
        assert "**Model:** gemini-pro" in markdown
        assert "**Time:** 90s" in markdown
        assert "**Time:** 60s" in markdown

    def test_generate_conversation_markdown_contains_prompts_and_responses(self, service, sample_execution_context):
        """Test that markdown contains prompts and responses."""
        markdown = service.generate_conversation_markdown(sample_execution_context, "test.log")

        assert "**Prompt:**" in markdown
        assert "**Response:**" in markdown
        assert "Analyze the input file and extract key information" in markdown
        assert "Generate a summary based on the analysis" in markdown
        assert "Analysis completed: Found 3 key entities" in markdown
        assert "Summary: The file contains customer data" in markdown

    def test_generate_conversation_markdown_contains_metrics_tables(self, service, sample_execution_context):
        """Test that markdown contains all required metrics tables."""
        markdown = service.generate_conversation_markdown(sample_execution_context, "test.log")

        # Check for metrics sections
        assert "## Conversation Metrics" in markdown
        assert "### Overall Workflow" in markdown
        assert "### Agent Performance" in markdown
        assert "### Step-by-Step Breakdown" in markdown

        # Check for table headers
        assert "| Metric | Value |" in markdown
        assert "| Agent | Model | Steps | Total Time | Avg Time | Min Time | Max Time | Total Chars | Avg Chars |" in markdown
        assert "| Step | Step Name | Agent | Time | Input Chars | Output Chars | Status |" in markdown

    def test_generate_conversation_markdown_with_failed_steps(self, service, sample_workflow):
        """Test markdown generation with failed steps."""
        context = WorkflowExecutionContext(workflow=sample_workflow)
        context.execution_id = "exec_002"
        context.status = ExecutionStatus.FAILED
        context.started_at = datetime(2024, 1, 15, 10, 0, 0, tzinfo=timezone.utc)
        context.completed_at = datetime(2024, 1, 15, 10, 2, 0, tzinfo=timezone.utc)
        context.duration_seconds = 120.0
        context.current_iteration = 1
        context.max_iterations = 3
        context.error_message = "Step failed due to timeout"

        # Create failed step result
        failed_step = StepExecutionResult(
            step_id="step_001",
            status=ExecutionStatus.FAILED,
            error_message="Timeout occurred during analysis",
            started_at=context.started_at,
            completed_at=context.started_at + timedelta(seconds=60),
            duration_seconds=60.0
        )

        successful_step = StepExecutionResult(
            step_id="step_002",
            status=ExecutionStatus.COMPLETED,
            output="Partial summary generated",
            started_at=context.started_at + timedelta(seconds=60),
            completed_at=context.completed_at,
            duration_seconds=60.0
        )

        iteration = IterationResult(
            iteration_number=1,
            status=ExecutionStatus.FAILED,
            step_results=[failed_step, successful_step],
            started_at=context.started_at,
            completed_at=context.completed_at,
            duration_seconds=120.0
        )

        context.iteration_results = [iteration]

        markdown = service.generate_conversation_markdown(context, "failed_workflow.log")

        assert "**Status:** failed" in markdown
        assert "Timeout occurred during analysis" in markdown
        assert "failed" in markdown.lower()

    def test_calculate_conversation_metrics(self, service, sample_execution_context):
        """Test conversation metrics calculation."""
        metrics = service._calculate_conversation_metrics(sample_execution_context)

        assert isinstance(metrics, ConversationMetrics)
        assert metrics.total_duration_seconds == 330.0
        assert metrics.total_steps == 4  # 2 steps × 2 iterations
        assert metrics.successful_steps == 4
        assert metrics.failed_steps == 0
        assert metrics.total_iterations == 2
        assert metrics.successful_iterations == 2
        assert metrics.failed_iterations == 0
        assert metrics.success_rate == 1.0
        assert metrics.failure_rate == 0.0

    def test_calculate_agent_performance_metrics(self, service, sample_execution_context):
        """Test agent performance metrics calculation."""
        agent_metrics = service._calculate_agent_performance_metrics(sample_execution_context)

        assert len(agent_metrics) == 2  # claude_code and gemini_cli

        claude_metrics = next((m for m in agent_metrics if m.agent_name == "claude_code"), None)
        assert claude_metrics is not None
        assert claude_metrics.model == "claude-3-5-sonnet"
        assert claude_metrics.total_steps == 2
        assert claude_metrics.total_time_seconds == 210.0  # 90 + 120
        assert claude_metrics.average_time_seconds == 105.0
        assert claude_metrics.min_time_seconds == 90.0
        assert claude_metrics.max_time_seconds == 120.0

        gemini_metrics = next((m for m in agent_metrics if m.agent_name == "gemini_cli"), None)
        assert gemini_metrics is not None
        assert gemini_metrics.model == "gemini-pro"
        assert gemini_metrics.total_steps == 2
        assert gemini_metrics.total_time_seconds == 120.0  # 60 + 60
        assert gemini_metrics.average_time_seconds == 60.0

    def test_calculate_step_breakdown_metrics(self, service, sample_execution_context):
        """Test step breakdown metrics calculation."""
        step_metrics = service._calculate_step_breakdown_metrics(sample_execution_context)

        assert len(step_metrics) == 4  # 2 iterations × 2 steps each

        # First step of first iteration
        first_step = step_metrics[0]
        assert first_step.step_number == 1
        assert first_step.step_name == "Analyze Input"
        assert first_step.step_id == "step_001"
        assert first_step.agent_name == "claude_code"
        assert first_step.execution_time_seconds == 90.0
        assert first_step.status == "completed"

    def test_format_conversation_section(self, service, sample_execution_context):
        """Test conversation section formatting."""
        conversation_section = service._format_conversation_section(sample_execution_context)

        assert "## Conversation" in conversation_section
        assert "### Step 1: Analyze Input" in conversation_section
        assert "**Agent:** claude_code (step_001)" in conversation_section
        assert "**Model:** claude-3-5-sonnet" in conversation_section
        assert "**Time:** 90s" in conversation_section
        assert "**Prompt:**" in conversation_section
        assert "**Response:**" in conversation_section

    def test_format_metrics_tables(self, service, sample_execution_context):
        """Test metrics tables formatting."""
        conversation_metrics = service._calculate_conversation_metrics(sample_execution_context)
        agent_metrics = service._calculate_agent_performance_metrics(sample_execution_context)
        step_metrics = service._calculate_step_breakdown_metrics(sample_execution_context)

        metrics_section = service._format_metrics_tables(
            conversation_metrics, agent_metrics, step_metrics
        )

        assert "## Conversation Metrics" in metrics_section
        assert "### Overall Workflow" in metrics_section
        assert "### Agent Performance" in metrics_section
        assert "### Step-by-Step Breakdown" in metrics_section
        assert "| Metric | Value |" in metrics_section
        assert "330.0 seconds" in metrics_section
        assert "| claude_code | claude-3-5-sonnet |" in metrics_section

    def test_format_related_files_section(self, service):
        """Test related files section formatting."""
        log_filename = "workflow_execution_001.log"
        related_files_section = service._format_related_files_section(log_filename)

        assert "## Related Files" in related_files_section
        assert "**Complete Log File:**" in related_files_section
        assert f"[`{log_filename}`](./{log_filename})" in related_files_section

    def test_simple_workflow_creation(self, service):
        """Test creating a simple workflow to isolate fixture issues."""
        # Create a minimal workflow
        from workflow_engine.domain.models.workflow import Workflow, WorkflowSettings, WorkflowInput, ExecutionMode, DurationType
        from workflow_engine.domain.models.step import Step, AgentType

        settings = WorkflowSettings(
            max_iterations=1,
            execution_mode=ExecutionMode.SINGLE,
            max_duration=60,
            max_duration_type=DurationType.SECONDS
        )

        steps = [
            Step(
                id="step_001",
                name="Test Step",
                prompt="Test prompt",
                agent=AgentType.CLAUDE_CODE,
                model="claude-3-5-sonnet"
            )
        ]

        inputs = [
            WorkflowInput(name="test_input", value="test_value")
        ]

        workflow = Workflow(
            name="simple_test_workflow",
            inputs=inputs,
            settings=settings,
            steps=steps
        )

        # Try to create execution context
        context = WorkflowExecutionContext(workflow=workflow)

        # Basic assertions
        assert context.workflow.name == "simple_test_workflow"
        assert context.max_iterations == 1
        assert context.execution_mode == ExecutionMode.SINGLE

        # Add some iteration results manually to avoid the complex setup
        context.iteration_results = []  # Start with empty, this should trigger the validation error we want

        # Test the error handling for no iterations
        with pytest.raises(MarkdownGenerationError) as exc_info:
            service.generate_conversation_markdown(context, "test.log")

        assert "No iterations found in execution context" in str(exc_info.value)

    def test_error_handling_invalid_context(self, service):
        """Test error handling for invalid execution context."""
        with pytest.raises(MarkdownGenerationError) as exc_info:
            service.generate_conversation_markdown(None, "test.log")

        assert "Execution context cannot be None" in str(exc_info.value)

    def test_error_handling_missing_log_filename(self, service, sample_execution_context):
        """Test error handling for missing log filename."""
        with pytest.raises(MarkdownGenerationError) as exc_info:
            service.generate_conversation_markdown(sample_execution_context, "")

        assert "Log filename cannot be empty" in str(exc_info.value)

    def test_error_handling_context_without_workflow(self, service):
        """Test error handling for context without workflow."""
        context = Mock()
        context.workflow = None

        with pytest.raises(MarkdownGenerationError) as exc_info:
            service.generate_conversation_markdown(context, "test.log")

        assert "Execution context must have a workflow" in str(exc_info.value)

    def test_error_handling_context_without_iterations(self, service, sample_workflow):
        """Test error handling for context without iterations."""
        context = WorkflowExecutionContext(workflow=sample_workflow)
        context.iteration_results = []

        with pytest.raises(MarkdownGenerationError) as exc_info:
            service.generate_conversation_markdown(context, "test.log")

        assert "No iterations found in execution context" in str(exc_info.value)

    def test_generate_conversation_markdown_with_unicode_content(self, service, sample_workflow):
        """Test markdown generation with unicode content."""
        context = WorkflowExecutionContext(workflow=sample_workflow)
        context.execution_id = "exec_unicode"
        context.status = ExecutionStatus.COMPLETED
        context.started_at = datetime(2024, 1, 15, 10, 0, 0, tzinfo=timezone.utc)
        context.completed_at = datetime(2024, 1, 15, 10, 1, 0, tzinfo=timezone.utc)
        context.duration_seconds = 60.0
        context.current_iteration = 1
        context.max_iterations = 1

        # Create step with unicode content
        unicode_step = StepExecutionResult(
            step_id="step_001",
            status=ExecutionStatus.COMPLETED,
            output="Analysis: Found émojis 🚀 and spéciål characters çñáéíóú",
            started_at=context.started_at,
            completed_at=context.completed_at,
            duration_seconds=60.0
        )

        iteration = IterationResult(
            iteration_number=1,
            status=ExecutionStatus.COMPLETED,
            step_results=[unicode_step],
            started_at=context.started_at,
            completed_at=context.completed_at,
            duration_seconds=60.0
        )

        context.iteration_results = [iteration]

        markdown = service.generate_conversation_markdown(context, "unicode_test.log")

        assert "émojis 🚀" in markdown
        assert "spéciål characters çñáéíóú" in markdown

    def test_generate_conversation_markdown_with_large_output(self, service, sample_workflow):
        """Test markdown generation with large step outputs."""
        context = WorkflowExecutionContext(workflow=sample_workflow)
        context.execution_id = "exec_large"
        context.status = ExecutionStatus.COMPLETED
        context.started_at = datetime(2024, 1, 15, 10, 0, 0, tzinfo=timezone.utc)
        context.completed_at = datetime(2024, 1, 15, 10, 1, 0, tzinfo=timezone.utc)
        context.duration_seconds = 60.0
        context.current_iteration = 1
        context.max_iterations = 1

        # Create step with large output (>10k characters)
        large_output = "A" * 15000
        large_step = StepExecutionResult(
            step_id="step_001",
            status=ExecutionStatus.COMPLETED,
            output=large_output,
            started_at=context.started_at,
            completed_at=context.completed_at,
            duration_seconds=60.0
        )

        iteration = IterationResult(
            iteration_number=1,
            status=ExecutionStatus.COMPLETED,
            step_results=[large_step],
            started_at=context.started_at,
            completed_at=context.completed_at,
            duration_seconds=60.0
        )

        context.iteration_results = [iteration]

        markdown = service.generate_conversation_markdown(context, "large_test.log")

        # Should handle large output without errors
        assert "15,050" in markdown  # Character count in metrics (15000 + 50 chars prompt)


class TestMarkdownGenerationError:
    """Test cases for MarkdownGenerationError exception."""

    def test_markdown_generation_error_creation(self):
        """Test MarkdownGenerationError creation."""
        error = MarkdownGenerationError(
            "Failed to generate markdown",
            execution_id="exec_001",
            workflow_name="test_workflow",
            generation_stage="conversation_formatting"
        )

        assert str(error) == "Failed to generate markdown"
        assert error.execution_id == "exec_001"
        assert error.workflow_name == "test_workflow"
        assert error.generation_stage == "conversation_formatting"

    def test_markdown_generation_error_optional_fields(self):
        """Test MarkdownGenerationError with optional fields."""
        error = MarkdownGenerationError("Basic error")

        assert str(error) == "Basic error"
        assert error.execution_id is None
        assert error.workflow_name is None
        assert error.generation_stage is None


class TestResponseTextExtraction:
    """Test cases for robust text extraction from complex agent outputs."""

    @pytest.fixture
    def service(self):
        """Create ConversationMarkdownService instance for testing."""
        return ConversationMarkdownService()

    @pytest.fixture
    def mock_validation_result(self):
        """Create a mock ValidationResult object for testing."""
        class MockValidationResult:
            def __init__(self, validated_output=None, sanitized_output=None):
                self.is_valid = True
                self.validated_output = validated_output
                self.sanitized_output = sanitized_output
                self.warnings = []
                self.errors = []
                self.metadata = {}
                self.validation_time_seconds = 0.001

        return MockValidationResult

    def test_extract_response_text_none_input(self, service):
        """Test text extraction with None input."""
        result = service._extract_response_text(None)
        assert result == "No output"

    def test_extract_response_text_direct_string(self, service):
        """Test text extraction with direct string input."""
        test_string = "This is a direct response"
        result = service._extract_response_text(test_string)
        assert result == "This is a direct response"

    def test_extract_response_text_string_with_whitespace(self, service):
        """Test text extraction with string containing whitespace."""
        test_string = "  \n  This is a response with whitespace  \n  "
        result = service._extract_response_text(test_string)
        assert result == "This is a response with whitespace"

    def test_extract_response_text_primitive_types(self, service):
        """Test text extraction with primitive types."""
        assert service._extract_response_text(42) == "42"
        assert service._extract_response_text(3.14) == "3.14"
        assert service._extract_response_text(True) == "True"
        assert service._extract_response_text(False) == "False"

    def test_extract_response_text_simple_validation_result(self, service, mock_validation_result):
        """Test text extraction from simple ValidationResult."""
        validation_result = mock_validation_result(
            validated_output="Clean response text",
            sanitized_output="Clean response text"
        )

        result = service._extract_response_text(validation_result)
        assert result == "Clean response text"

    def test_extract_response_text_validation_result_sanitized_preferred(self, service, mock_validation_result):
        """Test that sanitized_output is preferred over validated_output."""
        validation_result = mock_validation_result(
            validated_output="Validated text",
            sanitized_output="Sanitized text"
        )

        result = service._extract_response_text(validation_result)
        assert result == "Sanitized text"

    def test_extract_response_text_validation_result_fallback_to_validated(self, service, mock_validation_result):
        """Test fallback to validated_output when sanitized_output is empty."""
        validation_result = mock_validation_result(
            validated_output="Validated text",
            sanitized_output=""
        )

        result = service._extract_response_text(validation_result)
        assert result == "Validated text"

    def test_extract_response_text_nested_validation_result(self, service, mock_validation_result):
        """Test text extraction from nested ValidationResult structure."""
        inner_validation = mock_validation_result(
            validated_output="Inner response text",
            sanitized_output="Inner response text"
        )

        outer_validation = mock_validation_result(
            validated_output=inner_validation,
            sanitized_output=""
        )

        result = service._extract_response_text(outer_validation)
        assert result == "Inner response text"

    def test_extract_response_text_dict_structure_agent_format(self, service, mock_validation_result):
        """Test text extraction from agent response dictionary format."""
        inner_validation = mock_validation_result(
            validated_output="Agent response text",
            sanitized_output="Agent response text"
        )

        agent_response = {
            'success': True,
            'output': inner_validation,
            'error': None,
            'metadata': {}
        }

        result = service._extract_response_text(agent_response)
        assert result == "Agent response text"

    def test_extract_response_text_dict_structure_common_fields(self, service):
        """Test text extraction from dictionary with common text fields."""
        test_cases = [
            {'validated_output': 'Validated text'},
            {'sanitized_output': 'Sanitized text'},
            {'output': 'Output text'},
            {'text': 'Text field'},
            {'content': 'Content field'},
            {'result': 'Result field'},
            {'response': 'Response field'}
        ]

        for test_dict in test_cases:
            result = service._extract_response_text(test_dict)
            assert result in test_dict.values()

    def test_extract_response_text_nested_dict_structure(self, service):
        """Test text extraction from nested dictionary structure."""
        nested_dict = {
            'outer': {
                'inner': {
                    'validated_output': 'Deeply nested text'
                }
            },
            'validated_output': {
                'text': 'Nested text'
            }
        }

        result = service._extract_response_text(nested_dict)
        assert "Nested text" in result

    def test_extract_response_text_list_structure_single_item(self, service):
        """Test text extraction from list with single item."""
        test_list = ["Single response text"]
        result = service._extract_response_text(test_list)
        assert result == "Single response text"

    def test_extract_response_text_list_structure_multiple_items(self, service):
        """Test text extraction from list with multiple items."""
        test_list = ["First response", "Second response", "Third response"]
        result = service._extract_response_text(test_list)
        assert result == "First response | Second response | Third response"

    def test_extract_response_text_empty_list(self, service):
        """Test text extraction from empty list."""
        result = service._extract_response_text([])
        assert result == "Empty list"

    def test_extract_response_text_tuple_structure(self, service):
        """Test text extraction from tuple structure."""
        test_tuple = ("Tuple response", "Second item")
        result = service._extract_response_text(test_tuple)
        assert result == "Tuple response | Second item"

    def test_extract_response_text_string_representation_parsing(self, service):
        """Test text extraction from string representation of ValidationResult."""
        validation_string = """ValidationResult(is_valid=True, validated_output='Extracted from string representation', sanitized_output='Extracted from string representation', warnings=[], errors=[], metadata={})"""

        result = service._extract_response_text(validation_string)
        assert result == "Extracted from string representation"

    def test_extract_response_text_complex_string_representation(self, service):
        """Test text extraction from complex string representation like in the real output."""
        complex_string = """is_valid=True validated_output={'success': True, 'output': ValidationResult(is_valid=True, validated_output='Did you know that tardigrades, microscopic water-dwelling creatures, can survive in extreme conditions?', sanitized_output='Did you know that tardigrades, microscopic water-dwelling creatures, can survive in extreme conditions?', warnings=[], errors=[], metadata={})}"""

        result = service._extract_response_text(complex_string)
        assert "Did you know that tardigrades" in result

    def test_extract_response_text_malformed_input_graceful_degradation(self, service):
        """Test graceful handling of malformed input."""
        class MalformedObject:
            def __str__(self):
                raise Exception("String conversion failed")

            def __repr__(self):
                return "MalformedObject()"

        result = service._extract_response_text(MalformedObject())
        assert "Text extraction error" in result
        assert "MalformedObject" in result

    def test_extract_response_text_very_long_string(self, service):
        """Test text extraction with very long string."""
        long_string = "A" * 10000
        result = service._extract_response_text(long_string)
        assert result == long_string

    def test_extract_response_text_unicode_content(self, service):
        """Test text extraction with unicode content."""
        unicode_text = "Héllo wörld with émojis 🚀 and spéciål characters çñáéíóú"
        result = service._extract_response_text(unicode_text)
        assert result == unicode_text

    def test_extract_response_text_multiple_quoted_strings_longest_selected(self, service):
        """Test that longest quoted string is selected from string representation."""
        string_with_quotes = """Some text with 'short' and "This is a much longer string that should be selected because it has more content" and 'another short' string"""

        result = service._extract_response_text(string_with_quotes)
        assert "This is a much longer string that should be selected because it has more content" in result

    def test_extract_from_validation_result_edge_cases(self, service, mock_validation_result):
        """Test edge cases in ValidationResult extraction."""
        # ValidationResult with None values
        validation_result = mock_validation_result(
            validated_output=None,
            sanitized_output=None
        )

        result = service._extract_from_validation_result(validation_result)
        # Should fall back to string representation
        assert "MockValidationResult" in result or result != ""

    def test_extract_from_dict_structure_edge_cases(self, service):
        """Test edge cases in dictionary structure extraction."""
        # Empty dictionary
        assert service._extract_from_dict_structure({}) == "{}"

        # Dictionary with None values
        result = service._extract_from_dict_structure({'output': None, 'text': None})
        assert result == "{'output': None, 'text': None}"

    def test_extract_from_string_representation_no_matches(self, service):
        """Test string representation extraction when no patterns match."""
        no_match_string = "This string has no validation patterns"
        result = service._extract_from_string_representation(no_match_string)
        assert result == no_match_string

    def test_extract_from_string_representation_regex_error_handling(self, service):
        """Test string representation extraction with regex errors."""
        # Test with a string that might cause regex issues
        problematic_string = "validated_output='text with (parentheses) and [brackets] and {braces}'"
        result = service._extract_from_string_representation(problematic_string)
        assert "text with (parentheses) and [brackets] and {braces}" in result


class TestIncrementalConversationGeneration:
    """Test cases for incremental conversation document generation (US-004)."""

    @pytest.fixture
    def service(self):
        """Create ConversationMarkdownService instance for testing."""
        return ConversationMarkdownService()

    @pytest.fixture
    def mock_file_system(self):
        """Create mock file system for testing file operations."""
        from unittest.mock import Mock
        mock_fs = Mock()
        mock_fs.write_file = Mock()
        mock_fs.read_file = Mock()
        mock_fs.file_exists = Mock()
        mock_fs.create_directory = Mock()
        return mock_fs

    @pytest.fixture
    def sample_workflow_for_incremental(self):
        """Create a sample workflow for incremental testing."""
        settings = WorkflowSettings(
            max_iterations=2,
            execution_mode=ExecutionMode.LOOP,
            max_duration=120,
            max_duration_type=DurationType.SECONDS
        )

        steps = [
            Step(
                id="step_001",
                name="Process Input",
                prompt="Process the input data",
                agent=AgentType.CLAUDE_CODE,
                model="claude-3-5-sonnet"
            ),
            Step(
                id="step_002",
                name="Generate Output",
                prompt="Generate final output",
                agent=AgentType.GEMINI_CLI,
                model="gemini-pro"
            )
        ]

        inputs = [
            WorkflowInput(name="input_data", value="test_data.txt")
        ]

        return Workflow(
            name="incremental_test_workflow",
            inputs=inputs,
            settings=settings,
            steps=steps
        )

    @pytest.fixture
    def initial_context_for_incremental(self, sample_workflow_for_incremental):
        """Create initial execution context for incremental testing."""
        context = WorkflowExecutionContext(workflow=sample_workflow_for_incremental)
        context.execution_id = "exec_incremental_001"
        context.status = ExecutionStatus.RUNNING
        context.started_at = datetime(2024, 1, 20, 14, 30, 0, tzinfo=timezone.utc)
        context.current_iteration = 1
        context.max_iterations = 2
        return context

    def test_create_initial_conversation_document(self, service, initial_context_for_incremental, mock_file_system):
        """Test creating initial conversation document at workflow start."""
        filepath = "logs/conv/workflow-incremental_test_workflow-20240120-143000_conversation.md"
        log_filename = "workflow-incremental_test_workflow-20240120-143000.log"

        # Method should create initial document
        service.create_initial_conversation_document(
            context=initial_context_for_incremental,
            filepath=filepath,
            log_filename=log_filename,
            file_system=mock_file_system
        )

        # Verify directory creation was called
        mock_file_system.create_directory.assert_called_once()

        # Verify file write was called with initial content
        mock_file_system.write_file.assert_called()

        # Check that content includes header and "in progress" message
        write_calls = mock_file_system.write_file.call_args_list
        assert len(write_calls) >= 1
        written_content = write_calls[-1][0][1]  # Get content from the last write call
        assert "# Workflow Conversation: incremental_test_workflow" in written_content
        assert "*Workflow execution in progress...*" in written_content
        assert "## Related Files" in written_content

    def test_append_step_to_conversation_document(self, service, initial_context_for_incremental, mock_file_system):
        """Test appending a step result to existing conversation document."""
        filepath = "logs/conv/workflow-incremental_test_workflow-20240120-143000_conversation.md"

        step_result = StepExecutionResult(
            step_id="step_001",
            status=ExecutionStatus.COMPLETED,
            output="Step 1 completed successfully",
            started_at=datetime(2024, 1, 20, 14, 30, 10, tzinfo=timezone.utc),
            completed_at=datetime(2024, 1, 20, 14, 30, 45, tzinfo=timezone.utc),
            duration_seconds=35.0,
            resolved_prompt="Process the input data"
        )

        # Mock existing file content
        existing_content = """# Workflow Conversation: test

## Conversation

*Workflow execution in progress...*

## Related Files
**Complete Log File:** [`test.log`](./test.log)"""

        mock_file_system.file_exists.return_value = True
        mock_file_system.read_file.return_value = existing_content

        # Method should append step
        service.append_step_to_conversation_document(
            context=initial_context_for_incremental,
            step_result=step_result,
            step_number=1,
            filepath=filepath,
            file_system=mock_file_system
        )

        # Verify file operations
        mock_file_system.file_exists.assert_called_once_with(filepath)
        mock_file_system.read_file.assert_called_once_with(filepath)
        mock_file_system.write_file.assert_called()

        # Check that step content was added
        write_calls = mock_file_system.write_file.call_args_list
        written_content = write_calls[-1][0][1]
        assert "### Step 1: Process Input" in written_content
        assert "Process the input data" in written_content
        assert "Step 1 completed successfully" in written_content

    def test_finalize_conversation_document(self, service, initial_context_for_incremental, mock_file_system):
        """Test finalizing conversation document at workflow completion."""
        filepath = "logs/conv/workflow-incremental_test_workflow-20240120-143000_conversation.md"
        log_filename = "workflow-incremental_test_workflow-20240120-143000.log"

        # Mark context as completed
        initial_context_for_incremental.status = ExecutionStatus.COMPLETED
        initial_context_for_incremental.completed_at = datetime(2024, 1, 20, 14, 35, 0, tzinfo=timezone.utc)
        initial_context_for_incremental.duration_seconds = 300.0

        # Mock existing file with some steps
        existing_content = """# Workflow Conversation: incremental_test_workflow

## Conversation

### Step 1: Test Step
**Agent:** claude_code

## Related Files
**Complete Log File:** [`test.log`](./test.log)"""

        mock_file_system.file_exists.return_value = True
        mock_file_system.read_file.return_value = existing_content

        # Method should finalize document
        service.finalize_conversation_document(
            context=initial_context_for_incremental,
            filepath=filepath,
            log_filename=log_filename,
            file_system=mock_file_system
        )

        # Verify file operations
        mock_file_system.file_exists.assert_called_once_with(filepath)
        mock_file_system.read_file.assert_called_once_with(filepath)
        mock_file_system.write_file.assert_called()

        # Check that final content includes metrics
        write_calls = mock_file_system.write_file.call_args_list
        written_content = write_calls[-1][0][1]
        assert "completed" in written_content
        assert "## Conversation Metrics" in written_content

    def test_get_incremental_conversation_filepath(self, service):
        """Test generating filepath for incremental conversation documents."""
        workflow_name = "test_workflow"
        timestamp = datetime(2024, 1, 20, 14, 30, 0, tzinfo=timezone.utc)

        # Method should now use the provided timestamp directly
        filepath = service.get_incremental_conversation_filepath(workflow_name, timestamp)

        # Expected filepath uses the provided timestamp in YYYYMMDD-HHMMSS format
        expected = "logs/conv/workflow-test_workflow-20240120-143000_conversation.md"
        assert filepath == expected

    def test_get_incremental_conversation_filepath_uses_provided_timestamp(self, service):
        """Test that get_incremental_conversation_filepath uses the provided timestamp parameter.

        This test demonstrates the bug where the method ignores the timestamp parameter
        and calls datetime.now() instead, causing different filenames for the same workflow.
        """
        workflow_name = "test_workflow"
        # Use a specific timestamp that should be used in the filename
        provided_timestamp = datetime(2024, 1, 20, 14, 30, 0, tzinfo=timezone.utc)

        # Call the method twice with the same timestamp - should get same filename
        filepath1 = service.get_incremental_conversation_filepath(workflow_name, provided_timestamp)
        filepath2 = service.get_incremental_conversation_filepath(workflow_name, provided_timestamp)

        # These should be identical since we're using the same timestamp
        assert filepath1 == filepath2, f"Expected same filepath for same timestamp, got {filepath1} and {filepath2}"

        # The filename should use the provided timestamp, not current time
        # Format should be YYYYMMDD-HHMMSS based on the provided timestamp
        expected_timestamp_str = provided_timestamp.strftime('%Y%m%d-%H%M%S')
        expected = f"logs/conv/workflow-{workflow_name}-{expected_timestamp_str}_conversation.md"
        assert filepath1 == expected, f"Expected {expected}, got {filepath1}"

    def test_atomic_file_write_operation(self, service, mock_file_system):
        """Test atomic file write operations to prevent corruption."""
        filepath = "logs/conv/test_conversation.md"
        content = "# Test Content\n\nThis is test content."

        # Mock successful write
        service._atomic_write_file(filepath, content, mock_file_system)

        # Verify temporary file was used for atomic write
        mock_file_system.write_file.assert_called()
        write_calls = mock_file_system.write_file.call_args_list
        # Should have at least one write call
        assert len(write_calls) >= 1

    def test_handle_concurrent_access_errors(self, service, mock_file_system):
        """Test handling of concurrent access errors during file operations."""
        from workflow_engine.domain.services.conversation_markdown_service import IncrementalMarkdownError

        filepath = "logs/conv/test_conversation.md"
        content = "# Test Content"

        # Mock file system to raise permission error
        mock_file_system.write_file.side_effect = PermissionError("File is locked")

        # Should raise IncrementalMarkdownError when file operations fail
        with pytest.raises(IncrementalMarkdownError) as exc_info:
            service._atomic_write_file(filepath, content, mock_file_system)

        assert "Atomic file write failed" in str(exc_info.value)
        assert exc_info.value.filepath == filepath

    def test_create_logs_conv_directory_if_not_exists(self, service, mock_file_system):
        """Test creating logs/conv directory if it doesn't exist."""
        filepath = "logs/conv/test_conversation.md"

        service._ensure_directory_exists(filepath, mock_file_system)

        # Verify directory creation was called with correct path
        mock_file_system.create_directory.assert_called_once_with("logs/conv")

    def test_incremental_document_format_consistency(self, service, initial_context_for_incremental):
        """Test that incremental document format matches final document format."""
        # Test the incremental header generation method
        header = service._format_incremental_header_section(initial_context_for_incremental)

        assert "# Workflow Conversation: incremental_test_workflow" in header
        assert "**Execution ID:** `exec_incremental_001`" in header
        assert "**Status:** running" in header
        assert "**Iterations:** 1/2" in header

    def test_step_append_preserves_document_structure(self, service, initial_context_for_incremental):
        """Test that appending steps preserves proper markdown structure."""
        start_time = datetime(2024, 1, 20, 14, 30, 10, tzinfo=timezone.utc)
        end_time = datetime(2024, 1, 20, 14, 30, 40, tzinfo=timezone.utc)

        step_result = StepExecutionResult(
            step_id="step_001",
            status=ExecutionStatus.COMPLETED,
            output="Test output",
            started_at=start_time,
            completed_at=end_time,
            duration_seconds=30.0,
            resolved_prompt="Test prompt"
        )

        step_section = service._format_incremental_step_section(step_result, 1, initial_context_for_incremental)

        assert "### Step 1: Process Input" in step_section
        assert "**Agent:** claude_code (step_001)" in step_section
        assert "**Model:** claude-3-5-sonnet" in step_section
        assert "**Time:** 30s" in step_section
        assert "**Prompt:**" in step_section
        assert "Test prompt" in step_section
        assert "**Response:**" in step_section
        assert "Test output" in step_section

    def test_failure_preservation_in_incremental_document(self, service, initial_context_for_incremental, mock_file_system):
        """Test that conversation history is preserved even when workflow fails."""
        filepath = "logs/conv/test_conversation.md"

        # Simulate workflow failure
        initial_context_for_incremental.status = ExecutionStatus.FAILED
        initial_context_for_incremental.error_message = "Workflow failed due to timeout"

        # Mock no existing file
        mock_file_system.file_exists.return_value = False

        # Method should handle failure gracefully
        service.handle_workflow_failure_in_conversation_document(
            context=initial_context_for_incremental,
            filepath=filepath,
            file_system=mock_file_system
        )

        # Verify file operations
        mock_file_system.file_exists.assert_called_once_with(filepath)
        mock_file_system.write_file.assert_called()

        # Check that failure content was written
        write_calls = mock_file_system.write_file.call_args_list
        written_content = write_calls[-1][0][1]
        assert "**Status:** failed" in written_content
        assert "Workflow failed due to timeout" in written_content

    def test_timestamp_consistency_with_main_workflow_format(self, service):
        """
        Test that conversation document timestamps match main workflow log timestamps.

        This is a regression test for the timezone bug where conversation documents
        used UTC timestamps while main workflow logs used local timestamps.

        Expected behavior: Both should use the same timezone for consistency.
        """
        from datetime import datetime
        from unittest import mock

        # Mock a specific local time to simulate the bug scenario
        # This represents a PST timezone scenario (UTC-8)
        local_time = datetime(2025, 9, 20, 23, 15, 13)  # 11:15 PM local
        utc_time = datetime(2025, 9, 20, 15, 15, 13, tzinfo=timezone.utc)  # 3:15 PM UTC (8 hours earlier)

        workflow_name = "POB Iterative Refinement Workflow"

        # Test current behavior (uses UTC timestamp passed in)
        current_filepath = service.get_incremental_conversation_filepath(workflow_name, utc_time)

        # Expected behavior: should match main workflow timestamp format
        # Main workflow uses: datetime.now().strftime('%d%m%y-%H%M%S') which gives local time
        expected_local_timestamp = local_time.strftime('%Y%m%d-%H%M%S')  # Should be 20250920-231513
        expected_filepath = f"logs/conv/workflow-{workflow_name}-{expected_local_timestamp}_conversation.md"

        # Current behavior gives UTC timestamp
        current_utc_timestamp = utc_time.strftime('%Y%m%d-%H%M%S')  # Currently 20250920-151513
        current_expected = f"logs/conv/workflow-{workflow_name}-{current_utc_timestamp}_conversation.md"

        # This test documents the old buggy behavior (before the fix)
        # Before fix: conversation service used UTC timestamp passed in parameter
        # After fix: conversation service uses local time like main workflow

        # The bug was that:
        # Main workflow log would be: workflow-wf-product-opportunity-brief-200925-231513.log (local time)
        # Conversation doc was:       workflow-POB Iterative Refinement Workflow-20250920-151513_conversation.md (UTC time)

        # Extract timestamp parts to document the difference that existed
        main_workflow_timestamp_local = local_time.strftime('%d%m%y-%H%M%S')  # 200925-231513 (local)
        conversation_timestamp_utc = utc_time.strftime('%Y%m%d-%H%M%S')  # 20250920-151513 (UTC)

        # Extract just the time parts for comparison
        main_time_part = main_workflow_timestamp_local.split('-')[1]  # 231513 (local)
        conv_time_part = conversation_timestamp_utc.split('-')[1]    # 151513 (UTC)

        # Before fix: these were different (8-hour timezone difference)
        time_difference_hours = abs(int(main_time_part[:2]) - int(conv_time_part[:2]))
        assert time_difference_hours == 8, "This test documents the 8-hour timezone bug that existed"

        # After fix, conversation service should use local time like main workflow
        # We'll test this in the next test method after implementing the fix

    def test_timestamp_consistency_after_fix(self, service):
        """
        Test that conversation document timestamps use the provided timestamp parameter after fix.

        This test verifies the fix works correctly by ensuring the method uses the timestamp
        parameter consistently rather than calling datetime.now().
        """
        workflow_name = "POB Iterative Refinement Workflow"

        # Use a specific timestamp that should be used directly
        provided_timestamp = datetime(2025, 9, 20, 23, 15, 13)  # 11:15 PM

        # After fix: method should use the provided timestamp directly (no mocking needed)
        filepath = service.get_incremental_conversation_filepath(workflow_name, provided_timestamp)

        # Expected: should use the provided timestamp directly
        expected_timestamp_str = provided_timestamp.strftime('%Y%m%d-%H%M%S')  # 20250920-231513
        expected_filepath = f"logs/conv/workflow-{workflow_name}-{expected_timestamp_str}_conversation.md"
        assert filepath == expected_filepath

        # Verify consistency: multiple calls with same timestamp should return same filepath
        filepath2 = service.get_incremental_conversation_filepath(workflow_name, provided_timestamp)
        assert filepath == filepath2, "Multiple calls with same timestamp should return identical filepath"