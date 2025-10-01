"""Dynamic parameter service for generating CLI options from workflow definitions."""

import logging
from dataclasses import dataclass
from enum import Enum
from typing import Dict, Any, List, Optional, Union
import click

from workflow_engine.application.services import WorkflowParser, FileSystem
from workflow_engine.domain.models.workflow import Workflow, WorkflowInput
from workflow_engine.domain.exceptions import WorkflowDomainError


class ParameterType(str, Enum):
    """Supported parameter types for CLI options."""
    STRING = "string"
    INTEGER = "integer"
    FLOAT = "float"
    BOOLEAN = "boolean"


@dataclass
class ParameterDefinition:
    """Definition of a workflow parameter for CLI generation."""
    name: str
    parameter_type: ParameterType
    default_value: Any
    required: bool
    help_text: str

    def __post_init__(self):
        """Validate parameter definition after initialization."""
        if not self.name:
            raise ValueError("Parameter name cannot be empty")

        if not self.name.isidentifier():
            raise ValueError(f"Parameter name '{self.name}' is not a valid Python identifier")


class WorkflowParameterExtractor:
    """Extracts parameter definitions from workflow models."""

    def __init__(self):
        self.logger = logging.getLogger(__name__)

    def extract_parameters(self, workflow: Workflow) -> List[ParameterDefinition]:
        """
        Extract parameter definitions from a workflow model.

        Args:
            workflow: The workflow model to extract parameters from

        Returns:
            List of parameter definitions suitable for CLI generation

        Raises:
            ValueError: If parameter extraction fails due to invalid data
        """
        parameters: List[ParameterDefinition] = []

        try:
            # Handle both dict and list input formats (workflow model handles conversion)
            for workflow_input in workflow.inputs:
                if isinstance(workflow_input, WorkflowInput):
                    parameter = self._create_parameter_definition(workflow_input.name, workflow_input.value)
                else:
                    # This shouldn't happen due to workflow model validation, but defensive programming
                    self.logger.warning(f"Unexpected input format: {type(workflow_input)}")
                    continue

                parameters.append(parameter)

            self.logger.debug(
                f"Extracted {len(parameters)} parameters from workflow '{workflow.name}'",
                extra={
                    "workflow_name": workflow.name,
                    "parameter_count": len(parameters),
                    "parameter_names": [p.name for p in parameters]
                }
            )

            return parameters

        except Exception as e:
            error_msg = f"Failed to extract parameters from workflow '{workflow.name}': {str(e)}"
            self.logger.error(error_msg, exc_info=True)
            raise ValueError(error_msg) from e

    def _create_parameter_definition(self, name: str, value: Any) -> ParameterDefinition:
        """
        Create a parameter definition from a name and value.

        Args:
            name: Parameter name
            value: Parameter default value

        Returns:
            ParameterDefinition with appropriate type and metadata
        """
        parameter_type = self._detect_parameter_type(value)

        # Determine if parameter is required (no default value provided)
        required = value is None

        # Generate help text
        help_text = f"Workflow input parameter: {name}"
        if not required and value is not None:
            help_text += f" (default: {value})"

        return ParameterDefinition(
            name=name,
            parameter_type=parameter_type,
            default_value=value,
            required=required,
            help_text=help_text
        )

    def _detect_parameter_type(self, value: Any) -> ParameterType:
        """
        Detect the appropriate parameter type from a value.

        Args:
            value: The value to analyze

        Returns:
            The detected parameter type
        """
        if isinstance(value, bool):
            return ParameterType.BOOLEAN
        elif isinstance(value, int):
            return ParameterType.INTEGER
        elif isinstance(value, float):
            return ParameterType.FLOAT
        elif isinstance(value, str):
            return ParameterType.STRING
        else:
            # For complex types (list, dict, None, etc.), default to string
            # The user will need to provide string representation
            return ParameterType.STRING


class DynamicParameterService:
    """Service for loading workflow parameters and generating CLI options."""

    def __init__(
        self,
        file_system: FileSystem,
        workflow_parser: WorkflowParser,
        parameter_extractor: Optional[WorkflowParameterExtractor] = None
    ):
        self.file_system = file_system
        self.workflow_parser = workflow_parser
        self.parameter_extractor = parameter_extractor or WorkflowParameterExtractor()
        self.logger = logging.getLogger(__name__)

    def load_workflow_parameters(self, workflow_path: str) -> List[ParameterDefinition]:
        """
        Load parameter definitions from a workflow file.

        Args:
            workflow_path: Path to the workflow YAML file

        Returns:
            List of parameter definitions extracted from the workflow

        Raises:
            FileNotFoundError: If the workflow file cannot be found
            WorkflowDomainError: If the workflow file is invalid
            ValueError: If parameter extraction fails
        """
        try:
            self.logger.debug(f"Loading workflow parameters from: {workflow_path}")

            # Read and parse workflow file
            workflow_content = self.file_system.read_file(workflow_path)
            workflow = self.workflow_parser.parse(workflow_content)

            # Extract parameter definitions
            parameters = self.parameter_extractor.extract_parameters(workflow)

            self.logger.info(
                f"Successfully loaded {len(parameters)} parameters from workflow",
                extra={
                    "workflow_path": workflow_path,
                    "workflow_name": workflow.name,
                    "parameter_count": len(parameters)
                }
            )

            return parameters

        except FileNotFoundError:
            self.logger.error(f"Workflow file not found: {workflow_path}")
            raise
        except WorkflowDomainError:
            self.logger.error(f"Invalid workflow file: {workflow_path}")
            raise
        except Exception as e:
            error_msg = f"Failed to load workflow parameters: {str(e)}"
            self.logger.error(error_msg, exc_info=True)
            raise ValueError(error_msg) from e

    def create_click_options(self, parameters: List[ParameterDefinition]) -> List[click.Option]:
        """
        Create Click options from parameter definitions.

        Args:
            parameters: List of parameter definitions

        Returns:
            List of Click option objects
        """
        options: List[click.Option] = []

        for param in parameters:
            try:
                # Create Click option based on parameter type
                click_type = self._get_click_type(param.parameter_type)

                option = click.Option(
                    param_decls=[f"--{param.name}"],
                    type=click_type,
                    default=param.default_value if not param.required else None,
                    required=param.required,
                    help=param.help_text,
                    show_default=True if not param.required else False
                )

                options.append(option)

                self.logger.debug(
                    f"Created Click option for parameter: {param.name}",
                    extra={
                        "parameter_name": param.name,
                        "parameter_type": param.parameter_type.value,
                        "required": param.required
                    }
                )

            except Exception as e:
                self.logger.warning(
                    f"Failed to create Click option for parameter '{param.name}': {str(e)}",
                    extra={"parameter_name": param.name}
                )
                continue

        return options

    def convert_cli_args_to_context(
        self,
        cli_args: Dict[str, Any],
        parameters: List[ParameterDefinition]
    ) -> Dict[str, Any]:
        """
        Convert CLI arguments to workflow execution context.

        Args:
            cli_args: Dictionary of CLI argument values
            parameters: Parameter definitions for validation and type conversion

        Returns:
            Dictionary suitable for workflow execution context

        Raises:
            ValueError: If required parameters are missing or type conversion fails
        """
        context: Dict[str, Any] = {}
        param_lookup = {p.name: p for p in parameters}

        # Validate required parameters
        for param in parameters:
            if param.required and (param.name not in cli_args or cli_args[param.name] is None):
                raise ValueError(f"Required parameter '{param.name}' not provided")

        # Convert and validate each parameter
        for param_name, cli_value in cli_args.items():
            if param_name not in param_lookup:
                # Skip unknown parameters (defensive programming)
                continue

            param_def = param_lookup[param_name]

            try:
                # Use CLI value if provided, otherwise use default
                if cli_value is not None:
                    converted_value = self._convert_value(cli_value, param_def.parameter_type)
                    context[param_name] = converted_value
                elif param_def.default_value is not None:
                    context[param_name] = param_def.default_value
                # If both CLI value and default are None, skip (optional parameter not provided)

            except (ValueError, TypeError) as e:
                raise ValueError(f"Invalid value for parameter '{param_name}': {str(e)}") from e

        # Add defaults for parameters not provided via CLI
        for param in parameters:
            if param.name not in context and param.default_value is not None:
                context[param.name] = param.default_value

        self.logger.debug(
            f"Converted CLI arguments to context",
            extra={
                "cli_args": list(cli_args.keys()),
                "context_keys": list(context.keys()),
                "context_size": len(context)
            }
        )

        return context

    def _get_click_type(self, parameter_type: ParameterType) -> click.ParamType:
        """
        Get the appropriate Click parameter type.

        Args:
            parameter_type: The parameter type to convert

        Returns:
            Click parameter type object
        """
        type_mapping = {
            ParameterType.STRING: click.STRING,
            ParameterType.INTEGER: click.INT,
            ParameterType.FLOAT: click.FLOAT,
            ParameterType.BOOLEAN: click.BOOL
        }

        return type_mapping.get(parameter_type, click.STRING)

    def _convert_value(self, value: Any, parameter_type: ParameterType) -> Any:
        """
        Convert a value to the specified parameter type.

        Args:
            value: The value to convert
            parameter_type: The target parameter type

        Returns:
            The converted value

        Raises:
            ValueError: If conversion fails
        """
        if parameter_type == ParameterType.STRING:
            return str(value)
        elif parameter_type == ParameterType.INTEGER:
            return int(value)
        elif parameter_type == ParameterType.FLOAT:
            return float(value)
        elif parameter_type == ParameterType.BOOLEAN:
            if isinstance(value, bool):
                return value
            elif isinstance(value, str):
                return value.lower() in ('true', '1', 'yes', 'on')
            else:
                return bool(value)
        else:
            return str(value)  # Default to string conversion