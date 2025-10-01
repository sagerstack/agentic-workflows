"""
Test for the conversation finalization bug where metrics overwrite conversation content.

This test reproduces the specific bug where the final conversation file contains
only metrics tables instead of preserving the actual conversation content.
"""
import pytest
from datetime import datetime, timezone
from unittest.mock import Mock

from workflow_engine.domain.services.conversation_markdown_service import ConversationMarkdownService
from workflow_engine.domain.models.execution_context import WorkflowExecutionContext, IterationResult, ExecutionStatus, StepExecutionResult
from workflow_engine.domain.models.workflow import Workflow, WorkflowSettings, ExecutionMode, WorkflowInput


@pytest.fixture
def mock_file_system():
    """Create a mock file system for testing."""
    return Mock()


@pytest.fixture
def sample_context_with_content():
    """Create a sample execution context with actual conversation content."""
    from workflow_engine.domain.models.step import Step, AgentType

    workflow = Workflow(
        name="Test Conversation Workflow",
        inputs=[
            WorkflowInput(name="test_input", value="test value")
        ],
        settings=WorkflowSettings(
            execution_mode=ExecutionMode.SINGLE,
            max_iterations=1,
            max_duration=300
        ),
        steps=[
            Step(
                id="test_step_1",
                name="Test Step 1",
                agent=AgentType.CLAUDE_CLI,
                prompt="Test prompt for step 1",
                model="claude-3-sonnet"
            ),
            Step(
                id="test_step_2",
                name="Test Step 2",
                agent=AgentType.CURSOR_CLI,
                prompt="Test prompt for step 2",
                model="auto"
            )
        ]
    )

    # Create step results with actual output
    step_result_1 = StepExecutionResult(
        step_id="test_step_1",
        output="This is the response from step 1 with detailed content about the task.",
        status=ExecutionStatus.COMPLETED,
        started_at=datetime(2025, 9, 24, 10, 0, 0, tzinfo=timezone.utc),
        completed_at=datetime(2025, 9, 24, 10, 1, 30, tzinfo=timezone.utc),
        duration_seconds=90.0,
        resolved_prompt="Test prompt for step 1 with resolved variables"
    )

    step_result_2 = StepExecutionResult(
        step_id="test_step_2",
        output="This is the response from step 2 with additional analysis and recommendations.",
        status=ExecutionStatus.COMPLETED,
        started_at=datetime(2025, 9, 24, 10, 1, 45, tzinfo=timezone.utc),
        completed_at=datetime(2025, 9, 24, 10, 3, 0, tzinfo=timezone.utc),
        duration_seconds=75.0,
        resolved_prompt="Test prompt for step 2 with resolved variables"
    )

    # Create iteration result
    iteration_result = IterationResult(
        iteration_number=1,
        step_results=[step_result_1, step_result_2],
        status=ExecutionStatus.COMPLETED,
        started_at=datetime(2025, 9, 24, 10, 0, 0, tzinfo=timezone.utc),
        completed_at=datetime(2025, 9, 24, 10, 3, 0, tzinfo=timezone.utc),
        duration_seconds=180.0
    )

    context = WorkflowExecutionContext(
        execution_id="test-execution-123",
        workflow=workflow,
        status=ExecutionStatus.COMPLETED,
        global_context={"test_input": "test value"},
        started_at=datetime(2025, 9, 24, 10, 0, 0, tzinfo=timezone.utc),
        completed_at=datetime(2025, 9, 24, 10, 3, 0, tzinfo=timezone.utc),
        iteration_results=[iteration_result]
    )

    context._current_iteration = 1

    return context


@pytest.fixture
def conversation_service():
    """Create a conversation markdown service."""
    return ConversationMarkdownService()


class TestConversationFinalizationBug:
    """Test class for reproducing and fixing the conversation finalization bug."""

    def test_finalize_conversation_document_preserves_existing_conversation_content(
        self, conversation_service, mock_file_system, sample_context_with_content
    ):
        """
        Test that finalization preserves existing conversation content instead of overwriting it.

        This test reproduces the bug where the final conversation file contains only metrics
        instead of preserving the actual prompts and responses that were incrementally added.
        """
        # Simulate existing conversation content that was built up during real-time updates
        existing_conversation_content = """# Workflow Conversation: Test Conversation Workflow

**Execution ID:** `test-execution-123`
**Started:** 2025-09-24 10:00:00 UTC
**Completed:** In progress
**Duration:** In progress
**Status:** running
**Iterations:** 1/1

## Conversation

*Workflow execution in progress...*

### Step 1: Test Step 1
**Started:** 2025-09-24 10:00:00 UTC
**Agent:** claude_cli (test_step_1)
**Model:** claude-3-sonnet
**Timeout:** 600 seconds

### Prompt Sent to Agent:
```
Test prompt for step 1 with resolved variables
```

**Status:** 🔄 Executing...

---

**Completed:** 2025-09-24 10:01:30 UTC
**Duration:** 90s
**Status:** ✅ Success

### Agent Response:
```
This is the response from step 1 with detailed content about the task.
```

---

### Step 2: Test Step 2
**Started:** 2025-09-24 10:01:45 UTC
**Agent:** cursor_cli (test_step_2)
**Model:** auto
**Timeout:** 600 seconds

### Prompt Sent to Agent:
```
Test prompt for step 2 with resolved variables
```

**Status:** 🔄 Executing...

---

**Completed:** 2025-09-24 10:03:00 UTC
**Duration:** 75s
**Status:** ✅ Success

### Agent Response:
```
This is the response from step 2 with additional analysis and recommendations.
```

---

## Related Files
**Complete Log File:** [`test.log.ndjson`](./test.log.ndjson)"""

        # Set up mock file system to return the existing conversation content
        mock_file_system.file_exists.return_value = True
        mock_file_system.read_file.return_value = existing_conversation_content

        filepath = "logs/conv/test_conversation.md"
        log_filename = "test.log.ndjson"

        # Call finalize_conversation_document
        conversation_service.finalize_conversation_document(
            context=sample_context_with_content,
            filepath=filepath,
            log_filename=log_filename,
            file_system=mock_file_system
        )

        # Verify file operations
        mock_file_system.file_exists.assert_called_once_with(filepath)
        mock_file_system.read_file.assert_called_once_with(filepath)

        # Get the final written content (last call to write_file is the actual file)
        assert mock_file_system.write_file.call_count >= 1, "write_file should be called at least once"
        final_call_args = mock_file_system.write_file.call_args_list[-1]  # Get the last call
        final_filepath = final_call_args[0][0]
        written_content = final_call_args[0][1]

        # Ensure the final write is to the correct file (not temp file)
        assert final_filepath == filepath, f"Expected final write to {filepath}, got {final_filepath}"

        # CRITICAL ASSERTIONS: The conversation content must be preserved

        # 1. Must contain the actual conversation prompts
        assert "Test prompt for step 1 with resolved variables" in written_content, \
            "Finalization should preserve the actual prompts from conversation"
        assert "Test prompt for step 2 with resolved variables" in written_content, \
            "Finalization should preserve the actual prompts from conversation"

        # 2. Must contain the actual agent responses
        assert "This is the response from step 1 with detailed content about the task." in written_content, \
            "Finalization should preserve the actual agent responses from conversation"
        assert "This is the response from step 2 with additional analysis and recommendations." in written_content, \
            "Finalization should preserve the actual agent responses from conversation"

        # 3. Must contain the step execution details
        assert "**Agent:** claude_cli (test_step_1)" in written_content, \
            "Finalization should preserve agent details from conversation"
        assert "**Agent:** cursor_cli (test_step_2)" in written_content, \
            "Finalization should preserve agent details from conversation"
        assert "**Duration:** 90s" in written_content, \
            "Finalization should preserve step duration from conversation"
        assert "**Duration:** 75s" in written_content, \
            "Finalization should preserve step duration from conversation"

        # 4. Must contain metrics tables (appended, not replacing)
        assert "## Conversation Metrics" in written_content, \
            "Finalization should add metrics section"
        assert "### Overall Workflow" in written_content, \
            "Finalization should add overall workflow metrics"
        assert "### Agent Performance" in written_content, \
            "Finalization should add agent performance metrics"
        assert "### Step-by-Step Breakdown" in written_content, \
            "Finalization should add step breakdown metrics"

        # 5. Must have updated header with final status
        assert "**Status:** completed" in written_content, \
            "Finalization should update status to completed"
        assert "**Completed:** 2025-09-24 10:03:00 UTC" in written_content, \
            "Finalization should update completion timestamp"
        # Note: Duration may be N/A if context.duration_seconds is None - that's OK for this test

        # 6. Structure should be: Header -> Conversation -> Metrics -> Related Files
        # Find the positions of each section
        conversation_pos = written_content.find("## Conversation")
        metrics_pos = written_content.find("## Conversation Metrics")
        related_files_pos = written_content.find("## Related Files")

        # Verify correct ordering
        assert conversation_pos < metrics_pos, \
            "Conversation section must come before metrics"
        assert metrics_pos < related_files_pos, \
            "Metrics section must come before related files"

        # Verify conversation content is between conversation header and metrics
        conversation_section = written_content[conversation_pos:metrics_pos]
        assert "Test prompt for step 1 with resolved variables" in conversation_section, \
            "Conversation content must be in the conversation section, not overwritten by metrics"


    def test_finalize_conversation_document_handles_missing_incremental_content(
        self, conversation_service, mock_file_system, sample_context_with_content
    ):
        """
        Test that finalization handles cases where incremental conversation content is missing.

        In this case, it should fall back to generating the full conversation from context.
        """
        # Simulate missing conversation file
        mock_file_system.file_exists.return_value = False

        filepath = "logs/conv/test_conversation.md"
        log_filename = "test.log.ndjson"

        # Call finalize_conversation_document
        conversation_service.finalize_conversation_document(
            context=sample_context_with_content,
            filepath=filepath,
            log_filename=log_filename,
            file_system=mock_file_system
        )

        # Should generate a full conversation document (atomic write makes 2 calls)
        assert mock_file_system.write_file.call_count >= 1, "write_file should be called at least once"
        final_call_args = mock_file_system.write_file.call_args_list[-1]  # Get the last call
        written_content = final_call_args[0][1]

        # Should contain full conversation with prompts and responses
        assert "## Conversation" in written_content
        assert "Test prompt for step 1" in written_content
        assert "Test prompt for step 2" in written_content
        assert "This is the response from step 1" in written_content
        assert "This is the response from step 2" in written_content
        assert "## Conversation Metrics" in written_content


    def test_finalize_conversation_document_with_incomplete_step_content(
        self, conversation_service, mock_file_system, sample_context_with_content
    ):
        """
        Test finalization when existing file has incomplete step content (headers but no responses).

        This simulates the actual bug scenario where pre-execution info exists but post-execution updates failed.
        """
        # Simulate conversation content with only step headers (the actual bug scenario)
        incomplete_conversation_content = """# Workflow Conversation: Test Conversation Workflow

**Execution ID:** `test-execution-123`
**Started:** 2025-09-24 10:00:00 UTC
**Completed:** In progress
**Duration:** In progress
**Status:** running
**Iterations:** 1/1

## Conversation

### Step 1: Test Step 1
**Started:** 2025-09-24 10:00:00 UTC
**Agent:** claude_cli (test_step_1)
**Model:** claude-3-sonnet
**Timeout:** 600 seconds

### Step 2: Test Step 2
**Started:** 2025-09-24 10:01:45 UTC
**Agent:** cursor_cli (test_step_2)
**Model:** auto
**Timeout:** 600 seconds

## Related Files
**Complete Log File:** [`test.log.ndjson`](./test.log.ndjson)"""

        mock_file_system.file_exists.return_value = True
        mock_file_system.read_file.return_value = incomplete_conversation_content

        filepath = "logs/conv/test_conversation.md"
        log_filename = "test.log.ndjson"

        # Call finalize_conversation_document
        conversation_service.finalize_conversation_document(
            context=sample_context_with_content,
            filepath=filepath,
            log_filename=log_filename,
            file_system=mock_file_system
        )

        # Get the written content (last call due to atomic write)
        final_call_args = mock_file_system.write_file.call_args_list[-1]  # Get the last call
        written_content = final_call_args[0][1]

        # Should complete the conversation with missing prompts and responses from context
        assert "Test prompt for step 1" in written_content, \
            "Should add missing prompts from execution context"
        assert "Test prompt for step 2" in written_content, \
            "Should add missing prompts from execution context"
        assert "This is the response from step 1" in written_content, \
            "Should add missing responses from execution context"
        assert "This is the response from step 2" in written_content, \
            "Should add missing responses from execution context"

        # Should preserve existing step headers
        assert "**Agent:** claude_cli (test_step_1)" in written_content
        assert "**Agent:** cursor_cli (test_step_2)" in written_content

        # Should add metrics
        assert "## Conversation Metrics" in written_content