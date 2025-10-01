import subprocess
import pytest
import os
import asyncio

# Get the absolute path to the project root
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.."))
CLAUDE_CODE_WORKFLOW_PATH = os.path.join(PROJECT_ROOT, "tests/e2e/test-workflows/claude-code-hello-world.yaml")

@pytest.mark.asyncio
async def test_claude_code_hello_world_workflow_e2e():
    """
    Tests the end-to-end execution of the Claude Code SDK hello world workflow.
    """
    command = [
        "poetry", "run", "workflow-engine", "run",
        CLAUDE_CODE_WORKFLOW_PATH
    ]

    print(f"Running command: {' '.join(command)}")
    print(f"Claude Code workflow path: {CLAUDE_CODE_WORKFLOW_PATH}")

    process = await asyncio.create_subprocess_exec(
        *command,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        cwd=PROJECT_ROOT  # Ensure the command runs from the project root
    )

    stdout, stderr = await process.communicate()

    print(f"STDOUT:\n{stdout.decode()}")
    print(f"STDERR:\n{stderr.decode()}")

    stdout_text = stdout.decode()
    stderr_text = stderr.decode()

    # Print more detailed output for debugging
    print(f"Return code: {process.returncode}")
    print(f"stdout contains 'Workflow completed successfully': {'Workflow completed successfully' in stdout_text}")
    print(f"stdout contains 'claude-code-hello-world': {'claude-code-hello-world' in stdout_text}")

    assert process.returncode == 0, f"CLI command failed with exit code {process.returncode}. STDERR: {stderr_text}"
    assert "Workflow completed successfully" in stdout_text, f"Expected success message not found in stdout: {stdout_text[:500]}..."