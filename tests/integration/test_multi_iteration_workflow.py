"""Integration tests for multi-iteration workflow execution with file processing."""

import asyncio
import tempfile
import pytest
from pathlib import Path
from datetime import datetime, timezone
from typing import Dict, Any, List

from workflow_engine.application.use_cases.execute_workflow import ExecuteWorkflowUseCase
from workflow_engine.domain.models.workflow import Workflow, WorkflowSettings, ExecutionMode, DurationType
from workflow_engine.domain.models.step import Step, AgentType, StepOutput, OutputType
from workflow_engine.domain.models.execution_context import WorkflowExecutionContext, ExecutionStatus
from workflow_engine.domain.services.variable_substitution_service import VariableSubstitutionService
from workflow_engine.domain.services.iteration_management_service import IterationManagementService
from workflow_engine.domain.services.output_validation_service import OutputValidationService
from workflow_engine.domain.services.file_processing_service import FileProcessingService
from workflow_engine.domain.services.metrics_service import MetricsService
from workflow_engine.domain.services.timeout_management_service import TimeoutManagementService
from workflow_engine.infrastructure.parsers.yaml_parser import YamlParser
from workflow_engine.infrastructure.agents.agent_factory_adapter import AgentFactoryAdapter
from workflow_engine.infrastructure.file_system.file_system_adapter import FileSystemAdapter


class MockAgent:
    """Mock agent for testing."""

    def __init__(self, agent_type: str):
        self.agent_type = agent_type
        self._execution_count = 0

    async def execute_step(self, step: Step, context: Dict[str, Any], files: List[Path] = None) -> Dict[str, Any]:
        """Mock step execution."""
        self._execution_count += 1

        # Simulate slow execution for timeout testing
        if step.id == "slow_step":
            await asyncio.sleep(0.5)  # Half second delay per step to trigger timeout

        # Simulate different outputs based on step and iteration
        if step.id == "generator":
            output = f"Generated content for {step.id} - execution {self._execution_count}"
            if step.has_file_outputs:
                # Create a mock file for file output validation
                output_dir = Path(context.get('output_directory', '.'))
                test_file = output_dir / f"generated_{self._execution_count}.txt"
                test_file.write_text(f"Mock generated file content - {self._execution_count}")
        else:
            output = f"Processed content for {step.id} - execution {self._execution_count}"

        return {
            "success": True,
            "output": output,
            "error": None,
            "metadata": {
                "agent_type": self.agent_type,
                "execution_count": self._execution_count
            }
        }

    async def health_check(self) -> bool:
        """Mock health check."""
        return True

    def is_available(self) -> bool:
        """Mock availability check."""
        return True


class MockAgentFactory:
    """Mock agent factory for testing."""

    def create_agent(self, agent_type):
        """Create mock agent."""
        # Handle both AgentType enum and string values
        if hasattr(agent_type, 'value'):
            return MockAgent(agent_type.value)
        else:
            return MockAgent(str(agent_type))


@pytest.fixture
def temp_dir():
    """Create temporary directory for testing."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        yield Path(tmp_dir)


@pytest.fixture
def file_system():
    """File system adapter for testing."""
    return FileSystemAdapter()


@pytest.fixture
def workflow_parser():
    """YAML workflow parser for testing."""
    return YamlParser()


@pytest.fixture
def mock_agent_factory():
    """Mock agent factory for testing."""
    return MockAgentFactory()


@pytest.fixture
def domain_services():
    """Create domain services for testing."""
    return {
        'variable_substitution': VariableSubstitutionService(),
        'iteration_management': IterationManagementService(),
        'output_validation': OutputValidationService(),
        'file_processing': FileProcessingService(),
        'metrics': MetricsService(),
        'timeout_management': TimeoutManagementService()
    }


@pytest.fixture
def execute_workflow_use_case(
    workflow_parser,
    mock_agent_factory,
    file_system,
    domain_services
):
    """Create ExecuteWorkflowUseCase for testing."""
    return ExecuteWorkflowUseCase(
        workflow_parser=workflow_parser,
        agent_factory=mock_agent_factory,
        file_system=file_system,
        variable_substitution_service=domain_services['variable_substitution'],
        iteration_management_service=domain_services['iteration_management'],
        output_validation_service=domain_services['output_validation'],
        file_processing_service=domain_services['file_processing'],
        metrics_service=domain_services['metrics'],
        timeout_management_service=domain_services['timeout_management']
    )


@pytest.mark.asyncio
async def test_multi_iteration_workflow_execution(execute_workflow_use_case, temp_dir, file_system):
    """Test complete multi-iteration workflow execution."""

    # Create test workflow YAML
    workflow_yaml = """
name: "Multi-Iteration Test Workflow"
inputs:
  - name: "story"
    value: "test story"
  - name: "context"
    value: "test context"

settings:
  execution_mode: "loop"
  max_iterations: 3
  max_duration: 300
  max_duration_type: "seconds"

steps:
  - id: "generator"
    name: "Content Generator"
    prompt: "Generate content for {story} with context {context}. Previous: {processor.output}"
    agent: "claude_code"
    model: "sonnet"
    outputs:
      - type: "raw-text"
        required: true
        description: "Generated content"
      - type: "file"
        pattern: "generated_*.txt"
        required: false
        description: "Generated files"

  - id: "processor"
    name: "Content Processor"
    prompt: "Process the generated content: {generator.output}"
    agent: "gemini_cli"
    model: "gemini-pro"
    outputs:
      - type: "raw-text"
        required: true
        description: "Processed content"
"""

    # Write workflow to temp file
    workflow_path = temp_dir / "test_workflow.yaml"
    file_system.write_file(str(workflow_path), workflow_yaml)

    # Execute workflow
    context = await execute_workflow_use_case.execute(
        workflow_path=str(workflow_path),
        initial_context={"output_directory": str(temp_dir)}
    )

    # Verify execution results
    assert context.status == ExecutionStatus.COMPLETED
    assert context.current_iteration == 3  # Should complete 3 iterations

    # Verify step execution results
    total_step_results = sum(len(ir.step_results) for ir in context.iteration_results)
    assert total_step_results == 6  # 2 steps × 3 iterations

    # Verify cross-iteration communication
    iteration_outputs = context.get_all_step_outputs()
    assert "generator" in iteration_outputs
    assert "processor" in iteration_outputs

    # Check that each iteration produced outputs
    generator_outputs = []
    processor_outputs = []
    for iteration_num in range(1, 4):  # Iterations 1, 2, 3
        try:
            gen_output = context.get_step_output("generator", iteration_num)
            if gen_output is not None:
                generator_outputs.append(gen_output)
        except Exception:
            pass  # Step might not exist in this iteration

        try:
            proc_output = context.get_step_output("processor", iteration_num)
            if proc_output is not None:
                processor_outputs.append(proc_output)
        except Exception:
            pass  # Step might not exist in this iteration

    assert len(generator_outputs) == 3
    assert len(processor_outputs) == 3


@pytest.mark.asyncio
async def test_workflow_with_file_processing(execute_workflow_use_case, temp_dir, file_system):
    """Test workflow execution with file processing chains."""

    # Create test input files
    input_file1 = temp_dir / "input1.md"
    input_file2 = temp_dir / "input2.md"
    input_file1.write_text("# Test Document 1\nContent for processing.")
    input_file2.write_text("# Test Document 2\nMore content for processing.")

    workflow_yaml = f"""
name: "File Processing Workflow"
inputs:
  - name: "input_dir"
    value: "{temp_dir}"

settings:
  execution_mode: "loop"
  max_iterations: 2
  max_duration: 180
  max_duration_type: "seconds"

steps:
  - id: "file_processor"
    name: "File Processor"
    prompt: "Process the input files from {{input_dir}}"
    agent: "claude_code"
    model: "sonnet"
    file_patterns: ["*.md"]
    file_search_dir: "{temp_dir}"
    outputs:
      - type: "raw-text"
        required: true
      - type: "file"
        pattern: "*_processed.md"
        required: false
"""

    workflow_path = temp_dir / "file_workflow.yaml"
    file_system.write_file(str(workflow_path), workflow_yaml)

    # Execute workflow
    context = await execute_workflow_use_case.execute(
        workflow_path=str(workflow_path),
        initial_context={"output_directory": str(temp_dir)}
    )

    # Verify execution
    assert context.status == ExecutionStatus.COMPLETED
    assert context.current_iteration == 2

    # Verify file processing occurred
    total_step_results = sum(len(ir.step_results) for ir in context.iteration_results)
    assert total_step_results == 2  # 1 step × 2 iterations


@pytest.mark.asyncio
async def test_workflow_timeout_handling(execute_workflow_use_case, temp_dir, file_system):
    """Test workflow timeout handling."""

    workflow_yaml = """
name: "Timeout Test Workflow"
inputs: []

settings:
  execution_mode: "loop"
  max_iterations: 10
  max_duration: 1  # Very short timeout
  max_duration_type: "seconds"

steps:
  - id: "slow_step"
    name: "Slow Step"
    prompt: "This is a slow operation"
    agent: "claude_code"
    model: "sonnet"
    timeout: 30
"""

    workflow_path = temp_dir / "timeout_workflow.yaml"
    file_system.write_file(str(workflow_path), workflow_yaml)

    # Execute workflow - should timeout
    context = await execute_workflow_use_case.execute(
        workflow_path=str(workflow_path)
    )

    # Should timeout before completing all iterations
    assert context.status in [ExecutionStatus.TIMEOUT, ExecutionStatus.FAILED]
    assert context.current_iteration < 10


@pytest.mark.asyncio
async def test_cross_iteration_variable_substitution(execute_workflow_use_case, temp_dir, file_system):
    """Test cross-iteration variable substitution."""

    workflow_yaml = """
name: "Variable Substitution Test"
inputs:
  - name: "base_value"
    value: "initial"

settings:
  execution_mode: "loop"
  max_iterations: 2
  max_duration: 120
  max_duration_type: "seconds"

steps:
  - id: "accumulator"
    name: "Value Accumulator"
    prompt: "Build on previous value: {base_value} + previous: {accumulator.output}"
    agent: "claude_code"
    model: "sonnet"

  - id: "validator"
    name: "Value Validator"
    prompt: "Validate accumulated value: {accumulator.output}"
    agent: "gemini_cli"
    model: "gemini-pro"
"""

    workflow_path = temp_dir / "variable_workflow.yaml"
    file_system.write_file(str(workflow_path), workflow_yaml)

    # Execute workflow
    context = await execute_workflow_use_case.execute(
        workflow_path=str(workflow_path)
    )

    # Verify execution
    assert context.status == ExecutionStatus.COMPLETED
    assert context.current_iteration == 2

    # Verify cross-iteration communication worked
    step_outputs = context.get_all_step_outputs()
    assert "accumulator" in step_outputs
    assert "validator" in step_outputs


@pytest.mark.asyncio
async def test_workflow_error_recovery(execute_workflow_use_case, temp_dir, file_system):
    """Test workflow error handling and recovery."""

    # This test would use a mock agent that fails sometimes
    # For now, verify that error handling doesn't crash the system

    workflow_yaml = """
name: "Error Recovery Test"
inputs: []

settings:
  execution_mode: "loop"
  max_iterations: 2
  max_duration: 60
  max_duration_type: "seconds"

steps:
  - id: "reliable_step"
    name: "Reliable Step"
    prompt: "This step should work"
    agent: "claude_code"
    model: "sonnet"
"""

    workflow_path = temp_dir / "error_workflow.yaml"
    file_system.write_file(str(workflow_path), workflow_yaml)

    # Execute workflow
    context = await execute_workflow_use_case.execute(
        workflow_path=str(workflow_path)
    )

    # Should complete successfully with mock agents
    assert context.status == ExecutionStatus.COMPLETED


if __name__ == "__main__":
    # Run tests
    pytest.main([__file__, "-v"])