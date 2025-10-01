"""
Unit tests for US-011: Real-Time Conversation File Updates.

Tests the new real-time conversation update functionality that provides
immediate visibility into workflow execution progress.
"""

import pytest
from unittest.mock import Mock, MagicMock, patch
from datetime import datetime, timezone

from workflow_engine.domain.models.execution_context import WorkflowExecutionContext, StepExecutionResult, ExecutionStatus
from workflow_engine.domain.models.workflow import Workflow
from workflow_engine.domain.models.step import Step, AgentType
from workflow_engine.domain.services.conversation_markdown_service import ConversationMarkdownService, IncrementalMarkdownError


class TestConversationMarkdownServiceRealTimeUpdates:
    """Test real-time conversation update methods in ConversationMarkdownService."""

    @pytest.fixture
    def mock_file_system(self):
        """Mock file system for testing."""
        file_system = Mock()
        file_system.file_exists.return_value = True
        file_system.read_file.return_value = self._get_sample_initial_content()
        return file_system

    @pytest.fixture
    def conversation_service(self):
        """Create ConversationMarkdownService instance."""
        return ConversationMarkdownService()

    @pytest.fixture
    def sample_context(self):
        """Create sample WorkflowExecutionContext."""
        workflow = Mock()
        workflow.name = "test-workflow"

        context = Mock(spec=WorkflowExecutionContext)
        context.execution_id = "test-exec-123"
        context.workflow = workflow
        return context

    @pytest.fixture
    def sample_step(self):
        """Create sample Step object."""
        step = Mock()
        step.id = "test_step_1"
        step.name = "Test Step"
        step.agent = AgentType.CLAUDE_CLI
        step.model = "claude-3-sonnet"
        step.timeout = 600
        step.prompt = "This is a test prompt"
        step.context = None
        step.file_patterns = ["*.md", "*.txt"]
        return step

    @pytest.fixture
    def sample_step_result(self):
        """Create sample StepExecutionResult."""
        result = Mock(spec=StepExecutionResult)
        result.step_id = "test_step_1"
        result.status = ExecutionStatus.COMPLETED
        result.output = "This is the agent response"
        result.completed_at = datetime.now(timezone.utc)
        result.duration_seconds = 45.0
        result.error_message = None
        return result

    def _get_sample_initial_content(self):
        """Get sample initial conversation document content."""
        return """# Workflow Conversation: test-workflow

**Execution ID:** `test-exec-123`
**Started:** 2025-09-24 07:03:38 UTC
**Completed:** In progress
**Duration:** In progress
**Status:** running
**Iterations:** 1/5

## Conversation

*Workflow execution in progress...*

## Related Files
**Complete Log File:** [`workflow-test-240924-070338.log`](./workflow-test-240924-070338.log)"""

    def test_append_step_pre_execution_to_conversation_document(self, conversation_service, mock_file_system, sample_context, sample_step):
        """Test appending step pre-execution information to conversation document."""
        filepath = "logs/conv/test_conversation.md"
        step_number = 1

        conversation_service.append_step_pre_execution_to_conversation_document(
            context=sample_context,
            step=sample_step,
            step_number=step_number,
            filepath=filepath,
            file_system=mock_file_system
        )

        # Verify file operations
        mock_file_system.file_exists.assert_called_once_with(filepath)
        mock_file_system.read_file.assert_called_once_with(filepath)
        assert mock_file_system.write_file.call_count >= 1  # Atomic write may call multiple times

        # Verify content structure (get content from final write call)
        written_content = mock_file_system.write_file.call_args_list[-1][0][1]
        assert "### Step 1: Test Step" in written_content
        assert "AgentType.CLAUDE_CLI (test_step_1)" in written_content  # Updated expectation
        assert "**Model:** claude-3-sonnet" in written_content
        assert "**Timeout:** 600 seconds" in written_content
        assert "### Prompt Sent to Agent:" in written_content
        assert "This is a test prompt" in written_content
        assert "**Status:** 🔄 Executing..." in written_content
        assert "Pattern: *.md" in written_content
        assert "Pattern: *.txt" in written_content

    def test_update_step_post_execution_in_conversation_document(self, conversation_service, mock_file_system, sample_context, sample_step_result):
        """Test updating step with post-execution information."""
        # Set up mock file system with pre-execution content
        pre_execution_content = self._get_sample_initial_content() + """

### Step 1: Test Step
**Started:** 2025-09-24 07:03:38 UTC
**Agent:** claude_cli (test_step_1)
**Model:** claude-3-sonnet
**Timeout:** 600 seconds

### Prompt Sent to Agent:
```
This is a test prompt
```

**Context Files:**
- Pattern: *.md
- Pattern: *.txt

**Status:** 🔄 Executing...

---

## Related Files"""

        mock_file_system.read_file.return_value = pre_execution_content
        filepath = "logs/conv/test_conversation.md"
        step_number = 1

        conversation_service.update_step_post_execution_in_conversation_document(
            context=sample_context,
            step_result=sample_step_result,
            step_number=step_number,
            filepath=filepath,
            file_system=mock_file_system
        )

        # Verify file operations
        mock_file_system.file_exists.assert_called_once_with(filepath)
        mock_file_system.read_file.assert_called_once_with(filepath)
        assert mock_file_system.write_file.call_count >= 1  # Atomic write may call multiple times

        # Verify post-execution content added (get content from final write call)
        written_content = mock_file_system.write_file.call_args_list[-1][0][1]
        assert "**Completed:**" in written_content
        assert "**Duration:** 45s" in written_content
        assert "**Status:** ✅ Success" in written_content
        assert "### Agent Response:" in written_content
        assert "This is the agent response" in written_content
        assert "**Status:** 🔄 Executing..." not in written_content  # Should be replaced

    def test_format_step_pre_execution_section(self, conversation_service, sample_context, sample_step):
        """Test formatting of step pre-execution section."""
        step_number = 2

        section = conversation_service._format_step_pre_execution_section(
            step=sample_step,
            step_number=step_number,
            context=sample_context
        )

        assert "### Step 2: Test Step" in section
        assert "AgentType.CLAUDE_CLI (test_step_1)" in section  # Updated expectation
        assert "**Model:** claude-3-sonnet" in section
        assert "**Timeout:** 600 seconds" in section
        assert "### Prompt Sent to Agent:" in section
        assert "This is a test prompt" in section
        assert "**Context Files:**" in section
        assert "- Pattern: *.md" in section
        assert "- Pattern: *.txt" in section
        assert "**Status:** 🔄 Executing..." in section
        assert "---" in section

    def test_format_step_post_execution_section_success(self, conversation_service, sample_context, sample_step_result):
        """Test formatting of successful step post-execution section."""
        section = conversation_service._format_step_post_execution_section(
            step_result=sample_step_result,
            context=sample_context
        )

        assert "**Completed:**" in section
        assert "**Duration:** 45s" in section
        assert "**Status:** ✅ Success" in section
        assert "### Agent Response:" in section
        assert "This is the agent response" in section
        assert "---" in section

    def test_format_step_post_execution_section_failure(self, conversation_service, sample_context):
        """Test formatting of failed step post-execution section."""
        failed_result = Mock(spec=StepExecutionResult)
        failed_result.step_id = "test_step_1"
        failed_result.status = ExecutionStatus.FAILED
        failed_result.output = None
        failed_result.completed_at = datetime.now(timezone.utc)
        failed_result.duration_seconds = 30.0
        failed_result.error_message = "Agent execution failed due to timeout"

        section = conversation_service._format_step_post_execution_section(
            step_result=failed_result,
            context=sample_context
        )

        assert "**Completed:**" in section
        assert "**Duration:** 30s" in section
        assert "**Status:** ❌ Failed" in section
        assert "### Agent Response:" in section
        assert "**Error:** Agent execution failed due to timeout" in section

    def test_insert_step_section_before_related_files(self, conversation_service):
        """Test inserting step section before related files section."""
        existing_content = """# Workflow

## Conversation

*Workflow execution in progress...*

## Related Files
**Complete Log File:** test.log"""

        step_section = """### Step 1: Test
**Status:** 🔄 Executing..."""

        updated_content = conversation_service._insert_step_section_before_related_files(
            existing_content, step_section
        )

        # Verify step section is inserted before related files
        assert "### Step 1: Test" in updated_content
        assert updated_content.index("### Step 1: Test") < updated_content.index("## Related Files")

    def test_update_step_section_with_post_execution(self, conversation_service):
        """Test updating existing step section with post-execution information."""
        existing_content = """# Workflow

## Conversation

### Step 1: Test Step
**Started:** 2025-09-24 07:03:38 UTC
**Agent:** claude_cli (test_step_1)

### Prompt Sent to Agent:
```
Test prompt
```

**Status:** 🔄 Executing...

---

## Related Files"""

        post_execution_section = """
**Completed:** 2025-09-24 07:04:23 UTC
**Duration:** 45s
**Status:** ✅ Success

### Agent Response:
```
Test response
```

---"""

        updated_content = conversation_service._update_step_section_with_post_execution(
            existing_content, 1, post_execution_section
        )

        # Verify executing status is replaced with completion info
        assert "**Status:** 🔄 Executing..." not in updated_content
        assert "**Completed:** 2025-09-24 07:04:23 UTC" in updated_content
        assert "**Status:** ✅ Success" in updated_content
        assert "### Agent Response:" in updated_content

    def test_pre_execution_append_file_not_exists_error(self, conversation_service, sample_context, sample_step):
        """Test error handling when conversation file doesn't exist for pre-execution append."""
        mock_file_system = Mock()
        mock_file_system.file_exists.return_value = False

        with pytest.raises(IncrementalMarkdownError) as exc_info:
            conversation_service.append_step_pre_execution_to_conversation_document(
                context=sample_context,
                step=sample_step,
                step_number=1,
                filepath="nonexistent.md",
                file_system=mock_file_system
            )

        assert "Conversation document does not exist for step pre-execution append" in str(exc_info.value)

    def test_post_execution_update_file_not_exists_error(self, conversation_service, sample_context, sample_step_result):
        """Test error handling when conversation file doesn't exist for post-execution update."""
        mock_file_system = Mock()
        mock_file_system.file_exists.return_value = False

        with pytest.raises(IncrementalMarkdownError) as exc_info:
            conversation_service.update_step_post_execution_in_conversation_document(
                context=sample_context,
                step_result=sample_step_result,
                step_number=1,
                filepath="nonexistent.md",
                file_system=mock_file_system
            )

        assert "Conversation document does not exist for step post-execution update" in str(exc_info.value)

    def test_format_pre_execution_with_context_system(self, conversation_service, sample_context):
        """Test formatting pre-execution section with new context system."""
        step = Mock()
        step.id = "context_step"
        step.name = "Context Step"
        step.agent = AgentType.CLAUDE_CLI
        step.model = "claude-3-sonnet"
        step.timeout = 300
        step.prompt = "Process with context"
        step.context = Mock()
        step.context.format = "yaml"
        step.context.content = "key: value"
        step.file_patterns = None

        section = conversation_service._format_step_pre_execution_section(
            step=step,
            step_number=1,
            context=sample_context
        )

        assert "### Step 1: Context Step" in section
        assert "Process with context" in section
        assert "**Context Files:**" in section
        assert "Context processing enabled" in section

    def test_format_pre_execution_without_context_or_patterns(self, conversation_service, sample_context):
        """Test formatting pre-execution section without context files or patterns."""
        step = Mock()
        step.id = "simple_step"
        step.name = "Simple Step"
        step.agent = AgentType.CLAUDE_CLI
        step.model = "claude-3-sonnet"
        step.timeout = 300
        step.prompt = "Simple prompt"
        step.context = None
        step.file_patterns = None

        section = conversation_service._format_step_pre_execution_section(
            step=step,
            step_number=1,
            context=sample_context
        )

        assert "### Step 1: Simple Step" in section
        assert "Simple prompt" in section
        assert "**Context Files:**" not in section

    def test_handle_step_with_none_values(self, conversation_service, sample_context):
        """Test handling steps with None values for optional attributes."""
        minimal_step = Mock()
        minimal_step.id = "minimal_step"
        minimal_step.name = None  # This will be None, fallback to id
        minimal_step.timeout = None
        minimal_step.prompt = None
        minimal_step.agent = 'unknown'
        minimal_step.model = 'unknown'
        minimal_step.context = None
        minimal_step.file_patterns = None

        section = conversation_service._format_step_pre_execution_section(
            step=minimal_step,
            step_number=1,
            context=sample_context
        )

        assert "### Step 1:" in section  # Will use getattr fallback logic
        assert "**Timeout:** None seconds" in section
        assert "No prompt available" in section