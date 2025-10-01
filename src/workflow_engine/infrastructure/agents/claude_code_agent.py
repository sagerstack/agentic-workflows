import os
import asyncio
import logging
import time
from pathlib import Path
from typing import Any, Dict, Optional
from claude_code_sdk import (
    ClaudeSDKClient,
    ClaudeCodeOptions,
    ClaudeSDKError,
    CLIConnectionError,
    CLIJSONDecodeError,
    CLINotFoundError,
)

from ...domain.models import Step, OutputType
from ...domain.exceptions import AgentExecutionError, IterationTimeoutError
from ...domain.services.file_output_validation_service import (
    FileOutputValidationService,
    FileOutputValidationConfig,
    FileOutputValidationError,
)
from ...domain.services.output_validation_service import OutputValidationService
from ...config import settings
from .base_agent import BaseAgent


class ClaudeCodeAgent(BaseAgent):
    """
    A concrete agent adapter for interacting with Claude Code via its SDK.

    This agent provides comprehensive error handling, timeout management, and
    structured logging for Claude Code interactions. It supports various
    Claude Code operations including chat, code generation, and file operations.
    """

    def __init__(self):
        """Initialize the Claude Code agent with logging and validation services."""
        self.logger = logging.getLogger(__name__)
        # ClaudeSDKClient is initialized within execute_step for async context management

        # Initialize validation services
        self.file_output_validator = FileOutputValidationService(
            FileOutputValidationConfig(
                strict_mode=False,  # Don't fail execution on file validation errors
                validate_file_permissions=True,
                timeout_seconds=10.0,
            )
        )
        self.output_validator = OutputValidationService()

    async def execute_step(
        self, step: Step, context: dict[str, Any], files: list[Path] | None = None
    ) -> dict[str, Any]:
        """
        Execute a single step using the Claude Code SDK with comprehensive error handling.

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
            AgentExecutionError: If Claude Code SDK fails with specific error context
            IterationTimeoutError: If execution exceeds the configured timeout
        """
        start_time = time.time()

        self.logger.debug(
            f"Starting Claude Code execution for step: {step.id}",
            extra={
                "step_id": step.id,
                "model": step.model,
                "timeout": step.timeout,
                "agent_type": "claude_code",
            },
        )

        # Ensure API key is available
        if not self.is_available():
            error_msg = "ANTHROPIC_API_KEY not set or invalid"
            self.logger.error(error_msg, extra={"step_id": step.id})
            from ...domain.exceptions import ExecutionErrorContext

            error_context = ExecutionErrorContext(
                execution_id=context.get("execution_id", "unknown"),
                workflow_name=context.get("workflow_name", "unknown"),
                step_id=step.id,
                agent_type="claude_code",
            )
            raise AgentExecutionError(
                message=error_msg,
                context=error_context,
                agent_type="claude_code",
                step_id=step.id,
                error_context={"missing_config": "ANTHROPIC_API_KEY"},
            )

        # Validate step configuration using new prompt field
        effective_prompt = step.effective_prompt
        if not effective_prompt or not effective_prompt.strip():
            error_msg = "Step prompt is empty or invalid"
            self.logger.error(error_msg, extra={"step_id": step.id})
            from ...domain.exceptions import ExecutionErrorContext

            error_context = ExecutionErrorContext(
                execution_id=context.get("execution_id", "unknown"),
                workflow_name=context.get("workflow_name", "unknown"),
                step_id=step.id,
                agent_type="claude_code",
            )
            raise AgentExecutionError(
                message=error_msg,
                context=error_context,
                agent_type="claude_code",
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

        if files:
            file_content = []
            for file_path in files:
                try:
                    with open(file_path, "r") as f:
                        content = f.read()
                    file_content.append(f"--- {file_path.name} ---\n{content}")
                except Exception as e:
                    self.logger.warning(f"Could not read file {file_path}: {e}")

            if file_content:
                prompt = f"{prompt}\n\nHere are the contents of the relevant files:\n\n{''.join(file_content)}"

        try:
            # Configure Claude Code options
            model = step.model or "claude-3-sonnet-20240229"

            options = ClaudeCodeOptions(
                permission_mode="bypassPermissions",  # For development/testing
                model=model,
            )

            full_response_content = []
            execution_time = 0

            async with ClaudeSDKClient(options=options) as client:
                # Send query with timeout handling
                try:
                    await asyncio.wait_for(
                        client.query(prompt), timeout=timeout_duration
                    )
                except asyncio.TimeoutError:
                    execution_time = time.time() - start_time
                    error_msg = (
                        f"Claude Code query timed out after {timeout_duration} seconds"
                    )
                    self.logger.error(
                        error_msg,
                        extra={
                            "step_id": step.id,
                            "timeout_duration": timeout_duration,
                            "execution_time": execution_time,
                        },
                    )
                    from ...domain.exceptions import ExecutionErrorContext

                    error_context = ExecutionErrorContext(
                        execution_id=context.get("execution_id", "unknown"),
                        workflow_name=context.get("workflow_name", "unknown"),
                        step_id=step.id,
                        agent_type="claude_code",
                    )
                    raise IterationTimeoutError(
                        message=error_msg,
                        context=error_context,
                        iteration_number=context.get("current_iteration", 0),
                        elapsed_seconds=execution_time,
                        timeout_seconds=timeout_duration,
                    )

                # Process response with timeout handling
                try:

                    async def process_response():
                        async for message in client.receive_response():
                            if hasattr(message, "content") and message.content:
                                for block in message.content:
                                    if hasattr(block, "text") and block.text:
                                        full_response_content.append(block.text)

                    await asyncio.wait_for(process_response(), timeout=timeout_duration)
                except asyncio.TimeoutError:
                    execution_time = time.time() - start_time
                    error_msg = f"Claude Code response processing timed out after {timeout_duration} seconds"
                    self.logger.error(
                        error_msg,
                        extra={
                            "step_id": step.id,
                            "timeout_duration": timeout_duration,
                            "execution_time": execution_time,
                        },
                    )
                    from ...domain.exceptions import ExecutionErrorContext

                    error_context = ExecutionErrorContext(
                        execution_id=context.get("execution_id", "unknown"),
                        workflow_name=context.get("workflow_name", "unknown"),
                        step_id=step.id,
                        agent_type="claude_code",
                    )
                    raise IterationTimeoutError(
                        message=error_msg,
                        context=error_context,
                        iteration_number=context.get("current_iteration", 0),
                        elapsed_seconds=execution_time,
                        timeout_seconds=timeout_duration,
                    )

            execution_time = time.time() - start_time
            output_text = "".join(full_response_content).strip()

            if not output_text:
                self.logger.warning(
                    "Claude Code returned empty response",
                    extra={
                        "step_id": step.id,
                        "execution_time": execution_time,
                        "prompt_length": len(prompt),
                    },
                )

            # Validate file outputs if step expects file generation
            file_validation_result = None
            if step.has_file_outputs:
                file_validation_result = self._validate_file_outputs(
                    step, context, execution_time
                )

            # Validate general output
            validated_output = self.output_validator.validate_and_sanitize(
                output_text, step
            )

            # Enhanced logging with conversation content
            self.logger.info(
                f"Claude Code execution completed successfully for step: {step.id}",
                extra={
                    "step_id": step.id,
                    "execution_time": execution_time,
                    "output_length": len(output_text),
                    "model": step.model,
                    "file_outputs_validated": file_validation_result is not None,
                    "file_validation_passed": file_validation_result.is_valid
                    if file_validation_result
                    else None,
                    # Enhanced conversation logging
                    "conversation_data": {
                        "prompt": prompt[:500] + "..."
                        if len(prompt) > 500
                        else prompt,  # Truncate long prompts
                        "output": output_text[:1000] + "..."
                        if len(output_text) > 1000
                        else output_text,  # Truncate long outputs
                        "full_prompt_length": len(prompt),
                        "full_output_length": len(output_text),
                    },
                },
            )

            # Prepare execution result
            result = {
                "success": True,
                "output": validated_output
                if hasattr(validated_output, "sanitized_output")
                else output_text,
                "error": None,
                "metadata": {
                    "agent_type": "claude_code",
                    "model": step.model,
                    "execution_time": execution_time,
                    "output_length": len(output_text),
                    "file_validation_result": file_validation_result.model_dump()
                    if file_validation_result
                    else None,
                },
            }

            return result

        except IterationTimeoutError:
            # Re-raise timeout errors as-is
            raise
        except AgentExecutionError:
            # Re-raise agent execution errors as-is
            raise
        except (
            ClaudeSDKError,
            CLIConnectionError,
            CLIJSONDecodeError,
            CLINotFoundError,
        ) as e:
            execution_time = time.time() - start_time
            error_msg = f"Claude SDK error during execution: {str(e)}"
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
                agent_type="claude_code",
                execution_state={"execution_time": execution_time},
            )
            raise AgentExecutionError(
                message=error_msg,
                context=error_context,
                agent_type="claude_code",
                step_id=step.id,
                error_context={
                    "error_type": type(e).__name__,
                    "execution_time": execution_time,
                    "original_error": str(e),
                },
            ) from e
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
            error_msg = f"Unexpected error in Claude Code execution: {str(e)}"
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
                agent_type="claude_code",
                execution_state={"execution_time": execution_time},
            )
            raise AgentExecutionError(
                message=error_msg,
                context=error_context,
                agent_type="claude_code",
                step_id=step.id,
                error_context={
                    "error_type": type(e).__name__,
                    "execution_time": execution_time,
                    "original_error": str(e),
                },
            ) from e

    def is_available(self) -> bool:
        """
        Checks if the Claude Code agent is available by verifying the ANTHROPIC_API_KEY.

        Returns:
            True if the ANTHROPIC_API_KEY is set, False otherwise.
        """
        return os.getenv("ANTHROPIC_API_KEY") is not None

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

    async def health_check(self) -> bool:
        """Performs a health check of the Claude Code agent."""
        if not self.is_available():
            return False
        try:
            async with ClaudeSDKClient() as client:
                # A lightweight call to check connectivity and authentication
                await client.query("hello")
            return True
        except Exception:
            return False
