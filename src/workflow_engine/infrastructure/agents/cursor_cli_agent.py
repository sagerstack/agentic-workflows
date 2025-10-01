import asyncio
import json
import logging
import os
import re
import shutil
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

import yaml

from ...domain.exceptions import (
    AgentExecutionError,
    IterationTimeoutError,
    ExecutionErrorContext,
)
from ...domain.models import Step, OutputType
from ...domain.models.step import AgentType
from ...domain.services.file_output_validation_service import (
    FileOutputValidationService,
    FileOutputValidationConfig,
    FileOutputValidationError,
)
from ...domain.services.output_validation_service import OutputValidationService
from ...domain.services.enhanced_logging_service import EnhancedLoggingService
from ...config import settings
from .base_agent import BaseAgent


class CursorCliAgent(BaseAgent):
    """
    A concrete agent adapter for interacting with the Cursor CLI.

    This agent provides comprehensive error handling, timeout management, and
    structured logging for Cursor CLI interactions. It supports various
    Cursor CLI operations including chat, code generation, and analysis.
    """

    def __init__(self, enhanced_logging_service: Optional[EnhancedLoggingService] = None) -> None:
        """Initialize the Cursor CLI agent with logging and validation services.

        Args:
            enhanced_logging_service: Optional enhanced logging service for command visibility
        """
        self.logger = logging.getLogger(__name__)
        self._cursor_path: Optional[str] = None
        self._agent_id = str(uuid.uuid4())
        self.enhanced_logging_service = enhanced_logging_service
        self._validate_cursor_installation()

        # Initialize validation services
        self.file_output_validator = FileOutputValidationService(
            FileOutputValidationConfig(
                strict_mode=False,  # Don't fail execution on file validation errors
                validate_file_permissions=True,
                timeout_seconds=10.0,
            )
        )
        self.output_validator = OutputValidationService()

    def _create_log_context(
        self,
        step_id: Optional[str] = None,
        execution_id: Optional[str] = None,
        workflow_name: Optional[str] = None,
        correlation_id: Optional[str] = None,
        **additional_context: Any,
    ) -> Dict[str, Any]:
        """Create structured logging context with correlation tracking."""
        context = {
            "agent_type": "cursor_cli",
            "agent_id": self._agent_id,
            "timestamp": time.time(),
        }

        if step_id:
            context["step_id"] = step_id
        if execution_id:
            context["execution_id"] = execution_id
        if workflow_name:
            context["workflow_name"] = workflow_name
        if correlation_id:
            context["correlation_id"] = correlation_id

        # Add any additional context
        context.update(additional_context)

        return context

    def _create_execution_context(
        self,
        step_id: str,
        execution_id: str = "unknown",
        workflow_name: str = "unknown",
    ) -> ExecutionErrorContext:
        """Create an ExecutionErrorContext for error reporting."""
        return ExecutionErrorContext(
            execution_id=execution_id,
            workflow_name=workflow_name,
            step_id=step_id,
            agent_type="cursor_cli",
        )

    def _create_agent_execution_error(
        self, message: str, step_id: str, error_context: Optional[Dict[str, Any]] = None
    ) -> AgentExecutionError:
        """Create an AgentExecutionError with proper context."""
        context = self._create_execution_context(step_id)
        return AgentExecutionError(
            message=message,
            context=context,
            agent_type=AgentType.CURSOR_CLI,
            step_id=step_id,
            agent_details=error_context or {},
        )

    def _create_iteration_timeout_error(
        self,
        message: str,
        timeout_duration: int,
        step_id: str,
        iteration_context: Optional[Dict[str, Any]] = None,
    ) -> IterationTimeoutError:
        """Create an IterationTimeoutError with proper context."""
        context = self._create_execution_context(step_id)
        return IterationTimeoutError(
            message=message,
            context=context,
            iteration_number=1,  # Default iteration number
            elapsed_seconds=float(timeout_duration),
            timeout_seconds=timeout_duration,
        )

    def _validate_cursor_installation(self) -> None:
        """
        Validate that Cursor CLI is properly installed and accessible.

        Raises:
            RuntimeError: If Cursor CLI is not found or not properly configured
        """
        # Check for Cursor CLI in PATH
        cursor_path = shutil.which("cursor")
        if cursor_path:
            self._cursor_path = cursor_path
            return

        # Check common installation paths
        common_paths = [
            "/usr/local/bin/cursor",
            "/opt/cursor/bin/cursor",
            os.path.expanduser("~/.local/bin/cursor"),
            os.path.expanduser(
                "~/Applications/Cursor.app/Contents/Resources/app/bin/cursor"
            ),
            os.path.expanduser("~/bin/cursor"),
            "/Applications/Cursor.app/Contents/Resources/app/bin/cursor",
        ]

        for path in common_paths:
            if os.path.isfile(path) and os.access(path, os.X_OK):
                self._cursor_path = path
                return

        # If not found, we'll handle this gracefully in is_available()

    async def execute_step(
        self, step: Step, context: Dict[str, Any], files: Optional[List[Path]] = None
    ) -> Dict[str, Any]:
        """
        Execute a single step using the Cursor CLI with comprehensive error handling.

        Args:
            step: The Step object containing details for the current step
            context: A dictionary containing runtime context and previous step outputs
            files: A list of file paths to be included in the prompt

        Returns:
            A dictionary representing the output of the step execution with the following structure:
            {
                "success": bool,
                "output": str,
                "error": Optional[str],
                "metadata": Optional[Dict[str, Any]]
            }

        Raises:
            AgentExecutionError: If Cursor CLI fails with specific error context
            IterationTimeoutError: If execution exceeds the configured timeout
        """
        start_time = time.time()

        # Generate correlation ID for this execution
        correlation_id = str(uuid.uuid4())

        log_context = self._create_log_context(
            step_id=step.id,
            execution_id=context.get("execution_id"),
            workflow_name=context.get("workflow_name"),
            correlation_id=correlation_id,
            model=step.model,
            timeout=step.timeout,
            execution_start_time=start_time,
        )

        self.logger.debug(
            f"Starting Cursor CLI execution for step: {step.id}", extra=log_context
        )

        # Ensure Cursor CLI is available
        if not self.is_available():
            error_msg = "Cursor CLI not found or not properly configured"
            self.logger.error(
                error_msg,
                extra=self._create_log_context(
                    step_id=step.id,
                    correlation_id=correlation_id,
                    error_type="availability_check_failed",
                ),
            )
            raise self._create_agent_execution_error(
                message=error_msg,
                step_id=step.id,
                error_context={"missing_executable": "cursor_cli"},
            )

        # Validate step configuration
        effective_prompt = step.effective_prompt
        if not effective_prompt or not effective_prompt.strip():
            error_msg = "Step prompt is empty or invalid"
            self.logger.error(error_msg, extra={"step_id": step.id})
            raise self._create_agent_execution_error(
                message=error_msg,
                step_id=step.id,
                error_context={"invalid_input": "empty_prompt"},
            )

        prompt = effective_prompt.strip()
        # Use step timeout if explicitly set, otherwise use configurable default
        # If step.timeout is None or the default value (300), use settings
        if step.timeout is None or step.timeout == 300:
            timeout_duration = settings.AGENT_COMMAND_TIMEOUT_SECONDS
        else:
            timeout_duration = step.timeout

        try:
            # Construct the Cursor CLI command
            command = self._build_cursor_command(step, prompt, files or [])

            # Log command construction with enhanced logging service if available
            if self.enhanced_logging_service:
                command_details = {
                    "agent_type": "cursor_cli",
                    "command": command,
                    "timeout_seconds": timeout_duration,
                    "environment_parameters": {
                        "working_directory": os.getcwd(),
                        "cursor_path": self._cursor_path,
                    },
                    "model": step.model,
                    "prompt_length": len(prompt),
                    "files_count": len(files or []),
                }
                self.enhanced_logging_service.log_command_construction(
                    execution_id=context.get("execution_id", "unknown"),
                    step_id=step.id,
                    command_details=command_details
                )

                # Log agent pre-execution
                self.enhanced_logging_service.log_agent_pre_execution(step, context)

            self.logger.debug(
                f"Executing Cursor CLI command: {' '.join(command)}",
                extra={
                    "step_id": step.id,
                    "command": " ".join(command),
                    "timeout": timeout_duration,
                },
            )

            # Execute command with timeout handling
            result = await self._execute_cursor_command(command, timeout_duration)
            execution_time = time.time() - start_time

            if result["success"]:
                # Validate file outputs if step expects file generation
                file_validation_result = None
                if step.has_file_outputs:
                    file_validation_result = self._validate_file_outputs(
                        step, context, execution_time
                    )

                # Validate general output
                validated_output = self.output_validator.validate_and_sanitize(
                    result["output"], step
                )

                # Enhanced logging with truncated output
                output_str = str(result["output"])

                # Use enhanced logging service for post-execution if available
                if self.enhanced_logging_service:
                    # Apply output truncation using enhanced logging service
                    truncated_output = self.enhanced_logging_service._truncate_output_if_needed(output_str)
                    self.enhanced_logging_service.log_agent_post_execution(
                        step, context, result, execution_time
                    )

                self.logger.info(
                    f"Cursor CLI execution completed successfully for step: {step.id}",
                    extra={
                        "step_id": step.id,
                        "execution_time": execution_time,
                        "output_length": len(output_str),
                        "model": step.model,
                        "file_outputs_validated": file_validation_result is not None,
                        "file_validation_passed": file_validation_result.is_valid
                        if file_validation_result
                        else None,
                        # Truncated output instead of redundant conversation_data
                        "output_preview": self.enhanced_logging_service._truncate_output_if_needed(output_str)
                        if self.enhanced_logging_service
                        else (output_str[:500] + " (truncated)" if len(output_str) > 500 else output_str),
                    },
                )
            else:
                self.logger.error(
                    f"Cursor CLI execution failed for step: {step.id}",
                    extra={
                        "step_id": step.id,
                        "execution_time": execution_time,
                        "error": result["error"],
                    },
                )

            return {
                "success": result["success"],
                "output": validated_output
                if result["success"] and hasattr(validated_output, "sanitized_output")
                else result["output"],
                "error": result.get("error"),
                "metadata": {
                    "agent_type": "cursor_cli",
                    "model": step.model,
                    "execution_time": execution_time,
                    "output_length": len(str(result["output"]))
                    if result["success"]
                    else 0,
                    "command": " ".join(command),
                    "file_validation_result": file_validation_result.model_dump()
                    if result["success"] and file_validation_result
                    else None,
                },
            }

        except IterationTimeoutError:
            # Re-raise timeout errors as-is
            raise
        except AgentExecutionError:
            # Re-raise agent execution errors as-is
            raise
        except FileOutputValidationError as e:
            # Re-raise file validation errors with additional context
            execution_time = time.time() - start_time
            self.logger.error(
                f"File output validation failed for step {step.id}: {str(e)}",
                exc_info=True,
                extra={
                    "step_id": step.id,
                    "execution_time": execution_time,
                    "validation_errors": e.validation_result.error_count
                    if e.validation_result
                    else 0,
                },
            )
            raise
        except Exception as e:
            execution_time = time.time() - start_time
            error_msg = f"Unexpected error in Cursor CLI execution: {str(e)}"
            self.logger.error(
                error_msg,
                exc_info=True,
                extra={
                    "step_id": step.id,
                    "error_type": type(e).__name__,
                    "execution_time": execution_time,
                },
            )
            raise self._create_agent_execution_error(
                message=error_msg,
                step_id=step.id,
                error_context={
                    "error_type": type(e).__name__,
                    "execution_time": execution_time,
                    "original_error": str(e),
                },
            ) from e

    def _build_cursor_command(
        self, step: Step, prompt: str, files: List[Path]
    ) -> List[str]:
        """
        Build the Cursor CLI command based on step configuration.

        Args:
            step: The step configuration
            prompt: The processed prompt
            files: A list of paths to files relevant to the step.

        Returns:
            List of command arguments for subprocess execution
        """
        command = [self._cursor_path or "cursor"]

        # Add print flag for non-interactive output
        command.append("--print")

        # Add model specification if provided
        if step.model and step.model != "default":
            command.extend(["--model", step.model])

        # Add agent command and prompt as arguments
        command.extend(["agent", prompt])

        # Note: Files and timeout handling would need different approach for Cursor CLI
        # Cursor CLI doesn't have direct --file or --timeout flags like we implemented

        return command

    async def _execute_cursor_command(
        self, command: List[str], timeout: int
    ) -> Dict[str, Any]:
        """
        Execute the Cursor CLI command with proper error handling and timeout.

        Args:
            command: The command to execute
            timeout: Maximum execution time in seconds

        Returns:
            Dictionary containing execution results
        """
        try:
            process = await asyncio.create_subprocess_exec(
                *command,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=os.getcwd(),  # Execute in current working directory
            )

            try:
                stdout, stderr = await asyncio.wait_for(
                    process.communicate(), timeout=timeout
                )
            except asyncio.TimeoutError:
                process.kill()
                await process.wait()
                raise self._create_iteration_timeout_error(
                    message=f"Cursor CLI execution timed out after {timeout} seconds",
                    timeout_duration=timeout,
                    step_id="unknown",
                )

            stdout_str = stdout.decode("utf-8").strip()
            stderr_str = stderr.decode("utf-8").strip()

            if process.returncode == 0:
                return {
                    "success": True,
                    "output": self._parse_output(stdout_str),
                    "error": None,
                }
            else:
                error_message = (
                    stderr_str or f"Cursor CLI exited with code {process.returncode}"
                )
                raise self._create_agent_execution_error(
                    message=error_message,
                    step_id="unknown",
                    error_context={
                        "return_code": process.returncode,
                        "stderr": stderr_str,
                        "stdout": stdout_str,
                    },
                )

        except FileNotFoundError:
            raise self._create_agent_execution_error(
                message="Cursor CLI executable not found",
                step_id="unknown",
                error_context={"missing_executable": "cursor_cli"},
            )
        except IterationTimeoutError:
            # Re-raise timeout errors
            raise
        except AgentExecutionError:
            # Re-raise agent execution errors
            raise
        except Exception as e:
            raise self._create_agent_execution_error(
                message=f"Failed to execute Cursor CLI command: {str(e)}",
                step_id="unknown",
                error_context={"original_error": str(e)},
            ) from e

    def is_available(self) -> bool:
        """
        Check if the Cursor CLI agent is available and properly configured.

        Returns:
            True if Cursor CLI is available and properly configured, False otherwise
        """
        if not self._cursor_path:
            return False

        # Check if the executable exists and is accessible
        if not os.path.isfile(self._cursor_path) or not os.access(
            self._cursor_path, os.X_OK
        ):
            return False

        # Additional checks could be added here, such as:
        # - Checking for required Cursor CLI version
        # - Validating API key configuration
        # - Testing basic functionality

        return True

    def get_agent_info(self) -> dict[str, Any]:
        """
        Get information about this agent instance.

        Returns:
            Dictionary containing agent metadata
        """
        return {
            "agent_type": "cursor_cli",
            "cursor_path": self._cursor_path,
            "available": self.is_available(),
            "version": "1.0.0",  # Could be dynamically determined
        }

    async def health_check(self) -> bool:
        """Performs a health check of the Cursor CLI agent."""
        if not self.is_available():
            return False
        try:
            process = await asyncio.create_subprocess_exec(
                self._cursor_path or "cursor",
                "--version",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, stderr = await process.communicate()
            return process.returncode == 0
        except Exception:
            return False

    def _parse_output(self, output: str) -> Union[str, Dict[str, Any], List[Any]]:
        """
        Parse the output from the Cursor CLI.

        Cursor CLI returns streaming JSON format with the final result in a JSON object
        with "type": "result". This method extracts that final result.

        Args:
            output: The raw stdout from the CLI.

        Returns:
            The parsed output content from the final result JSON object.
        """
        output = output.strip()

        # Handle Cursor CLI streaming JSON format
        # Look for lines that contain JSON objects and extract the final result
        result_content = None

        for line in output.split("\n"):
            line = line.strip()
            if not line:
                continue

            try:
                json_obj = json.loads(line)
                if isinstance(json_obj, dict) and json_obj.get("type") == "result":
                    result_content = json_obj.get("result", "")
                    break
            except json.JSONDecodeError:
                continue

        if result_content is not None:
            return result_content

        # Fallback: Look for JSON code blocks
        json_blocks = re.findall(r"```json\n(.*?)\n```", output, re.DOTALL)
        if json_blocks:
            try:
                return json.loads(json_blocks[0])
            except json.JSONDecodeError:
                self.logger.warning("Found a JSON code block, but failed to parse it.")

        # Fallback: Look for YAML code blocks
        yaml_blocks = re.findall(r"```(?:yaml|yml)\n(.*?)\n```", output, re.DOTALL)
        if yaml_blocks:
            try:
                return yaml.safe_load(yaml_blocks[0])
            except yaml.YAMLError:
                self.logger.warning("Found a YAML code block, but failed to parse it.")

        # Fallback: Try to parse the whole output as JSON
        try:
            return json.loads(output)
        except json.JSONDecodeError:
            pass

        # Fallback: Extract any code blocks
        code_blocks = re.findall(r"```(?:[a-zA-Z]+\n)?(.*?)\n```", output, re.DOTALL)
        if code_blocks:
            return "\n".join(code_blocks)

        # Final fallback: return the original stripped string
        return output

    def _validate_file_outputs(
        self, step: Step, context: Dict[str, Any], execution_time: float
    ) -> Optional[Any]:
        """Validate file outputs generated by the agent execution.

        Args:
            step: Step configuration with output definitions
            context: Execution context
            execution_time: Time taken for agent execution

        Returns:
            FileOutputValidationResult or None if no file outputs expected

        Raises:
            FileOutputValidationError: If file validation fails in strict mode
        """
        if not step.has_file_outputs:
            return None

        # Determine output directory from context or use current working directory
        output_directory = Path(context.get("output_directory", "."))

        try:
            validation_result = self.file_output_validator.validate_step_file_outputs(
                step=step,
                output_directory=output_directory,
                context={
                    "execution_id": context.get("execution_id", "unknown"),
                    "workflow_name": context.get("workflow_name", "unknown"),
                    "agent_execution_time": execution_time,
                },
            )

            # Log validation results
            if validation_result.has_errors:
                self.logger.warning(
                    f"File output validation found {validation_result.error_count} errors for step {step.id}",
                    extra={
                        "step_id": step.id,
                        "error_count": validation_result.error_count,
                        "warning_count": validation_result.warning_count,
                        "validation_summary": self.file_output_validator.get_validation_summary(
                            validation_result
                        ),
                    },
                )
            elif validation_result.has_warnings:
                self.logger.info(
                    f"File output validation found {validation_result.warning_count} warnings for step {step.id}",
                    extra={
                        "step_id": step.id,
                        "warning_count": validation_result.warning_count,
                    },
                )
            else:
                self.logger.debug(
                    f"File output validation passed for step {step.id}",
                    extra={
                        "step_id": step.id,
                        "files_discovered": sum(
                            len(files)
                            for files in validation_result.discovered_files.values()
                        ),
                    },
                )

            return validation_result

        except FileOutputValidationError:
            # Re-raise validation errors
            raise
        except Exception as e:
            # Log unexpected validation errors but don't fail the step
            self.logger.error(
                f"Unexpected error during file output validation for step {step.id}: {str(e)}",
                exc_info=True,
                extra={"step_id": step.id},
            )
            return None
