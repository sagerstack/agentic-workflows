import asyncio
import os
import logging
import click
import sys
from dotenv import load_dotenv
from typing import Tuple, Dict, Any, Optional, List
from datetime import datetime
from pathlib import Path

from .config import Settings
from .container import Container
from .domain.services.enhanced_logging_service import EnhancedLoggingService
from .application.use_cases.execute_workflow import ExecuteWorkflowUseCase
from .infrastructure.cli.dynamic_parameter_service import (
    DynamicParameterService,
    WorkflowParameterExtractor,
    ParameterDefinition
)
from .infrastructure.parsers.yaml_parser import YamlParser
from .infrastructure.file_system.file_system_adapter import FileSystemAdapter

# Load environment variables from .env file
load_dotenv()

@click.group()
def cli():
    """Workflow Engine CLI."""
    pass



def parse_cli_args_for_dynamic_params(args: List[str]) -> Dict[str, str]:
    """Parse CLI arguments to extract dynamic parameter values.

    This function handles both formats:
    - Long form: --parameter=value
    - Short form: --parameter value

    It specifically excludes known Click options like --input/-i.

    Args:
        args: List of CLI arguments

    Returns:
        Dictionary of parameter names to values
    """
    parsed_params = {}
    known_click_options = {'input', 'i', 'help', 'h'}
    i = 0

    while i < len(args):
        arg = args[i]

        if arg.startswith('--'):
            # Handle --param=value format
            if '=' in arg:
                param_name = arg[2:].split('=', 1)[0]
                param_value = arg.split('=', 1)[1]

                # Skip known Click options
                if param_name not in known_click_options:
                    parsed_params[param_name] = param_value
                i += 1
            # Handle --param value format
            elif i + 1 < len(args) and not args[i + 1].startswith('-'):
                param_name = arg[2:]

                # Skip known Click options
                if param_name not in known_click_options:
                    param_value = args[i + 1]
                    parsed_params[param_name] = param_value
                    i += 2
                else:
                    i += 1
            else:
                # Flag without value, skip for now
                i += 1
        elif arg.startswith('-') and len(arg) == 2:
            # Handle short options like -i
            short_opt = arg[1:]
            if short_opt not in known_click_options:
                # This might be a short form dynamic parameter, skip for now
                pass
            i += 1
        else:
            i += 1

    return parsed_params


def load_dynamic_parameters(workflow_path: str) -> Tuple[List[ParameterDefinition], DynamicParameterService]:
    """Load dynamic parameters from workflow file.

    Args:
        workflow_path: Path to workflow YAML file

    Returns:
        Tuple of (parameter definitions, parameter service)

    Raises:
        Exception: If parameter loading fails
    """
    # Create services for parameter extraction
    file_system = FileSystemAdapter()
    workflow_parser = YamlParser()
    parameter_extractor = WorkflowParameterExtractor()
    parameter_service = DynamicParameterService(
        file_system=file_system,
        workflow_parser=workflow_parser,
        parameter_extractor=parameter_extractor
    )

    # Load workflow parameters
    parameters = parameter_service.load_workflow_parameters(workflow_path)

    return parameters, parameter_service


@cli.command(context_settings={'allow_extra_args': True, 'allow_interspersed_args': False, 'resilient_parsing': False})
@click.argument(
    "workflow_path",
    type=click.Path(exists=True)
)
@click.pass_context
def run(ctx: click.Context, workflow_path: str, **kwargs):
    """
    Runs a workflow defined by the given YAML file.

    This command supports dynamic parameters that are automatically discovered
    from the workflow definition.

    Examples:
        # Dynamic parameter format
        python -m workflow_engine run workflow.yaml --problem="AI automation" --idea="workflow engine"

        # Using poetry (recommended)
        poetry run workflow-engine run workflow.yaml --product_name="myproduct" --problem="example problem"
    """
    # Extract YAML filename without extension
    yaml_filename = Path(workflow_path).stem

    # Generate log filename: workflow-<yaml_name>-ddmmyy-HHMMss.log
    timestamp = datetime.now().strftime('%d%m%y-%H%M%S')
    log_filename = f"workflow-{yaml_filename}-{timestamp}.log"

    settings = Settings()

    # Configure enhanced logging service with ELK compliance
    enhanced_logging_service = EnhancedLoggingService()

    # Generate .ndjson log file path for ELK Stack compliance
    log_path = Path("logs") / f"{log_filename}.ndjson"

    enhanced_logging_service.configure_logging(
        log_level=settings.LOG_LEVEL,
        log_file_path=str(log_path),
        enable_console_logging=True,
        settings=settings
    )

    logger = logging.getLogger(__name__)

    # Check for legacy format usage upfront
    if ctx.args and any(arg in ['--input', '-i'] for arg in ctx.args):
        logger.error(
            "Legacy --input format is no longer supported. "
            "Please use dynamic parameters (e.g., --product_name=value) instead.",
            extra={"migration_guide": "https://docs.example.com/migration"}
        )
        click.echo("ERROR: Legacy --input format is no longer supported.", err=True)
        click.echo("Please use dynamic parameters instead:", err=True)
        click.echo("  Old: --input product_name=myproduct", err=True)
        click.echo("  New: --product_name=myproduct", err=True)
        exit(1)

    # Process dynamic parameters
    try:
        # Load dynamic parameters from workflow
        parameters, parameter_service = load_dynamic_parameters(workflow_path)

        # Parse CLI arguments for dynamic parameter values
        if ctx.args:
            # Extract dynamic parameter values from extra args
            parsed_dynamic_params = parse_cli_args_for_dynamic_params(ctx.args)

            # Convert parsed arguments to workflow context
            final_inputs = parameter_service.convert_cli_args_to_context(
                parsed_dynamic_params, parameters
            )

            logger.info(
                "Using dynamic parameters from workflow definition",
                extra={
                    "dynamic_params": list(final_inputs.keys()),
                    "parsed_args": parsed_dynamic_params
                }
            )
        else:
            # No extra args, use defaults only
            final_inputs = parameter_service.convert_cli_args_to_context({}, parameters)

            logger.info(
                "Using default parameter values from workflow definition",
                extra={
                    "dynamic_params": list(final_inputs.keys())
                }
            )

    except Exception as e:
        logger.error(f"Failed to process workflow parameters: {e}")
        # For errors, use empty context and let workflow fail gracefully
        final_inputs = {}
        logger.warning(f"Using empty parameter context due to error: {e}")

    logger.info("Workflow Engine CLI started.", extra={
        "component": "main",
        "command": "run",
        "workflow_path": workflow_path,
        "inputs": final_inputs,
        "log_filename": log_filename
    })

    container = Container()
    execute_workflow_use_case = container.resolve(ExecuteWorkflowUseCase)

    try:
        result = asyncio.run(execute_workflow_use_case.execute(workflow_path, initial_context=final_inputs))
        logger.info("Workflow execution completed.", extra={
            "component": "main",
            "result": result,
            "log_filename": log_filename
        })
        click.echo(f"Workflow completed successfully: {result}")
        click.echo(f"Logs saved to: logs/{log_filename}")
    except Exception as e:
        logger.error(f"Workflow execution failed: {e}", exc_info=True, extra={
            "component": "main",
            "log_filename": log_filename
        })
        click.echo(f"Workflow failed: {e}", err=True)
        click.echo(f"Logs saved to: logs/{log_filename}")
        exit(1)


if __name__ == "__main__":
    cli()