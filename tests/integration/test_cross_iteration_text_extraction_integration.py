"""
Integration test for cross-iteration text extraction fix.

This test verifies that the text extraction fix works in an actual workflow execution
with real agents and validation services.
"""

import pytest
import tempfile
import os
from pathlib import Path
from unittest.mock import Mock, AsyncMock, MagicMock

from workflow_engine.application.use_cases.execute_workflow import ExecuteWorkflowUseCase
from workflow_engine.application.services import WorkflowParser, AgentFactory, FileSystem
from workflow_engine.domain.services.variable_substitution_service import VariableSubstitutionService
from workflow_engine.domain.services.iteration_management_service import IterationManagementService
from workflow_engine.domain.services.output_validation_service import OutputValidationService, ValidationResult
from workflow_engine.domain.services.file_processing_service import FileProcessingService
from workflow_engine.domain.services.metrics_service import MetricsService
from workflow_engine.domain.services.timeout_management_service import TimeoutManagementService
from workflow_engine.domain.services.conversation_markdown_service import ConversationMarkdownService


class MockAgent:
    """Mock agent that returns ValidationResult objects like real agents do."""

    def __init__(self, agent_type: str):
        self.agent_type = agent_type

    async def health_check(self) -> bool:
        return True

    async def execute_step(self, step, context=None, files=None):
        """Simulate agent execution that returns text content."""
        if step.id == "cursor_step":
            return 'The ship\'s AI, ARIA, suddenly chimed in with an urgent alert: "Captain, I\'m detecting a massive energy signature emanating from that structure—it\'s reading at levels that would require the power output of an entire star."'
        elif step.id == "claude_step":
            # This should receive clean text from cursor_step.output, not corrupted ValidationResult
            prompt = step.prompt
            if "Previous story contribution:" in prompt and "massive energy signature" in prompt:
                return 'Elena\'s heart raced as she realized the implications, but before she could respond, the mysterious object began transmitting a complex mathematical sequence directly to their communication array.'
            else:
                # This would indicate the bug - corrupted input
                return f'ERROR: Received corrupted input in prompt: {prompt[:100]}...'


@pytest.fixture
def workflow_yaml_content():
    """Simple workflow YAML for testing cross-iteration text extraction."""
    return """
name: test-cross-iteration-story
description: Test cross-iteration text extraction with story continuation

inputs: []

settings:
  execution_mode: loop
  max_iterations: 2
  max_duration: 5
  max_duration_type: minutes

steps:
  - id: cursor_step
    name: Initial Story
    agent: cursor_cli
    model: auto
    prompt: |
      Write the first paragraph of a space exploration story. Be creative and descriptive.

  - id: claude_step
    name: Story Continuation
    agent: claude_cli
    model: sonnet
    prompt: |
      Previous story contribution: "${cursor_step.output}"

      Continue this story with the next paragraph. Make sure to build on the previous content.
"""


@pytest.fixture
def temp_workflow_file(workflow_yaml_content):
    """Create a temporary workflow file."""
    with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
        f.write(workflow_yaml_content)
        temp_path = f.name

    yield temp_path

    # Cleanup
    os.unlink(temp_path)


@pytest.fixture
def mock_services():
    """Create mock services for the ExecuteWorkflowUseCase."""
    services = {}

    # File system mock
    services['file_system'] = Mock(spec=FileSystem)

    # Workflow parser mock
    services['workflow_parser'] = Mock(spec=WorkflowParser)

    # Agent factory mock
    services['agent_factory'] = Mock(spec=AgentFactory)
    services['agent_factory'].create_agent.side_effect = lambda agent_type: MockAgent(str(agent_type))

    # Variable substitution service - use real one for proper testing
    services['variable_substitution_service'] = VariableSubstitutionService(debug=True)

    # Other services with appropriate mocks
    services['iteration_management_service'] = Mock(spec=IterationManagementService)
    services['file_processing_service'] = Mock(spec=FileProcessingService)
    services['metrics_service'] = Mock(spec=MetricsService)
    services['timeout_management_service'] = Mock(spec=TimeoutManagementService)
    services['conversation_markdown_service'] = Mock(spec=ConversationMarkdownService)

    # Real output validation service to test ValidationResult handling
    services['output_validation_service'] = OutputValidationService()

    return services


class TestCrossIterationTextExtractionIntegration:
    """Integration tests for cross-iteration text extraction fix."""

    @pytest.mark.asyncio
    async def test_cross_iteration_text_extraction_with_real_services(self, temp_workflow_file, workflow_yaml_content, mock_services):
        """Test that cross-iteration text extraction works with real service integration."""

        # Setup file system mock to return workflow content
        mock_services['file_system'].read_file.return_value = workflow_yaml_content

        # Setup workflow parser to parse the workflow
        from workflow_engine.infrastructure.parsers.yaml_parser import YamlParser
        real_parser = YamlParser()
        workflow = real_parser.parse(workflow_yaml_content)
        mock_services['workflow_parser'].parse.return_value = workflow

        # Setup iteration management service to allow 2 iterations
        decision_mock = Mock()
        decision_mock.should_continue = True
        decision_mock.reason = Mock()
        decision_mock.reason.value = "CONTINUE"

        # First call: start iteration 1
        # Second call: start iteration 2
        # Third call: stop after iteration 2
        mock_services['iteration_management_service'].should_start_next_iteration.side_effect = [
            decision_mock,  # Allow iteration 1
            decision_mock,  # Allow iteration 2
            Mock(should_continue=False, reason=Mock(value="MAX_ITERATIONS_REACHED"))  # Stop after 2
        ]

        # Setup timeout management
        timeout_result = Mock()
        timeout_result.timed_out = False
        mock_services['timeout_management_service'].check_workflow_timeout.return_value = timeout_result

        # Setup metrics service
        mock_services['metrics_service'].track_workflow_start = Mock()
        mock_services['metrics_service'].track_workflow_end = Mock()
        mock_services['metrics_service'].track_iteration_start = Mock()
        mock_services['metrics_service'].track_step_start = Mock()
        mock_services['metrics_service'].track_step_end = Mock()

        # Create the use case
        use_case = ExecuteWorkflowUseCase(**mock_services)

        # Execute the workflow
        context = await use_case.execute(temp_workflow_file)

        # Verify execution completed successfully
        assert context.status.value == "completed"
        assert context.current_iteration == 2

        # Verify both iterations were executed
        assert len(context.iteration_results) == 2

        # Check iteration 1 results
        iteration_1 = context.iteration_results[0]
        assert iteration_1.status.value == "completed"
        assert len(iteration_1.step_results) == 2

        cursor_step_1 = next(r for r in iteration_1.step_results if r.step_id == "cursor_step")
        claude_step_1 = next(r for r in iteration_1.step_results if r.step_id == "claude_step")

        assert cursor_step_1.status.value == "completed"
        assert claude_step_1.status.value == "completed"

        # Check that the cursor step output is a ValidationResult (due to output validation)
        cursor_output_1 = cursor_step_1.output
        assert hasattr(cursor_output_1, 'validated_output') or hasattr(cursor_output_1, 'sanitized_output')

        # Check iteration 2 results
        iteration_2 = context.iteration_results[1]
        assert iteration_2.status.value == "completed"
        assert len(iteration_2.step_results) == 2

        cursor_step_2 = next(r for r in iteration_2.step_results if r.step_id == "cursor_step")
        claude_step_2 = next(r for r in iteration_2.step_results if r.step_id == "claude_step")

        assert cursor_step_2.status.value == "completed"
        assert claude_step_2.status.value == "completed"

        # The critical test: claude_step in iteration 2 should have received clean text,
        # not corrupted ValidationResult objects from iteration 1
        claude_output_2 = claude_step_2.output

        # Extract the actual text content
        if hasattr(claude_output_2, 'validated_output'):
            claude_text_2 = claude_output_2.validated_output
        elif hasattr(claude_output_2, 'sanitized_output'):
            claude_text_2 = claude_output_2.sanitized_output
        else:
            claude_text_2 = str(claude_output_2)

        # The key assertion: Claude's response should indicate it received clean text
        assert "ERROR: Received corrupted input" not in claude_text_2
        assert "Elena's heart raced" in claude_text_2  # Expected continuation

        # Additional verification: check that the resolved prompt contained clean text
        claude_resolved_prompt_2 = claude_step_2.resolved_prompt
        assert "massive energy signature" in claude_resolved_prompt_2
        assert "ValidationResult" not in claude_resolved_prompt_2
        assert "is_valid=True" not in claude_resolved_prompt_2

        print(f"SUCCESS: Claude step 2 received clean text and produced proper continuation")
        print(f"Claude output 2: {claude_text_2}")
        print(f"Claude resolved prompt 2: {claude_resolved_prompt_2}")

    @pytest.mark.asyncio
    async def test_text_extraction_method_handles_validation_results(self, mock_services):
        """Test that the _extract_text_from_agent_output method works with ValidationResult objects."""

        use_case = ExecuteWorkflowUseCase(**mock_services)

        # Test direct ValidationResult object
        validation_result = ValidationResult(
            is_valid=True,
            validated_output='Clean text from ValidationResult',
            sanitized_output='Sanitized text',
            warnings=[],
            errors=[],
            metadata={}
        )

        extracted = use_case._extract_text_from_agent_output(validation_result)
        assert extracted == 'Clean text from ValidationResult'

        # Test ValidationResult with None validated_output
        validation_result_none = ValidationResult(
            is_valid=False,
            validated_output=None,
            sanitized_output='Sanitized fallback text',
            warnings=[],
            errors=['Some validation error'],
            metadata={}
        )

        extracted_none = use_case._extract_text_from_agent_output(validation_result_none)
        assert extracted_none == 'Sanitized fallback text'


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])