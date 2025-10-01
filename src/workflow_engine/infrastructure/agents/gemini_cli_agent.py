import asyncio
import json
import logging
import os
import re
import shutil
import time
from pathlib import Path
from typing import Any, Dict, Optional

import yaml

from ...domain.exceptions import AgentExecutionError, IterationTimeoutError
from ...domain.models import Step, OutputType
from ...domain.services.file_output_validation_service import (
    FileOutputValidationService,
    FileOutputValidationConfig,
    FileOutputValidationError,
)
from ...domain.services.output_validation_service import OutputValidationService
from ...domain.services.enhanced_logging_service import EnhancedLoggingService
from ...config import settings
from .base_agent import BaseAgent


class GeminiCliAgent(BaseAgent):
    """
    A concrete agent adapter for interacting with the Gemini CLI.

    This agent provides comprehensive error handling, timeout management, and
    structured logging for Gemini CLI interactions. It supports various
    Gemini CLI operations including chat, code generation, and analysis.
    """

    def __init__(self, enhanced_logging_service: Optional[EnhancedLoggingService] = None):
        """Initialize the Gemini CLI agent with logging and validation services.

        Args:
            enhanced_logging_service: Optional enhanced logging service for command visibility
        """
        self.logger = logging.getLogger(__name__)
        self._gemini_path: str | None = None
        self.enhanced_logging_service = enhanced_logging_service
        self._validate_gemini_installation()

        # Initialize validation services
        self.file_output_validator = FileOutputValidationService(
            FileOutputValidationConfig(
                strict_mode=False,  # Don't fail execution on file validation errors
                validate_file_permissions=True,
                timeout_seconds=10.0,
            )
        )
        self.output_validator = OutputValidationService()

    def _validate_gemini_installation(self) -> None:
        """
        Validate that Gemini CLI is properly installed and accessible.

        Raises:
            RuntimeError: If Gemini CLI is not found or not properly configured
        """
        # Check for Gemini CLI in PATH
        gemini_path = shutil.which("gemini")
        if gemini_path:
            self._gemini_path = gemini_path
            return

        # Check common installation paths
        common_paths = [
            "/usr/local/bin/gemini",
            "/opt/gemini/bin/gemini",
            os.path.expanduser("~/.local/bin/gemini"),
            os.path.expanduser(
                "~/Applications/Gemini.app/Contents/Resources/app/bin/gemini"
            ),
        ]

        for path in common_paths:
            if os.path.isfile(path) and os.access(path, os.X_OK):
                self._gemini_path = path
                return

        # If not found, we'll handle this gracefully in is_available()

    async def execute_step(
        self, step: Step, context: dict[str, Any], files: list[Path] | None = None
    ) -> dict[str, Any]:
        """
        Execute a single step using the Gemini CLI with comprehensive error handling.

        Args:
            step: The Step object containing details for the current step
            context: A dictionary containing runtime context and previous step outputs

        Returns:
            A dictionary representing the output of the step execution with the following structure:
            {
                "success": bool,
                "output": str,
                "error": Optional[str],
                "metadata": Optional[Dict[str, Any]]
            }

        Raises:
            AgentExecutionError: If Gemini CLI fails with specific error context
            IterationTimeoutError: If execution exceeds the configured timeout
        """
        start_time = time.time()

        self.logger.debug(
            f"Starting Gemini CLI execution for step: {step.id}",
            extra={
                "step_id": step.id,
                "model": step.model,
                "timeout": step.timeout,
                "agent_type": "gemini_cli",
            },
        )

        # Ensure Gemini CLI is available
        if not self.is_available():
            error_msg = "Gemini CLI not found or not properly configured"
            self.logger.error(error_msg, extra={"step_id": step.id})
            from ...domain.exceptions import ExecutionErrorContext

            error_context = ExecutionErrorContext(
                execution_id=context.get("execution_id", "unknown"),
                workflow_name=context.get("workflow_name", "unknown"),
                step_id=step.id,
                agent_type="gemini_cli",
            )
            raise AgentExecutionError(
                message=error_msg,
                context=error_context,
                agent_type="gemini_cli",
                step_id=step.id,
            )

        # Validate step configuration
        effective_prompt = step.effective_prompt
        if not effective_prompt or not effective_prompt.strip():
            error_msg = "Step prompt is empty or invalid"
            self.logger.error(error_msg, extra={"step_id": step.id})
            from ...domain.exceptions import ExecutionErrorContext

            error_context = ExecutionErrorContext(
                execution_id=context.get("execution_id", "unknown"),
                workflow_name=context.get("workflow_name", "unknown"),
                step_id=step.id,
                agent_type="gemini_cli",
            )
            raise AgentExecutionError(
                message=error_msg,
                context=error_context,
                agent_type="gemini_cli",
                step_id=step.id,
            )

        prompt = effective_prompt.strip()
        # Use step timeout if explicitly set, otherwise use configurable default
        # If step.timeout is None or the default value (300), use settings
        if step.timeout is None or step.timeout == 300:
            timeout_duration = settings.AGENT_COMMAND_TIMEOUT_SECONDS
        else:
            timeout_duration = step.timeout

        try:
            # Construct the Gemini CLI command
            command = self._build_gemini_command(step, prompt, files or [])

            # Log command construction with enhanced logging service if available
            if self.enhanced_logging_service:
                command_details = {
                    "agent_type": "gemini_cli",
                    "command": command,
                    "timeout_seconds": timeout_duration,
                    "environment_parameters": {
                        "working_directory": os.getcwd(),
                        "gemini_path": self._gemini_path,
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
                f"Executing Gemini CLI command: {' '.join(command)}",
                extra={
                    "step_id": step.id,
                    "command": " ".join(command),
                    "timeout": timeout_duration,
                },
            )

            # Execute command with timeout handling
            result = await self._execute_gemini_command(command, timeout_duration)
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
                    f"Gemini CLI execution completed successfully for step: {step.id}",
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
                    f"Gemini CLI execution failed for step: {step.id}",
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
                    "agent_type": "gemini_cli",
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
            error_msg = f"Unexpected error in Gemini CLI execution: {str(e)}"
            self.logger.error(
                error_msg,
                exc_info=True,
                extra={
                    "step_id": step.id,
                    "error_type": type(e).__name__,
                    "execution_time": execution_time,
                },
            )
            from ...domain.exceptions import ExecutionErrorContext

            error_context = ExecutionErrorContext(
                execution_id=context.get("execution_id", "unknown"),
                workflow_name=context.get("workflow_name", "unknown"),
                step_id=step.id,
                agent_type="gemini_cli",
                execution_state={"execution_time": execution_time},
            )
            raise AgentExecutionError(
                message=error_msg,
                context=error_context,
                agent_type="gemini_cli",
                step_id=step.id,
            ) from e

    def _build_gemini_command(
        self, step: Step, prompt: str, files: list[Path]
    ) -> list[str]:
        """
        Build the Gemini CLI command based on step configuration.

        Args:
            step: The step configuration
            prompt: The processed prompt
            files: A list of paths to files relevant to the step.

        Returns:
            List of command arguments for subprocess execution
        """
        command = [self._gemini_path or "gemini"]

        # Add model specification if provided and available
        # Skip model specification for known unavailable models to use default
        if (
            step.model
            and step.model != "default"
            and step.model not in ["gemini-1.5-flash", "gemini-1.5-pro"]
        ):
            command.extend(["--model", step.model])

        # Include files in the prompt using @ syntax (modern Gemini CLI approach)
        enhanced_prompt = prompt
        if files:
            file_references = []
            for file_path in files:
                # Use @ syntax to reference files in the prompt
                file_references.append(f"@{file_path}")
            enhanced_prompt = (
                f"{prompt}\n\nReferenced files: {' '.join(file_references)}"
            )

        # Add the prompt using -p flag (required for Gemini CLI)
        command.extend(["-p", enhanced_prompt])

        # Note: Gemini CLI doesn't support --timeout argument
        # Timeout is handled at the subprocess level instead

        return command

    async def _execute_gemini_command(
        self, command: list[str], timeout: int
    ) -> dict[str, Any]:
        """
        Execute the Gemini CLI command with proper error handling and timeout.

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
                from ...domain.exceptions import ExecutionErrorContext

                error_context = ExecutionErrorContext(
                    execution_id="unknown",
                    workflow_name="unknown",
                    step_id="unknown",
                    agent_type="gemini_cli",
                )
                raise IterationTimeoutError(
                    message=f"Gemini CLI execution timed out after {timeout} seconds",
                    context=error_context,
                    iteration_number=0,  # Unknown iteration number in this context
                    elapsed_seconds=float(timeout),
                    timeout_seconds=timeout,
                )

            stdout_str = stdout.decode("utf-8").strip()
            stderr_str = stderr.decode("utf-8").strip()

            # Check for API errors in stderr even if return code is 0
            # Gemini CLI sometimes returns 0 even when API calls fail
            has_api_error = stderr_str and (
                "error" in stderr_str.lower()
                or "404" in stderr_str
                or "not found" in stderr_str.lower()
                or "authentication" in stderr_str.lower()
                or "invalid" in stderr_str.lower()
            )

            # Consider it successful only if return code is 0 AND no stderr errors AND we have output
            if process.returncode == 0 and not has_api_error and stdout_str:
                return {
                    "success": True,
                    "output": self._parse_output(stdout_str),
                    "error": None,
                }
            else:
                # Determine error message from stderr or stdout (sometimes errors go to stdout)
                error_message = stderr_str
                if not error_message and not stdout_str:
                    error_message = (
                        f"Gemini CLI exited with code {process.returncode} - no output"
                    )
                elif not error_message and stdout_str:
                    # Sometimes API errors are in stdout, check for error patterns
                    if any(
                        pattern in stdout_str.lower()
                        for pattern in ["error", "not found", "invalid", "failed"]
                    ):
                        error_message = stdout_str
                    else:
                        error_message = (
                            f"Gemini CLI exited with code {process.returncode}"
                        )

                from ...domain.exceptions import ExecutionErrorContext

                error_context = ExecutionErrorContext(
                    execution_id="unknown",
                    workflow_name="unknown",
                    step_id="unknown",
                    agent_type="gemini_cli",
                )
                raise AgentExecutionError(
                    message=error_message,
                    context=error_context,
                    agent_type="gemini_cli",
                    step_id="unknown",
                )

        except FileNotFoundError:
            from ...domain.exceptions import ExecutionErrorContext

            error_context = ExecutionErrorContext(
                execution_id="unknown",
                workflow_name="unknown",
                step_id="unknown",
                agent_type="gemini_cli",
            )
            raise AgentExecutionError(
                message="Gemini CLI executable not found",
                context=error_context,
                agent_type="gemini_cli",
                step_id="unknown",
            )
        except IterationTimeoutError:
            # Re-raise timeout errors
            raise
        except AgentExecutionError:
            # Re-raise agent execution errors
            raise
        except Exception as e:
            from ...domain.exceptions import ExecutionErrorContext

            error_context = ExecutionErrorContext(
                execution_id="unknown",
                workflow_name="unknown",
                step_id="unknown",
                agent_type="gemini_cli",
            )
            raise AgentExecutionError(
                message=f"Failed to execute Gemini CLI command: {str(e)}",
                context=error_context,
                agent_type="gemini_cli",
                step_id="unknown",
            ) from e

    def is_available(self) -> bool:
        """
        Check if the Gemini CLI agent is available and properly configured.

        Returns:
            True if Gemini CLI is available and properly configured, False otherwise
        """
        if not self._gemini_path:
            return False

        # Check if the executable exists and is accessible
        if not os.path.isfile(self._gemini_path) or not os.access(
            self._gemini_path, os.X_OK
        ):
            return False

        # Additional checks could be added here, such as:
        # - Checking for required Gemini CLI version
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
            "agent_type": "gemini_cli",
            "gemini_path": self._gemini_path,
            "available": self.is_available(),
            "version": "1.0.0",  # Could be dynamically determined
        }

    async def health_check(self) -> bool:
        """Performs a health check of the Gemini CLI agent."""
        if not self.is_available():
            return False
        try:
            process = await asyncio.create_subprocess_exec(
                self._gemini_path or "gemini",
                "--version",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, stderr = await process.communicate()
            return process.returncode == 0
        except Exception:
            return False

    def _parse_output(self, output: str) -> Any:
        """
        Parse the output from the Gemini CLI.

        Args:
            output: The raw stdout from the CLI.

        Returns:
            The parsed output, which could be a dict (from JSON), a string, or other data types.
        """
        output = output.strip()

        # 1. Look for JSON code blocks
        json_blocks = re.findall(r"```json\n(.*?)\n```", output, re.DOTALL)
        if json_blocks:
            try:
                return json.loads(json_blocks[0])
            except json.JSONDecodeError:
                self.logger.warning("Found a JSON code block, but failed to parse it.")

        # 2. Look for YAML code blocks
        yaml_blocks = re.findall(r"```(?:yaml|yml)\n(.*?)\n```", output, re.DOTALL)
        if yaml_blocks:
            try:
                return yaml.safe_load(yaml_blocks[0])
            except yaml.YAMLError:
                self.logger.warning("Found a YAML code block, but failed to parse it.")

        # 3. Try to parse the whole output as JSON
        try:
            return json.loads(output)
        except json.JSONDecodeError:
            pass

        # 4. Try to parse the whole output as YAML
        try:
            # A simple check to avoid parsing plain strings as YAML objects
            if output.startswith(("{", "[")) or ":" in output:
                loaded_yaml = yaml.safe_load(output)
                # Make sure we didn't just parse a plain string
                if not isinstance(loaded_yaml, str):
                    return loaded_yaml
        except yaml.YAMLError:
            pass

        # 5. Extract any code blocks
        code_blocks = re.findall(r"```(?:[a-zA-Z]+\n)?(.*?)\n```", output, re.DOTALL)
        if code_blocks:
            return "\n".join(code_blocks)

        # 6. Fallback to the original stripped string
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
