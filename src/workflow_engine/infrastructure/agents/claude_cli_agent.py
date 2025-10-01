import os
import asyncio
import logging
import time
import shutil
from pathlib import Path
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Union

from ...domain.models import Step, OutputType
from ...domain.exceptions import (
    AgentExecutionError,
    IterationTimeoutError,
    ExecutionErrorContext,
)
from ...domain.services.file_output_validation_service import (
    FileOutputValidationService,
    FileOutputValidationConfig,
    FileOutputValidationError,
)
from ...domain.services.output_validation_service import OutputValidationService
from ...domain.services.enhanced_logging_service import EnhancedLoggingService
from ...domain.services.context_processing_service import ContextProcessorFactory
from ...config import settings
from .base_agent import BaseAgent


# Constants
DEFAULT_TIMEOUT_SECONDS = 900  # 15 minutes
MAX_FILE_SIZE_BYTES = 10 * 1024 * 1024  # 10MB
HEALTH_CHECK_TIMEOUT = (
    15  # 15 seconds - reasonable balance between reliability and speed
)
FILE_VALIDATION_TIMEOUT = 10.0  # 10 seconds

# Claude CLI Error patterns
CLAUDE_ERROR_PATTERNS = [
    "credit balance is too low",
    "insufficient credits",
    "rate limit exceeded",
    "unauthorized",
    "authentication failed",
    "api key invalid",
    "quota exceeded",
    "session expired",
    "subscription required",
    "not authenticated",
    "login required",
]

# Claude CLI paths to check
CLAUDE_CLI_PATHS = [
    os.path.expanduser("~/.claude/local/claude"),
    "/usr/local/bin/claude",
    "/opt/claude/bin/claude",
    os.path.expanduser("~/Applications/Claude.app/Contents/Resources/app/bin/claude"),
]


class ClaudeCliAgent(BaseAgent):
    """
    A concrete agent adapter for interacting with Claude CLI via subprocess.

    This agent provides better error handling and removes desktop app dependency
    compared to the SDK integration, while using Claude Code subscription authentication.
    It follows the same subprocess pattern as the Gemini CLI agent.
    """

    def __init__(self, enhanced_logging_service: Optional[EnhancedLoggingService] = None) -> None:
        """Initialize the Claude CLI agent with logging and validation services.

        Args:
            enhanced_logging_service: Optional enhanced logging service for command visibility

        Raises:
            RuntimeError: If Claude CLI validation fails during initialization
        """
        self.logger = logging.getLogger(__name__)
        self._claude_path = None
        self.enhanced_logging_service = enhanced_logging_service
        self._validate_claude_cli_availability()

        # Initialize validation services
        self.file_output_validator = FileOutputValidationService(
            FileOutputValidationConfig(
                strict_mode=False,  # Don't fail execution on file validation errors
                validate_file_permissions=True,
                timeout_seconds=FILE_VALIDATION_TIMEOUT,
            )
        )
        self.output_validator = OutputValidationService()

    def _validate_claude_cli_availability(self) -> None:
        """
        Validate that Claude CLI is properly installed and accessible.

        Raises:
            RuntimeError: If Claude CLI is not found or not properly configured
        """
        # Check for Claude CLI in PATH first
        claude_path = shutil.which("claude")
        if claude_path:
            self._claude_path = claude_path
            return

        # Check common installation paths for Claude Code CLI
        for path in CLAUDE_CLI_PATHS:
            if os.path.isfile(path) and os.access(path, os.X_OK):
                self._claude_path = path
                return

        # If not found, we'll handle this gracefully in is_available()

    async def execute_step(
        self, step: Step, context: Dict[str, Any], files: Optional[List[Path]] = None
    ) -> Dict[str, Any]:
        """
        Execute a single step using the Claude CLI with comprehensive error handling.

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
            AgentExecutionError: If Claude CLI fails with specific error context
            IterationTimeoutError: If execution exceeds the configured timeout
        """
        start_time = time.time()

        self.logger.debug(
            f"Starting Claude CLI execution for step: {step.id}",
            extra={
                "step_id": step.id,
                "model": step.model,
                "timeout": step.timeout,
                "agent_type": "claude_cli",
            },
        )

        # Ensure Claude CLI is available
        if not self.is_available():
            error_msg = "Claude CLI not found or not accessible"
            self.logger.error(error_msg, extra={"step_id": step.id})
            error_context = ExecutionErrorContext(
                execution_id=context.get("execution_id", "unknown"),
                workflow_name=context.get("workflow_name", "unknown"),
                step_id=step.id,
                agent_type="claude_cli",
            )
            raise AgentExecutionError(
                message=error_msg,
                context=error_context,
                agent_type="claude_cli",
                step_id=step.id,
            )

        # Validate step configuration
        effective_prompt = step.effective_prompt
        if not effective_prompt or not effective_prompt.strip():
            error_msg = "Step prompt is empty or invalid"
            self.logger.error(error_msg, extra={"step_id": step.id})
            error_context = ExecutionErrorContext(
                execution_id=context.get("execution_id", "unknown"),
                workflow_name=context.get("workflow_name", "unknown"),
                step_id=step.id,
                agent_type="claude_cli",
            )
            raise AgentExecutionError(
                message=error_msg,
                context=error_context,
                agent_type="claude_cli",
                step_id=step.id,
            )

        prompt = effective_prompt.strip()
        # Use step timeout if explicitly set, otherwise use configurable default
        # If step.timeout is None or the default value (300), use settings
        if step.timeout is None or step.timeout == DEFAULT_TIMEOUT_SECONDS:
            timeout_duration = settings.AGENT_COMMAND_TIMEOUT_SECONDS
        else:
            timeout_duration = step.timeout

        try:
            # Construct the Claude CLI command
            command = self._build_claude_command(step, prompt, files or [])

            # Log command construction with enhanced logging service if available
            if self.enhanced_logging_service:
                command_details = {
                    "agent_type": "claude_cli",
                    "command": command,
                    "timeout_seconds": timeout_duration,
                    "environment_parameters": {
                        "working_directory": os.getcwd(),
                        "claude_path": self._claude_path,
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
                f"Executing Claude CLI command: {' '.join(command)}",
                extra={
                    "step_id": step.id,
                    "command": " ".join(command),
                    "timeout": timeout_duration,
                },
            )

            # Execute command with timeout handling
            result = await self._execute_claude_command(command, timeout_duration)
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
                    f"Claude CLI execution completed successfully for step: {step.id}",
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

                # Prepare execution result
                execution_result = {
                    "success": True,
                    "output": validated_output
                    if hasattr(validated_output, "sanitized_output")
                    else result["output"],
                    "error": None,
                    "metadata": {
                        "agent_type": "claude_cli",
                        "model": step.model,
                        "execution_time": execution_time,
                        "output_length": len(output_str),
                        "file_validation_result": file_validation_result.model_dump()
                        if file_validation_result
                        else None,
                        "command_executed": " ".join(command),
                    },
                }

                return execution_result

            else:
                # Handle CLI execution failure
                execution_time = time.time() - start_time
                error_msg = f"Claude CLI execution failed: {result.get('error', 'Unknown error')}"
                self.logger.error(
                    error_msg,
                    extra={
                        "step_id": step.id,
                        "execution_time": execution_time,
                        "error_type": result.get("error_type", "unknown"),
                        "return_code": result.get("return_code", -1),
                    },
                )
                error_context = ExecutionErrorContext(
                    execution_id=context.get("execution_id", "unknown"),
                    workflow_name=context.get("workflow_name", "unknown"),
                    step_id=step.id,
                    agent_type="claude_cli",
                    execution_phase="agent_command_execution",
                    execution_state={"execution_time": execution_time},
                    timing_info={
                        "execution_duration": execution_time,
                        "timeout_threshold": timeout_duration,
                        "timed_out": False
                    },
                    resource_info={
                        "command": " ".join(command) if 'command' in locals() else "unknown",
                        "claude_path": self._claude_path,
                        "model": step.model
                    }
                )
                raise AgentExecutionError(
                    message=error_msg,
                    context=error_context,
                    agent_type="claude_cli",
                    step_id=step.id,
                )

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
            error_msg = f"Unexpected error in Claude CLI execution: {str(e)}"
            self.logger.error(
                error_msg,
                exc_info=True,
                extra={
                    "step_id": step.id,
                    "error_type": type(e).__name__,
                    "execution_time": execution_time,
                },
            )
            error_context = ExecutionErrorContext(
                execution_id=context.get("execution_id", "unknown"),
                workflow_name=context.get("workflow_name", "unknown"),
                step_id=step.id,
                agent_type="claude_cli",
                execution_state={"execution_time": execution_time},
            )
            raise AgentExecutionError(
                message=error_msg,
                context=error_context,
                agent_type="claude_cli",
                step_id=step.id,
            ) from e

    def _build_claude_command(
        self, step: Step, prompt: str, files: List[Path]
    ) -> List[str]:
        """
        Build the Claude CLI command based on step configuration.

        Args:
            step: The step configuration
            prompt: The processed prompt
            files: A list of paths to files relevant to the step.

        Returns:
            List of command arguments for subprocess execution

        Raises:
            ValueError: If command building fails due to invalid inputs
        """
        if not prompt.strip():
            raise ValueError("Prompt cannot be empty or whitespace-only")

        if not self._claude_path:
            raise ValueError("Claude CLI path not available")

        command = [self._claude_path]

        # Add model specification if provided
        if step.model and step.model != "default":
            command.extend(["--model", step.model])

        # Add print mode for non-interactive output (must be last before prompt)
        command.extend(["-p"])

        # Process context using the new lightweight context system
        enhanced_prompt = prompt

        # Priority 1: Use new context system if available
        if step.context:
            try:
                context_processor = ContextProcessorFactory.create_processor("claude_cli")
                context_addition = context_processor.process_context(step.context)
                enhanced_prompt = f"{prompt}{context_addition}"

                self.logger.debug(
                    f"Applied context processing for step {step.id}",
                    extra={
                        "step_id": step.id,
                        "context_format": step.context.format,
                        "context_preview": step.context.content[:100] + "..." if len(step.context.content) > 100 else step.context.content
                    }
                )
            except Exception as e:
                self.logger.warning(f"Failed to process context for step {step.id}: {e}")
                # Fall through to legacy behavior

        # Priority 2: Legacy file handling (deprecated) - only if no context
        elif files:
            self.logger.warning(
                f"Using deprecated file_patterns behavior for step {step.id}. "
                f"Consider migrating to the new context system for better performance."
            )

            file_contents = []
            for file_path in files:
                try:
                    if not file_path.exists():
                        self.logger.warning(f"File does not exist: {file_path}")
                        continue

                    if not file_path.is_file():
                        self.logger.warning(f"Path is not a file: {file_path}")
                        continue

                    # Check file size to prevent memory issues
                    if file_path.stat().st_size > MAX_FILE_SIZE_BYTES:
                        self.logger.warning(f"File too large, skipping: {file_path}")
                        continue

                    with open(file_path, "r", encoding="utf-8") as f:
                        content = f.read()
                    file_contents.append(f"--- {file_path.name} ---\n{content}")
                except (OSError, UnicodeDecodeError) as e:
                    self.logger.warning(f"Could not read file {file_path}: {e}")

            if file_contents:
                enhanced_prompt = (
                    f"{prompt}\n\nHere are the contents of the relevant files:\n\n"
                    + "\n\n".join(file_contents)
                )

        # Add the prompt as the final argument
        command.append(enhanced_prompt)

        return command

    async def _execute_claude_command(
        self, command: List[str], timeout: int
    ) -> Dict[str, Any]:
        """
        Execute the Claude CLI command with proper error handling and timeout.

        Args:
            command: The command to execute
            timeout: Maximum execution time in seconds

        Returns:
            Dictionary containing execution results
        """
        start_time = time.time()
        try:
            # Prepare environment for subscription authentication
            subprocess_env = self._prepare_subscription_environment()

            process = await asyncio.create_subprocess_exec(
                *command,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=os.getcwd(),  # Execute in current working directory
                env=subprocess_env,  # Use cleaned environment for subscription authentication
            )

            try:
                stdout, stderr = await asyncio.wait_for(
                    process.communicate(), timeout=timeout
                )
            except asyncio.TimeoutError:
                execution_time = time.time() - start_time
                process.kill()
                await process.wait()

                # Enhanced timeout error context
                error_context = ExecutionErrorContext(
                    execution_id="unknown",
                    workflow_name="unknown",
                    step_id="unknown",
                    agent_type="claude_cli",
                    execution_phase="agent_command_timeout",
                    timing_info={
                        "execution_duration": execution_time,
                        "timeout_threshold": timeout,
                        "timed_out": True,
                        "timeout_detected_at": datetime.now(timezone.utc).isoformat()
                    },
                    resource_info={
                        "command": " ".join(command) if 'command' in locals() else "unknown",
                        "claude_path": self._claude_path,
                        "process_killed": True
                    }
                )

                # Log timeout detection with enhanced logging if available
                if self.enhanced_logging_service:
                    self.enhanced_logging_service.log_timeout_detection(
                        execution_id="unknown",
                        workflow_name="unknown",
                        timeout_type="agent_command",
                        elapsed_seconds=execution_time,
                        timeout_seconds=timeout
                    )

                raise IterationTimeoutError(
                    message=f"Claude CLI execution timed out after {timeout} seconds (actual: {execution_time:.2f}s)",
                    context=error_context,
                    iteration_number=1,
                    elapsed_seconds=execution_time,
                    timeout_seconds=timeout,
                )

            stdout_str = stdout.decode("utf-8").strip()
            stderr_str = stderr.decode("utf-8").strip()

            # Parse the response and detect errors
            return self._parse_claude_response(
                stdout_str, stderr_str, process.returncode
            )

        except IterationTimeoutError:
            # Re-raise timeout errors as-is
            raise
        except Exception as e:
            error_context = ExecutionErrorContext(
                execution_id="unknown",
                workflow_name="unknown",
                step_id="unknown",
                agent_type="claude_cli",
            )
            raise AgentExecutionError(
                message=f"Failed to execute Claude CLI command: {str(e)}",
                context=error_context,
                agent_type="claude_cli",
                step_id="unknown",
            ) from e

    def _parse_claude_response(
        self, stdout: str, stderr: str, return_code: int
    ) -> Dict[str, Any]:
        """
        Parse Claude CLI response with comprehensive error detection.

        Claude CLI may return errors as text in stdout rather than failing with non-zero exit codes.
        This method detects various error patterns that indicate API or authentication issues.
        """
        # Check for error patterns in stdout (Claude CLI often puts errors there)
        has_api_error = any(
            pattern in stdout.lower() for pattern in CLAUDE_ERROR_PATTERNS
        )

        # Check for authentication/connection issues in stderr
        has_auth_error = stderr and any(
            error_word in stderr.lower()
            for error_word in ["error", "failed", "authentication", "unauthorized"]
        )

        # Classify the error type
        error_type = "unknown"
        if has_api_error:
            error_type = self._classify_error_type(stdout)
        elif has_auth_error:
            error_type = "authentication"
        elif return_code != 0:
            error_type = "cli_error"

        # Consider it a failure if we have a non-zero return code, API errors, or auth errors
        if return_code != 0 or has_api_error or has_auth_error:
            return {
                "success": False,
                "error": stdout
                if has_api_error
                else (stderr if stderr else "Unknown error"),
                "return_code": return_code,
                "error_type": error_type,
            }

        # Success case - ensure we have some output
        if not stdout.strip():
            return {
                "success": False,
                "error": "Claude CLI returned empty output",
                "return_code": return_code,
                "error_type": "empty_response",
            }

        return {
            "success": True,
            "output": stdout,
            "metadata": {
                "return_code": return_code,
                "stderr": stderr if stderr else None,
            },
        }

    def _classify_error_type(self, error_text: str) -> str:
        """Classify the type of error based on the error message."""
        lower_text = error_text.lower()

        if (
            "credit balance is too low" in lower_text
            or "insufficient credits" in lower_text
        ):
            return "insufficient_credits"
        elif "rate limit" in lower_text:
            return "rate_limit"
        elif "unauthorized" in lower_text or "authentication" in lower_text:
            return "authentication"
        elif "quota exceeded" in lower_text:
            return "quota_exceeded"
        elif "session expired" in lower_text or "login required" in lower_text:
            return "session_expired"
        else:
            return "api_error"

    def is_available(self) -> bool:
        """
        Check if the Claude CLI agent is available and properly configured.

        Claude CLI uses Claude Code subscription authentication, so no API key is required.

        Returns:
            True if Claude CLI is available and accessible, False otherwise
        """
        if not self._claude_path:
            return False

        # Check if the executable exists and is accessible
        if not os.path.isfile(self._claude_path) or not os.access(
            self._claude_path, os.X_OK
        ):
            return False

        # Claude CLI uses desktop app authentication, no additional checks needed
        return True

    def get_agent_info(self) -> Dict[str, Any]:
        """
        Get information about this agent instance.

        Returns:
            Dictionary containing agent metadata
        """
        return {
            "agent_type": "claude_cli",
            "claude_path": self._claude_path,
            "available": self.is_available(),
            "authentication": "claude_code_subscription",
            "version": "1.0.0",
        }

    async def health_check(self) -> bool:
        """
        Performs a health check of the Claude CLI agent.

        Uses a lightweight approach that checks if Claude CLI is available and accessible
        without making actual API calls that might be slow or rate-limited.
        """
        import time
        import os

        if not self.is_available():
            self.logger.debug("Health check failed: agent not available")
            return False

        # For Claude CLI, the primary check is that the executable exists and is accessible
        # since it uses Claude Code subscription authentication automatically
        start_time = time.time()

        try:
            # Quick check: verify the CLI path still exists and is executable
            if not os.path.isfile(self._claude_path) or not os.access(
                self._claude_path, os.X_OK
            ):
                self.logger.debug("Health check failed: Claude CLI not accessible")
                return False

            # Quick process test: try to start the process with --help (very fast)
            command = [self._claude_path, "--help"]
            self.logger.debug(
                f"Starting lightweight health check with {HEALTH_CHECK_TIMEOUT}s timeout"
            )

            # Prepare environment for subscription authentication
            subprocess_env = self._prepare_subscription_environment()

            process = await asyncio.create_subprocess_exec(
                *command,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                env=subprocess_env,  # Use cleaned environment for subscription authentication
            )

            stdout, stderr = await asyncio.wait_for(
                process.communicate(), timeout=HEALTH_CHECK_TIMEOUT
            )

            execution_time = time.time() - start_time
            stdout_str = stdout.decode()
            stderr_str = stderr.decode()

            self.logger.debug(
                f"Health check completed in {execution_time:.2f}s, return_code: {process.returncode}"
            )

            # For --help, we expect return code 0 and some help text
            help_text_present = (
                "usage" in stdout_str.lower()
                or "help" in stdout_str.lower()
                or "claude" in stdout_str.lower()
            )

            result = process.returncode == 0 and help_text_present
            self.logger.debug(
                f"Health check result: {result} (help_text_present: {help_text_present})"
            )
            return result

        except asyncio.TimeoutError:
            execution_time = time.time() - start_time
            self.logger.warning(f"Health check timed out after {execution_time:.2f}s")
            return False
        except Exception as e:
            execution_time = time.time() - start_time
            self.logger.warning(
                f"Health check failed after {execution_time:.2f}s: {str(e)}"
            )
            return False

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

    def _prepare_subscription_environment(self) -> Dict[str, str]:
        """
        Prepare environment variables for Claude CLI subprocess to ensure subscription authentication.

        Claude Code has authentication precedence: ANTHROPIC_API_KEY > OAuth token > Subscription
        To force subscription authentication, we must remove any API key environment variables.

        Returns:
            Dict[str, str]: Clean environment dictionary with API key variables removed
        """
        # Start with a copy of the current environment
        env = os.environ.copy()

        # List of environment variables that could force API key authentication
        api_key_vars = [
            "ANTHROPIC_API_KEY",
            "CLAUDE_API_KEY",
            "ANTHROPIC_API_TOKEN",
            "CLAUDE_API_TOKEN",
        ]

        # Track which variables we're removing for logging
        removed_vars = []

        # Remove API key environment variables to force subscription authentication
        for var in api_key_vars:
            if var in env:
                removed_vars.append(var)
                del env[var]

        # Log authentication method being enforced
        if removed_vars:
            self.logger.debug(
                f"Forcing Claude CLI subscription authentication by removing API key environment variables: {removed_vars}",
                extra={
                    "authentication_method": "subscription",
                    "removed_api_key_vars": removed_vars,
                    "agent_type": "claude_cli",
                },
            )
        else:
            self.logger.debug(
                "Claude CLI using subscription authentication (no API key variables found)",
                extra={
                    "authentication_method": "subscription",
                    "agent_type": "claude_cli",
                },
            )

        return env
