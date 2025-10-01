import pytest
from pydantic import ValidationError
from workflow_engine.domain.models.step import Step, AgentType
from workflow_engine.domain.models.workflow import Workflow, WorkflowInput, WorkflowSettings, ExecutionMode, DurationType


class TestStepModel:
    def test_step_creation(self):
        step = Step(
            id="test_step",
            name="Test Step",
            prompt="/prompts/test.md",
            agent=AgentType.GEMINI_CLI,
            model="gemini-pro",
        )
        assert step.id == "test_step"
        assert step.agent == AgentType.GEMINI_CLI
        assert step.timeout == 300  # Default value

    def test_step_with_optional_fields(self):
        step = Step(
            id="test_step",
            name="Test Step",
            prompt="/prompts/test.md",
            agent=AgentType.CLAUDE_CODE,
            model="claude-3-opus",
            timeout=600,
            color="blue",
            mcp_server_file="/mcp.json",
            file_patterns=["*.py"],
            file_search_dir="/src",
        )
        assert step.timeout == 600
        assert step.color == "blue"
        assert step.mcp_server_file == "/mcp.json"
        assert step.file_patterns == ["*.py"]
        assert step.file_search_dir == "/src"

    def test_step_invalid_timeout(self):
        with pytest.raises(ValidationError):
            Step(
                id="test_step",
                name="Test Step",
                prompt="/prompts/test.md",
                agent=AgentType.GEMINI_CLI,
                model="gemini-pro",
                timeout=0,
            )

    def test_step_missing_required_fields(self):
        with pytest.raises(ValidationError):
            Step(id="test_step", name="Test Step")


class TestWorkflowModel:
    def test_workflow_creation(self):
        step = Step(
            id="test_step",
            name="Test Step",
            prompt="/prompts/test.md",
            agent=AgentType.GEMINI_CLI,
            model="gemini-pro",
        )
        workflow = Workflow(
            name="My Test Workflow",
            inputs=[WorkflowInput(name="arg1", value="test_value")],
            settings=WorkflowSettings(execution_mode=ExecutionMode.SINGLE),
            steps=[step],
        )
        assert workflow.name == "My Test Workflow"
        assert workflow.settings.execution_mode == ExecutionMode.SINGLE
        assert len(workflow.steps) == 1
        assert workflow.steps[0].id == "test_step"

    def test_workflow_default_settings(self):
        workflow = Workflow(
            name="Default Settings Workflow",
            inputs=[],
            settings=WorkflowSettings(execution_mode=ExecutionMode.LOOP),
            steps=[],
        )
        assert workflow.settings.max_iterations == 5
        assert workflow.settings.max_duration == 7200
        assert workflow.settings.max_duration_type == DurationType.SECONDS

    def test_workflow_invalid_settings(self):
        with pytest.raises(ValidationError):
            Workflow(
                name="Invalid Settings",
                inputs=[],
                settings=WorkflowSettings(
                    execution_mode=ExecutionMode.LOOP, max_iterations=0
                ),
                steps=[],
            )

    def test_workflow_missing_steps(self):
        with pytest.raises(ValidationError):
            Workflow(
                name="Missing Steps",
                inputs=[],
                settings=WorkflowSettings(execution_mode=ExecutionMode.SINGLE),
            )
