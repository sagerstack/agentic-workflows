#!/usr/bin/env python3
"""
Workflow execution helper with automatic timeout configuration.
Reads timeout from workflow YAML file and executes with appropriate timeout.
Passes through additional arguments to the workflow engine.
"""

import sys
import subprocess
import yaml
import argparse
from pathlib import Path


def read_workflow_timeout(workflow_file: str) -> int:
    """Read bash_timeout from workflow YAML file."""
    try:
        with open(workflow_file, 'r') as f:
            workflow = yaml.safe_load(f)

        # Get timeout from settings.bash_timeout or default to 600 seconds
        settings = workflow.get('settings', {})
        return settings.get('bash_timeout', 600)
    except Exception as e:
        print(f"Warning: Could not read timeout from {workflow_file}: {e}")
        return 600  # Default 10 minutes


def run_workflow(workflow_file: str, timeout_override: int = None, extra_args: list = None) -> int:
    """Run workflow with automatic timeout configuration and additional arguments."""

    # Determine timeout
    if timeout_override:
        timeout_seconds = timeout_override
        print(f"Using override timeout: {timeout_seconds} seconds")
    else:
        timeout_seconds = read_workflow_timeout(workflow_file)
        print(f"Using workflow timeout: {timeout_seconds} seconds")

    print(f"Running workflow: {workflow_file}")

    # Build command
    cmd = ["poetry", "run", "workflow-engine", "run", workflow_file]

    # Add extra arguments if provided
    if extra_args:
        cmd.extend(extra_args)
        print(f"Additional arguments: {' '.join(extra_args)}")

    print(f"Full command: {' '.join(cmd)}")

    try:
        # Run with extended timeout - handle very long workflows
        result = subprocess.run(
            cmd,
            timeout=timeout_seconds,
            text=True,
            # Don't capture output for real-time display
            stdout=None,  # Goes to terminal
            stderr=None   # Goes to terminal
        )

        if result.returncode == 0:
            print(f"✅ Workflow completed successfully")
        else:
            print(f"❌ Workflow failed with exit code: {result.returncode}")

        return result.returncode

    except subprocess.TimeoutExpired:
        print(f"⏰ Workflow timed out after {timeout_seconds} seconds")
        return 124
    except KeyboardInterrupt:
        print(f"🛑 Workflow interrupted by user")
        return 130


def main():
    parser = argparse.ArgumentParser(
        description="Run workflow with automatic timeout and pass-through arguments",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Basic usage with auto-timeout
  poetry run python run_workflow.py product-development/workflows/wf-generate-pob.yaml

  # With custom timeout
  poetry run python run_workflow.py product-development/workflows/wf-generate-pob.yaml --timeout 1800

  # With workflow parameters
  poetry run python run_workflow.py product-development/workflows/wf-generate-pob.yaml --product_name="myproduct" --problem="my problem"

  # With both timeout override and workflow parameters
  poetry run python run_workflow.py product-development/workflows/wf-generate-pob.yaml --timeout 1800 --product_name="myproduct"
        """
    )

    parser.add_argument("workflow_file", help="Path to workflow YAML file")
    parser.add_argument("--timeout", "-t", type=int, help="Override timeout in seconds")

    # Parse known args and capture unknown args to pass through
    args, unknown_args = parser.parse_known_args()

    if not Path(args.workflow_file).exists():
        print(f"Error: Workflow file '{args.workflow_file}' not found")
        return 1

    return run_workflow(args.workflow_file, args.timeout, unknown_args)


if __name__ == "__main__":
    sys.exit(main())