"""Enhanced ExecuteWorkflowUseCase with multi-iteration support and comprehensive domain service integration."""

import asyncio
import logging
from datetime import datetime, timezone
from typing import Dict, Any, Optional, List, Callable, Union
from uuid import uuid4
from pathlib import Path

from ..services import WorkflowParser, AgentFactory, FileSystem
from workflow_engine.domain.models.execution_context import WorkflowExecutionContext, ExecutionStatus, StepExecutionResult
from workflow_engine.domain.models.workflow import Workflow, ExecutionMode
from workflow_engine.domain.models.step import Step
from workflow_engine.domain.services.variable_substitution_service import VariableSubstitutionService
from workflow_engine.domain.services.universal_substitution_service import UniversalSubstitutionService
from workflow_engine.domain.services.iteration_management_service import (
    IterationManagementService,
    IterationDecision,
    ResourceConstraints,
    TerminationCondition,
)
from workflow_engine.domain.services.output_validation_service import OutputValidationService
from workflow_engine.domain.services.file_output_validation_service import (
    FileOutputValidationService,
    FileOutputValidationError
)
from workflow_engine.domain.services.file_processing_service import FileProcessingService, FileDiscoveryConfig
from workflow_engine.domain.services.metrics_service import MetricsService
from workflow_engine.domain.services.timeout_management_service import TimeoutManagementService
from workflow_engine.domain.services.file_processing_service import (
    FileProcessingService,
    FileProcessingOptions,
)
from workflow_engine.domain.services.conversation_markdown_service import ConversationMarkdownService
from workflow_engine.domain.services.enhanced_logging_service import EnhancedLoggingService
from workflow_engine.domain.services.template_service import TemplateService
from workflow_engine.config import settings
from workflow_engine.domain.exceptions import (
    WorkflowExecutionError,
    ExecutionErrorContext,
    ErrorSeverity,
    ErrorRecoveryStrategy,
    ExecutionTimeoutError,
    StepExecutionError,
    ExecutionStateError,
    AgentExecutionError,
    IterationTimeoutError,
    VariableSubstitutionError,
)
from workflow_engine.domain.events.base import DomainEvent

class ExecuteWorkflowUseCase:
    """Orchestrates the execution of a workflow from a file."""

    def __init__(
        self,
        workflow_parser: WorkflowParser,
        agent_factory: AgentFactory,
        file_system: FileSystem,
        variable_substitution_service: VariableSubstitutionService,
        iteration_management_service: IterationManagementService,
        output_validation_service: OutputValidationService,
        file_processing_service: FileProcessingService,
        metrics_service: MetricsService,
        timeout_management_service: TimeoutManagementService,
        conversation_markdown_service: ConversationMarkdownService,
        enhanced_logging_service: EnhancedLoggingService,
        template_service: TemplateService,
    ):
        self._workflow_parser = workflow_parser
        self._agent_factory = agent_factory
        self._file_system = file_system
        self._variable_substitution_service = variable_substitution_service
        # Initialize universal substitution service
        self._universal_substitution_service = UniversalSubstitutionService(variable_substitution_service)
        self._iteration_management_service = iteration_management_service
        self._output_validation_service = output_validation_service
        self._file_processing_service = file_processing_service
        self._metrics_service = metrics_service
        self._timeout_management_service = timeout_management_service
        self._conversation_markdown_service = conversation_markdown_service
        self._enhanced_logging_service = enhanced_logging_service
        self._template_service = template_service
        self.logger = logging.getLogger(__name__)

        # Track incremental conversation state
        self._incremental_conversation_filepath: Optional[str] = None
        self._total_step_counter = 0

    async def execute(self, workflow_path: str, initial_context: Optional[Dict[str, Any]] = None, retries: int = 0, execution_id: Optional[str] = None) -> WorkflowExecutionContext:
        """
        Executes a workflow, supporting multiple iterations.

        This method orchestrates the complete workflow execution lifecycle:
        1. Reads and parses the workflow definition from the specified file
        2. Initializes a WorkflowExecutionContext to manage state across iterations
        3. Enters an iteration loop, managed by IterationManagementService
        4. For each iteration, executes all steps with proper variable substitution
        5. Handles agent interactions with comprehensive error handling
        6. Updates the execution context with step results and iteration status
        7. Returns the final WorkflowExecutionContext with complete execution history

        Args:
            workflow_path: Path to the YAML workflow definition file
            initial_context: Optional initial context variables for the workflow
            retries: Number of times to retry the workflow on timeout
            execution_id: Optional execution ID to use for the workflow execution

        Returns:
            WorkflowExecutionContext containing the complete execution history and results

        Raises:
            WorkflowExecutionError: If workflow execution fails due to configuration or system errors
            ExecutionTimeoutError: If execution exceeds configured timeout limits
        """
        logger = logging.getLogger(__name__)
        
        if initial_context is None:
            initial_context = {}

        try:
            # Parse workflow definition
            workflow_content = self._file_system.read_file(workflow_path)
            workflow = self._workflow_parser.parse(workflow_content)
            
            logger.info(
                f"Starting workflow execution: {workflow.name}",
                extra={
                    "workflow_name": workflow.name,
                    "execution_mode": workflow.settings.execution_mode.value,
                    "max_iterations": workflow.settings.max_iterations,
                    "step_count": len(workflow.steps)
                }
            )

            # Initialize WorkflowExecutionContext
            context = WorkflowExecutionContext(
                execution_id=execution_id or str(uuid4()),
                workflow=workflow,
                status=ExecutionStatus.PENDING,
                global_context=initial_context,
            )

            # Set execution context for correlation logging
            self._enhanced_logging_service.set_execution_context(context.execution_id, workflow.name)

            self._metrics_service.track_workflow_start(context.execution_id, workflow.name)

            # Initialize incremental conversation document if enabled
            if settings.GENERATE_CONVERSATION_MARKDOWN:
                self._initialize_incremental_conversation(context, workflow)

            try:
                await asyncio.wait_for(
                    self._run_iterations(workflow, context),
                    timeout=context.max_duration_seconds
                )
            except asyncio.TimeoutError:
                context.status = ExecutionStatus.TIMEOUT
                context.error_message = f"Workflow execution timed out after {context.max_duration_seconds} seconds"
                logger.error(context.error_message, extra={"workflow_name": workflow.name})

                # Handle timeout in incremental conversation
                if settings.GENERATE_CONVERSATION_MARKDOWN and self._incremental_conversation_filepath:
                    self._handle_workflow_failure_in_conversation(context)

                if retries > 0:
                    logger.info(f"Retrying workflow... ({retries} retries left)")
                    return await self.execute(workflow_path, initial_context, retries - 1, execution_id=context.execution_id)
                # Return context with timeout status instead of raising exception
                return context

            # Finalize execution
            context.complete_execution()
            if context.status == ExecutionStatus.RUNNING:
                context.status = ExecutionStatus.COMPLETED

            self._metrics_service.track_workflow_end(context.execution_id, context.status == ExecutionStatus.COMPLETED)

            # Finalize incremental conversation document
            if settings.GENERATE_CONVERSATION_MARKDOWN and self._incremental_conversation_filepath:
                self._finalize_incremental_conversation(context)

            logger.info(
                f"Workflow execution completed: {context.status.value}",
                extra={
                    "workflow_name": workflow.name,
                    "final_status": context.status.value,
                    "total_iterations": context.current_iteration,
                    "execution_duration": context.duration_seconds
                }
            )

            return context

        except WorkflowExecutionError:
            # Re-raise workflow execution errors without wrapping
            raise
        except Exception as e:
            logger.error(
                f"Workflow execution failed: {str(e)}",
                exc_info=True,
                extra={
                    "workflow_path": workflow_path,
                    "error_type": type(e).__name__
                }
            )

            # Handle general failure in incremental conversation
            if settings.GENERATE_CONVERSATION_MARKDOWN and self._incremental_conversation_filepath and 'context' in locals():
                context.status = ExecutionStatus.FAILED
                context.error_message = str(e)
                self._handle_workflow_failure_in_conversation(context)

            # Create comprehensive error context with rich Phase 3 context
            error_context = self._create_rich_error_context(
                execution_id=execution_id or str(uuid4()),
                workflow_name=workflow.name if 'workflow' in locals() else "unknown",
                workflow_context=context if 'context' in locals() else None,
                execution_phase="workflow_execution",
                error_exception=e
            )

            workflow_error = WorkflowExecutionError(
                message=f"Failed to execute workflow: {str(e)}",
                context=error_context,
                cause=e
            )

            # Log the workflow execution error with enhanced context
            self._enhanced_logging_service.log_workflow_execution_error(workflow_error)

            raise workflow_error
        finally:
            # Clear execution context when done
            self._enhanced_logging_service.clear_execution_context()

    def save_context(self, context: WorkflowExecutionContext, path: str) -> None:
        """Saves the execution context to a file."""
        self._file_system.write_file(path, context.model_dump_json(indent=2))

    def load_context(self, path: str) -> WorkflowExecutionContext:
        """Loads the execution context from a file."""
        content = self._file_system.read_file(path)
        return WorkflowExecutionContext.model_validate_json(content)

    async def _run_iterations(self, workflow: Workflow, context: WorkflowExecutionContext) -> None:
        """Runs the main iteration loop for the workflow with comprehensive iteration-level exception handling."""
        logger = logging.getLogger(__name__)
        context.start_execution()

        while True:
            iteration_number = None
            try:
                iteration_decision = self._iteration_management_service.should_start_next_iteration(context)

                if not iteration_decision.should_continue:
                    logger.info(
                        f"Iteration loop terminating: {iteration_decision.reason.value}",
                        extra={
                            "workflow_name": workflow.name,
                            "current_iteration": context.current_iteration,
                            "termination_reason": iteration_decision.reason.value
                        }
                    )
                    break

                iteration_number = context.start_iteration()
                logger.info(
                    f"Starting iteration {iteration_number}",
                    extra={
                        "workflow_name": workflow.name,
                        "iteration_number": iteration_number,
                        "step_count": len(workflow.steps)
                    }
                )

                self._metrics_service.track_iteration_start(context.execution_id, iteration_number)

                # Check for iteration timeout before starting
                timeout_result = self._timeout_management_service.check_workflow_timeout(context)
                if timeout_result.timed_out:
                    # Create timeout error with rich context
                    error_context = self._create_rich_error_context(
                        execution_id=context.execution_id,
                        workflow_name=workflow.name,
                        workflow_context=context,
                        execution_phase="iteration_timeout_check",
                        current_iteration=iteration_number
                    )

                    timeout_error = IterationTimeoutError(
                        message=f"Iteration {iteration_number} skipped due to workflow timeout",
                        context=error_context,
                        iteration_number=iteration_number,
                        elapsed_seconds=timeout_result.elapsed_seconds,
                        timeout_seconds=workflow.settings.max_duration
                    )

                    # Log timeout with enhanced logging
                    self._enhanced_logging_service.log_workflow_execution_error(timeout_error)

                    # Also log timeout detection
                    self._enhanced_logging_service.log_timeout_detection(
                        execution_id=context.execution_id,
                        workflow_name=workflow.name,
                        timeout_type="iteration",
                        elapsed_seconds=timeout_result.elapsed_seconds,
                        timeout_seconds=workflow.settings.max_duration
                    )

                    context.status = ExecutionStatus.TIMEOUT
                    break

                # Execute iteration steps with exception handling
                iteration_success = await self._execute_iteration_steps(
                    workflow, context, iteration_number
                )

                if not iteration_success:
                    logger.warning(
                        f"Iteration {iteration_number} failed, terminating workflow",
                        extra={
                            "workflow_name": workflow.name,
                            "iteration_number": iteration_number
                        }
                    )
                    context.status = ExecutionStatus.FAILED
                    break

            except IterationTimeoutError:
                # Re-raise timeout errors as they are already properly handled
                raise
            except Exception as e:
                # Handle unexpected iteration-level exceptions
                error_context = self._create_rich_error_context(
                    execution_id=context.execution_id,
                    workflow_name=workflow.name,
                    workflow_context=context,
                    execution_phase="iteration_execution",
                    current_iteration=iteration_number,
                    error_exception=e
                )

                iteration_error = WorkflowExecutionError(
                    message=f"Unexpected error in iteration {iteration_number or 'unknown'}: {str(e)}",
                    context=error_context,
                    cause=e
                )

                # Log the iteration-level error
                self._enhanced_logging_service.log_workflow_execution_error(iteration_error)

                logger.error(
                    f"Iteration {iteration_number or 'unknown'} failed with unexpected error",
                    exc_info=True,
                    extra={
                        "workflow_name": workflow.name,
                        "iteration_number": iteration_number,
                        "error_type": type(e).__name__
                    }
                )

                context.status = ExecutionStatus.FAILED
                break

    async def _get_healthy_agent(self, step: Step) -> Optional[Any]:
        """Gets a healthy agent for a step, trying the primary and then fallback agent."""
        # Try primary agent
        primary_agent = self._agent_factory.create_agent(step.agent)
        if await primary_agent.health_check():
            return primary_agent

        logger = logging.getLogger(__name__)
        logger.warning(
            f"Primary agent {step.agent} for step {step.id} is not healthy.",
            extra={"step_id": step.id, "agent_type": str(step.agent)}
        )

        # Try fallback agent
        if step.fallback_agent:
            fallback_agent = self._agent_factory.create_agent(step.fallback_agent)
            if await fallback_agent.health_check():
                logger.info(
                    f"Using fallback agent {step.fallback_agent.value} for step {step.id}.",
                    extra={"step_id": step.id, "fallback_agent": step.fallback_agent.value}
                )
                return fallback_agent
            else:
                logger.error(
                    f"Fallback agent {step.fallback_agent.value} for step {step.id} is also not healthy.",
                    extra={"step_id": step.id, "fallback_agent": step.fallback_agent.value}
                )

        return None

    async def _execute_iteration_steps(
        self,
        workflow: Workflow,
        context: WorkflowExecutionContext,
        iteration_number: int
    ) -> bool:
        """
        Execute all steps in a single iteration with comprehensive error handling.

        Args:
            workflow: The workflow definition containing steps to execute
            context: The execution context for state management
            iteration_number: The current iteration number

        Returns:
            True if all steps executed successfully, False otherwise
        """
        logger = logging.getLogger(__name__)
        current_iteration_outputs: Dict[str, Any] = {}
        step_results: List[StepExecutionResult] = []
        
        for step in workflow.steps:
            try:
                # Prepare variable substitution context with workflow inputs and step outputs
                substitution_context = {}

                # Add workflow inputs to substitution context
                # FIXED US-007: Use CLI/runtime context values, intelligently handle fallbacks
                for workflow_input in workflow.inputs:
                    # Always prioritize runtime value from global_context
                    # This ensures CLI parameters persist across all iterations
                    runtime_value = context.global_context.get(workflow_input.name)
                    if runtime_value is not None:
                        substitution_context[workflow_input.name] = runtime_value
                    else:
                        # Handle missing runtime values intelligently
                        yaml_value = workflow_input.value

                        # Check if YAML value is a placeholder instruction (contains "use --input" or similar patterns)
                        is_placeholder = (
                            yaml_value and isinstance(yaml_value, str) and (
                                "use --input" in yaml_value.lower() or
                                "user-provided" in yaml_value.lower() or
                                yaml_value.startswith("{") and yaml_value.endswith("}")
                            )
                        )

                        if is_placeholder:
                            # For placeholder instructions, use empty string to avoid confusion
                            substitution_context[workflow_input.name] = ""
                            logger.warning(
                                f"Runtime value missing for input '{workflow_input.name}' with placeholder YAML value, using empty string",
                                extra={
                                    "workflow_name": workflow.name,
                                    "iteration_number": iteration_number,
                                    "missing_input": workflow_input.name,
                                    "yaml_placeholder": yaml_value
                                }
                            )
                        else:
                            # For actual default values, use the YAML value as fallback
                            substitution_context[workflow_input.name] = yaml_value
                            logger.debug(
                                f"Using YAML default value for input '{workflow_input.name}': {yaml_value}",
                                extra={
                                    "workflow_name": workflow.name,
                                    "iteration_number": iteration_number,
                                    "input_name": workflow_input.name,
                                    "default_value": yaml_value
                                }
                            )

                # Add step outputs from all completed iterations
                # BUG FIX: get_all_step_outputs() without iteration parameter returns current iteration,
                # which is empty at the start of a new iteration. We need outputs from ALL completed iterations.
                all_completed_step_outputs = {}

                for iteration_result in context.iteration_results:
                    if iteration_result.status == ExecutionStatus.COMPLETED:
                        iteration_outputs = context.get_all_step_outputs(iteration=iteration_result.iteration_number)
                        all_completed_step_outputs.update(iteration_outputs)

                # Map previous iteration outputs to the {step_id}.output format expected by variable substitution
                for step_id, output in all_completed_step_outputs.items():
                    actual_text = self._extract_text_from_agent_output(output)  # ← FIX: extract text first
                    substitution_context[f"{step_id}.output"] = actual_text

                # Add current iteration outputs that have been completed so far
                # Map step outputs to the {step_id}.output format expected by variable substitution
                for step_id, output in current_iteration_outputs.items():
                    # Extract actual text content from the agent output structure
                    actual_text = self._extract_text_from_agent_output(output)
                    substitution_context[f"{step_id}.output"] = actual_text

                # Process template conditions first (before variable substitution)
                template_context = {
                    "iteration_number": iteration_number,
                    "step_id": step.id,
                    "workflow_name": workflow.name
                }

                # Step 1: Process template for prompt field only (keep existing logic)
                try:
                    # Process template with conditional logic using [% %] syntax
                    processed_template = self._template_service.process_template(
                        step.effective_prompt, template_context
                    )
                except Exception as template_error:
                    # Log template processing error
                    logger.error(
                        f"Template processing failed for step {step.id}: {str(template_error)}",
                        extra={
                            "workflow_name": workflow.name,
                            "iteration_number": iteration_number,
                            "step_id": step.id,
                            "template": step.effective_prompt[:200]  # Truncate for logging
                        }
                    )
                    # Use original template if processing fails
                    processed_template = step.effective_prompt

                # Step 2: Create step with processed template for universal substitution
                step_with_template = step.model_copy(update={'prompt': processed_template})

                # Step 3: Apply UNIVERSAL variable substitution to ALL fields
                try:
                    modified_step = self._universal_substitution_service.substitute_step_fields(
                        step_with_template, substitution_context, context
                    )

                    # Log universal substitution summary for debugging
                    substitution_summary = self._universal_substitution_service.get_substitution_summary(
                        step_with_template, modified_step
                    )

                    if substitution_summary["substitutions_made"]:
                        logger.debug(
                            f"Universal variable substitution completed for step {step.id}",
                            extra={
                                "workflow_name": workflow.name,
                                "iteration_number": iteration_number,
                                "step_id": step.id,
                                "substitutions_count": len(substitution_summary["substitutions_made"]),
                                "fields_processed": substitution_summary["fields_processed"],
                                "variables_found": substitution_summary["variables_found"]
                            }
                        )

                except VariableSubstitutionError as var_error:
                    # Log variable resolution failure with enhanced context
                    self._enhanced_logging_service.log_variable_resolution_attempt(
                        template="<universal_step_substitution>",
                        context_vars=substitution_context,
                        missing_vars=var_error.missing_variables if hasattr(var_error, 'missing_variables') else []
                    )
                    raise  # Re-raise the error
                except Exception as e:
                    # Log unexpected variable substitution errors
                    self._enhanced_logging_service.log_service_level_exception(
                        service_name="UniversalSubstitutionService",
                        operation="substitute_step_fields",
                        exception=e,
                        context={
                            "execution_id": context.execution_id,
                            "step_id": step.id,
                            "substitution_context_keys": list(substitution_context.keys())
                        }
                    )
                    raise

                # Create agent instance with health check and fallback
                agent = await self._get_healthy_agent(step)
                if not agent:
                    error_msg = f"Agent for step {step.id} is not available or healthy."
                    logger.error(error_msg, extra={"step_id": step.id})

                    # Create rich execution error context
                    error_context = self._create_rich_error_context(
                        execution_id=context.execution_id,
                        workflow_name=workflow.name,
                        workflow_context=context,
                        execution_phase="agent_health_check",
                        current_iteration=iteration_number,
                        step_id=step.id,
                        agent_type=str(step.agent),
                        available_variables=substitution_context
                    )

                    raise AgentExecutionError(
                        message=error_msg,
                        context=error_context,
                        agent_type=str(step.agent),
                        step_id=step.id
                    )

                # Discover and process files if patterns are specified
                files_to_process = []
                file_processing_chain = None

                if step.file_patterns:
                    discovery_config = FileDiscoveryConfig(
                        search_directories=[step.file_search_dir or "."],
                        patterns=step.file_patterns
                    )
                    discovery_result = self._file_processing_service.discover_files(discovery_config)
                    files_to_process = discovery_result.discovered_files

                    # Create file processing chain for iteration-based naming
                    if files_to_process:
                        file_processing_chain = self._file_processing_service.create_processing_chain_for_iteration(
                            files_to_process,
                            iteration_number,
                            step.id,
                            FileProcessingOptions(
                                archive_after_processing=True,
                                preserve_original=True,
                                create_backup=True
                            )
                        )

                logger.debug(
                    f"Executing step: {step.id}",
                    extra={
                        "workflow_name": workflow.name,
                        "iteration_number": iteration_number,
                        "step_id": step.id,
                        "agent_type": str(step.agent),
                        "files_found": len(files_to_process)
                    }
                )

                # Execute step with agent - Add pre-execution logging with enhanced context
                # Phase 4: Extract and log enhanced context variables for variable resolution transparency
                enhanced_context_vars = self._extract_enhanced_context_variables(context)
                self._enhanced_logging_service.log_enhanced_context_variables(enhanced_context_vars)

                # Phase 5: Add performance timing around logging operations
                with self._enhanced_logging_service.performance_timing(
                    "agent_pre_execution_logging",
                    {"step_id": step.id, "agent_type": str(step.agent)}
                ):
                    self._enhanced_logging_service.log_agent_pre_execution(
                        step, {"execution_id": context.execution_id, "iteration": iteration_number}
                    )

                # US-011: Add real-time conversation update BEFORE agent execution
                if settings.GENERATE_CONVERSATION_MARKDOWN and self._incremental_conversation_filepath:
                    self._total_step_counter += 1  # Increment counter before pre-execution update
                    self._append_step_pre_execution_to_conversation(context, modified_step)

                self._metrics_service.track_step_start(context.execution_id, iteration_number, step.id, str(step.agent))
                step_start_time = datetime.now(timezone.utc)
                agent_output = await agent.execute_step(
                    modified_step,
                    context=context.get_all_step_outputs(),
                    files=files_to_process
                )
                step_end_time = datetime.now(timezone.utc)
                execution_duration = (step_end_time - step_start_time).total_seconds()

                # Phase 5: Add performance timing around post-execution logging
                with self._enhanced_logging_service.performance_timing(
                    "agent_post_execution_logging",
                    {"step_id": step.id, "execution_duration": execution_duration}
                ):
                    self._enhanced_logging_service.log_agent_post_execution(
                        step,
                        {"execution_id": context.execution_id, "iteration": iteration_number},
                        agent_output,
                        execution_duration
                    )

                self._metrics_service.track_step_end(context.execution_id, iteration_number, step.id, ExecutionStatus.COMPLETED)

                # Validate and sanitize the output
                sanitized_output = self._output_validation_service.validate_and_sanitize(
                    agent_output, modified_step
                )

                # Process files if a processing chain was created
                processed_files = []
                if file_processing_chain:
                    try:
                        processing_result = self._file_processing_service.process_chain(
                            file_processing_chain,
                            iteration_number
                        )
                        processed_files = processing_result.processed_files

                        logger.debug(
                            f"Processed {len(processed_files)} files for step {step.id}",
                            extra={
                                "step_id": step.id,
                                "iteration_number": iteration_number,
                                "processed_files": [str(f) for f in processed_files]
                            }
                        )
                    except Exception as e:
                        logger.warning(
                            f"File processing failed for step {step.id}: {str(e)}",
                            extra={"step_id": step.id, "iteration_number": iteration_number}
                        )

                # Create successful step result
                step_result = StepExecutionResult(
                    step_id=step.id,
                    output=sanitized_output,
                    status=ExecutionStatus.COMPLETED,
                    started_at=step_start_time,
                    completed_at=step_end_time,
                    duration_seconds=(step_end_time - step_start_time).total_seconds(),
                    resolved_prompt=modified_step.prompt,
                )

                step_results.append(step_result)

                # US-011: Update incremental conversation document with completed step (real-time post-execution)
                if settings.GENERATE_CONVERSATION_MARKDOWN and self._incremental_conversation_filepath:
                    self._update_step_post_execution_in_conversation(context, step_result)

                # Extract the actual text output for variable substitution
                # Store the full agent_output for now, will improve extraction later
                current_iteration_outputs[step.id] = agent_output

                logger.info(
                    f"Step completed successfully: {step.id}",
                    extra={
                        "workflow_name": workflow.name,
                        "iteration_number": iteration_number,
                        "step_id": step.id,
                        "execution_duration": (step_end_time - step_start_time).total_seconds()
                    }
                )

            except AgentExecutionError as e:
                # Enhanced logging for agent execution errors
                self._enhanced_logging_service.log_workflow_execution_error(e)

                logger.error(
                    f"Agent execution failed for step: {step.id}",
                    exc_info=True,
                    extra={
                        "workflow_name": workflow.name,
                        "iteration_number": iteration_number,
                        "step_id": step.id,
                        "agent_type": str(step.agent),
                        "error_type": type(e).__name__
                    }
                )
                
                # Create failed step result with proper error context
                error_time = datetime.now(timezone.utc)
                step_result = StepExecutionResult(
                    step_id=step.id,
                    output={"error": str(e), "error_type": type(e).__name__},
                    status=ExecutionStatus.FAILED,
                    error_message=str(e),
                    started_at=error_time,
                    completed_at=error_time,
                    duration_seconds=0.0,
                    resolved_prompt=substituted_prompt if 'substituted_prompt' in locals() else step.effective_prompt,
                )
                step_results.append(step_result)

                # US-011: Update incremental conversation with failed step (real-time post-execution)
                if settings.GENERATE_CONVERSATION_MARKDOWN and self._incremental_conversation_filepath:
                    self._update_step_post_execution_in_conversation(context, step_result)

                # Complete iteration with current results on failure
                context.complete_iteration(step_results)
                return False

            except FileOutputValidationError as e:
                logger.error(
                    f"File output validation failed for step: {step.id}",
                    exc_info=True,
                    extra={
                        "workflow_name": workflow.name,
                        "iteration_number": iteration_number,
                        "step_id": step.id,
                        "validation_errors": e.validation_result.error_count if e.validation_result else 0
                    }
                )

                # Create failed step result for file validation errors
                error_time = datetime.now(timezone.utc)
                step_result = StepExecutionResult(
                    step_id=step.id,
                    output={"error": str(e), "error_type": "FileOutputValidationError"},
                    status=ExecutionStatus.FAILED,
                    error_message=str(e),
                    started_at=error_time,
                    completed_at=error_time,
                    duration_seconds=0.0,
                    resolved_prompt=substituted_prompt if 'substituted_prompt' in locals() else step.effective_prompt,
                )
                step_results.append(step_result)

                # US-011: Update incremental conversation with failed step (real-time post-execution)
                if settings.GENERATE_CONVERSATION_MARKDOWN and self._incremental_conversation_filepath:
                    self._update_step_post_execution_in_conversation(context, step_result)

                # Complete iteration with current results on failure
                context.complete_iteration(step_results)
                return False

            except IterationTimeoutError as e:
                logger.error(
                    f"Iteration timeout exceeded for step: {step.id}",
                    exc_info=True,
                    extra={
                        "workflow_name": workflow.name,
                        "iteration_number": iteration_number,
                        "step_id": step.id,
                        "timeout_duration": e.timeout_seconds
                    }
                )
                
                # Create timeout step result
                timeout_time = datetime.now(timezone.utc)
                step_result = StepExecutionResult(
                    step_id=step.id,
                    output={"error": str(e), "error_type": "IterationTimeoutError"},
                    status=ExecutionStatus.FAILED,
                    error_message=str(e),
                    started_at=timeout_time,
                    completed_at=timeout_time,
                    duration_seconds=0.0,
                    resolved_prompt=substituted_prompt if 'substituted_prompt' in locals() else step.effective_prompt,
                )
                step_results.append(step_result)

                # US-011: Update incremental conversation with failed step (real-time post-execution)
                if settings.GENERATE_CONVERSATION_MARKDOWN and self._incremental_conversation_filepath:
                    self._update_step_post_execution_in_conversation(context, step_result)

                # Complete iteration with current results on failure
                context.complete_iteration(step_results)
                return False

            except Exception as e:
                # Create rich error context for unexpected step errors
                error_context = self._create_rich_error_context(
                    execution_id=context.execution_id,
                    workflow_name=workflow.name,
                    workflow_context=context,
                    execution_phase="step_execution",
                    current_iteration=iteration_number,
                    step_id=step.id,
                    agent_type=str(step.agent),
                    prompt_template=step.effective_prompt,
                    available_variables=substitution_context if 'substitution_context' in locals() else {},
                    error_exception=e
                )

                # Create structured step execution error
                step_error = WorkflowExecutionError(
                    message=f"Unexpected error in step execution: {step.id}",
                    context=error_context,
                    cause=e
                )

                # Log with structured error handling
                self._enhanced_logging_service.log_workflow_execution_error(step_error)

                # Also log at service level for backwards compatibility
                self._enhanced_logging_service.log_service_level_exception(
                    service_name="ExecuteWorkflowUseCase",
                    operation="execute_step",
                    exception=e,
                    context={
                        "execution_id": context.execution_id,
                        "workflow_name": workflow.name,
                        "iteration_number": iteration_number,
                        "step_id": step.id,
                        "agent_type": str(step.agent)
                    }
                )

                logger.error(
                    f"Unexpected error in step execution: {step.id}",
                    exc_info=True,
                    extra={
                        "workflow_name": workflow.name,
                        "iteration_number": iteration_number,
                        "step_id": step.id,
                        "error_type": type(e).__name__
                    }
                )
                
                # Create failed step result for unexpected errors
                error_time = datetime.now(timezone.utc)
                step_result = StepExecutionResult(
                    step_id=step.id,
                    output={"error": str(e), "error_type": type(e).__name__},
                    status=ExecutionStatus.FAILED,
                    error_message=str(e),
                    started_at=error_time,
                    completed_at=error_time,
                    duration_seconds=0.0,
                    resolved_prompt=substituted_prompt if 'substituted_prompt' in locals() else step.effective_prompt,
                )
                step_results.append(step_result)

                # US-011: Update incremental conversation with failed step (real-time post-execution)
                if settings.GENERATE_CONVERSATION_MARKDOWN and self._incremental_conversation_filepath:
                    self._update_step_post_execution_in_conversation(context, step_result)

                # Complete iteration with current results on failure
                context.complete_iteration(step_results)
                return False

        # Complete iteration with all successful step results
        context.complete_iteration(step_results)

        # Archive processed files at end of iteration (TODO: implement proper method)
        # try:
        #     archive_result = self._file_processing_service.archive_files(...)
        #     if archive_result.archived_files:
        #         logger.debug(f"Archived {len(archive_result.archived_files)} files for iteration {iteration_number}")
        # except Exception as e:
        #     logger.warning(f"File archiving failed for iteration {iteration_number}: {str(e)}")

        logger.info(
            f"Iteration {iteration_number} completed successfully",
            extra={
                "workflow_name": workflow.name,
                "iteration_number": iteration_number,
                "steps_completed": len(current_iteration_outputs)
            }
        )

        return True

    def _extract_text_from_agent_output(self, agent_output: Any) -> str:
        """
        Extract the actual text content from different agent output structures.
        Handles multiple levels of nesting including ValidationResult within ValidationResult.

        Args:
            agent_output: The raw output from an agent

        Returns:
            The extracted text content as a string
        """
        def extract_from_validation_result(validation_obj):
            """Helper function to extract text from ValidationResult objects recursively."""
            if validation_obj.validated_output is not None:
                validated = validation_obj.validated_output

                # Check if validated_output is itself a ValidationResult or dict containing one
                if hasattr(validated, 'validated_output') and hasattr(validated, 'sanitized_output'):
                    # Double nested ValidationResult
                    return extract_from_validation_result(validated)
                elif isinstance(validated, dict) and "output" in validated:
                    # ValidationResult inside dict
                    output_obj = validated["output"]
                    if hasattr(output_obj, 'validated_output') and hasattr(output_obj, 'sanitized_output'):
                        return extract_from_validation_result(output_obj)
                    else:
                        return str(output_obj)
                else:
                    # Direct value
                    return str(validated)
            else:
                return str(validation_obj.sanitized_output)

        if isinstance(agent_output, str):
            return agent_output

        # Handle ValidationResult objects directly (most common case after output validation)
        if hasattr(agent_output, 'validated_output') and hasattr(agent_output, 'sanitized_output'):
            return extract_from_validation_result(agent_output)

        if isinstance(agent_output, dict):
            # Handle structured agent outputs like {'success': True, 'output': ValidationResult(...)}
            if "output" in agent_output:
                output_obj = agent_output["output"]

                # Handle ValidationResult objects nested in dict
                if hasattr(output_obj, 'validated_output') and hasattr(output_obj, 'sanitized_output'):
                    return extract_from_validation_result(output_obj)
                elif isinstance(output_obj, str):
                    return output_obj

            # If no 'output' key, try to convert the whole thing to string
            return str(agent_output)

        # Fallback: convert to string
        return str(agent_output)

    def _get_log_filename(self) -> str:
        """
        Extract the current log filename from logging configuration.

        This method looks at the current logging handlers to find the log filename.
        Falls back to generating a default filename if no file handler is found.

        Returns:
            The log filename without path
        """
        # Try to get the log filename from current logging handlers
        current_logger = logging.getLogger()
        for handler in current_logger.handlers:
            if hasattr(handler, 'baseFilename'):
                # FileHandler found, extract just the filename
                return Path(handler.baseFilename).name

        # Fallback: generate a default filename
        timestamp = datetime.now().strftime('%d%m%y-%H%M%S')
        return f"workflow-{timestamp}.log"

    def _get_markdown_filepath(self, log_filename: str) -> str:
        """
        Generate the markdown file path from the log filename.

        Converts a log filename like 'workflow-test-230918-143022.log'
        to 'logs/conv/workflow-test-230918-143022_conversation.md'

        Args:
            log_filename: The log filename (with or without extension)

        Returns:
            The full path for the markdown file
        """
        # Convert log filename to markdown filename
        path = Path(log_filename)

        # Remove .log extension if present, otherwise keep as is
        if path.suffix == '.log':
            base_name = path.stem
        else:
            base_name = str(path.name)  # Get just the filename without directory

        # Use the new logs/conv/ directory structure for incremental conversations
        markdown_path = Path("logs") / "conv" / f"{base_name}_conversation.md"

        return str(markdown_path)

    def _save_markdown_file(self, filepath: str, content: str) -> None:
        """
        Save markdown content to the specified file path.

        Args:
            filepath: The full path where to save the markdown file
            content: The markdown content to save
        """
        self._file_system.write_file(filepath, content)

    # ============================================================================
    # INCREMENTAL CONVERSATION GENERATION METHODS (US-004)
    # ============================================================================

    def _initialize_incremental_conversation(self, context: WorkflowExecutionContext, workflow: Workflow) -> None:
        """
        Initialize the incremental conversation document at workflow start.

        Args:
            context: The workflow execution context
            workflow: The workflow definition
        """
        try:
            # Generate filepath using the new directory structure
            self._incremental_conversation_filepath = self._conversation_markdown_service.get_incremental_conversation_filepath(
                workflow.name, context.started_at or datetime.now(timezone.utc)
            )

            log_filename = self._get_log_filename()

            # Create initial conversation document
            self._conversation_markdown_service.create_initial_conversation_document(
                context=context,
                filepath=self._incremental_conversation_filepath,
                log_filename=log_filename,
                file_system=self._file_system
            )

            # Reset step counter for this workflow execution
            self._total_step_counter = 0

            logger = logging.getLogger(__name__)
            logger.info(f"Incremental conversation document initialized: {self._incremental_conversation_filepath}")

        except Exception as e:
            logger = logging.getLogger(__name__)
            logger.warning(f"Failed to initialize incremental conversation document: {e}")
            # Don't fail the workflow if conversation document creation fails
            self._incremental_conversation_filepath = None

    def _append_step_to_conversation(self, context: WorkflowExecutionContext, step_result: StepExecutionResult) -> None:
        """
        Append a completed step to the incremental conversation document.

        Args:
            context: The workflow execution context
            step_result: The completed step result
        """
        try:
            if not self._incremental_conversation_filepath:
                return

            # Increment global step counter
            self._total_step_counter += 1

            # Append step to document
            self._conversation_markdown_service.append_step_to_conversation_document(
                context=context,
                step_result=step_result,
                step_number=self._total_step_counter,
                filepath=self._incremental_conversation_filepath,
                file_system=self._file_system
            )

        except Exception as e:
            logger = logging.getLogger(__name__)
            logger.warning(f"Failed to append step to incremental conversation: {e}")
            # Don't fail the workflow if conversation append fails

    def _finalize_incremental_conversation(self, context: WorkflowExecutionContext) -> None:
        """
        Finalize the incremental conversation document at workflow completion.

        Args:
            context: The completed workflow execution context
        """
        try:
            if not self._incremental_conversation_filepath:
                return

            log_filename = self._get_log_filename()

            # Finalize the conversation document
            self._conversation_markdown_service.finalize_conversation_document(
                context=context,
                filepath=self._incremental_conversation_filepath,
                log_filename=log_filename,
                file_system=self._file_system
            )

            logger = logging.getLogger(__name__)
            logger.info(f"Incremental conversation document finalized: {self._incremental_conversation_filepath}")

        except Exception as e:
            logger = logging.getLogger(__name__)
            logger.warning(f"Failed to finalize incremental conversation document: {e}")

    def _handle_workflow_failure_in_conversation(self, context: WorkflowExecutionContext) -> None:
        """
        Handle workflow failure by updating the conversation document.

        Args:
            context: The failed workflow execution context
        """
        try:
            if not self._incremental_conversation_filepath:
                return

            # Handle failure in conversation document
            self._conversation_markdown_service.handle_workflow_failure_in_conversation_document(
                context=context,
                filepath=self._incremental_conversation_filepath,
                file_system=self._file_system
            )

            logger = logging.getLogger(__name__)
            logger.info(f"Workflow failure handled in conversation document: {self._incremental_conversation_filepath}")

        except Exception as e:
            logger = logging.getLogger(__name__)
            logger.warning(f"Failed to handle workflow failure in conversation document: {e}")
            # Don't fail or mask the original error

    def _append_step_pre_execution_to_conversation(self, context: WorkflowExecutionContext, step: Any) -> None:
        """
        Append step pre-execution information to the incremental conversation document.

        Args:
            context: The workflow execution context
            step: The Step object about to be executed
        """
        try:
            if not self._incremental_conversation_filepath:
                return

            # Append pre-execution information to document
            self._conversation_markdown_service.append_step_pre_execution_to_conversation_document(
                context=context,
                step=step,
                step_number=self._total_step_counter,
                filepath=self._incremental_conversation_filepath,
                file_system=self._file_system
            )

        except Exception as e:
            logger = logging.getLogger(__name__)
            logger.warning(f"Failed to append step pre-execution to incremental conversation: {e}")
            # Don't fail the workflow if conversation append fails

    def _update_step_post_execution_in_conversation(self, context: WorkflowExecutionContext, step_result: StepExecutionResult) -> None:
        """
        Update step post-execution information in the incremental conversation document.

        Args:
            context: The workflow execution context
            step_result: The completed step execution result
        """
        try:
            if not self._incremental_conversation_filepath:
                return

            # Update step with post-execution information
            self._conversation_markdown_service.update_step_post_execution_in_conversation_document(
                context=context,
                step_result=step_result,
                step_number=self._total_step_counter,
                filepath=self._incremental_conversation_filepath,
                file_system=self._file_system
            )

        except Exception as e:
            logger = logging.getLogger(__name__)
            logger.warning(f"Failed to update step post-execution in incremental conversation: {e}")
            # Don't fail the workflow if conversation update fails

    def _create_rich_error_context(
        self,
        execution_id: str,
        workflow_name: str,
        workflow_context: Optional[WorkflowExecutionContext] = None,
        execution_phase: str = "unknown",
        current_iteration: Optional[int] = None,
        step_id: Optional[str] = None,
        agent_type: Optional[str] = None,
        prompt_template: Optional[str] = None,
        available_variables: Optional[Dict[str, Any]] = None,
        error_exception: Optional[Exception] = None
    ) -> ExecutionErrorContext:
        """
        Create rich error context with comprehensive debugging information.

        This method implements Phase 3 requirements for rich error context capture
        including available_variables, prompt_template, workflow_state, and execution_phase.
        """
        # Extract workflow state information
        workflow_state = {}
        if workflow_context:
            workflow_state = {
                "status": workflow_context.status.value if workflow_context.status else "unknown",
                "current_iteration": workflow_context.current_iteration,
                "total_iterations": len(workflow_context.iteration_results),
                "execution_duration": workflow_context.duration_seconds,
                "started_at": workflow_context.started_at.isoformat() if workflow_context.started_at else None,
                "completed_at": workflow_context.completed_at.isoformat() if workflow_context.completed_at else None,
            }

        # Extract available variables from workflow context
        context_variables = {}
        if workflow_context:
            # Include global context variables
            context_variables.update(workflow_context.global_context)

            # Include step outputs from all iterations
            for iteration_result in workflow_context.iteration_results:
                if iteration_result.step_results:
                    for step_result in iteration_result.step_results:
                        if step_result.status == ExecutionStatus.COMPLETED:
                            context_variables[f"{step_result.step_id}.output"] = f"<output from {step_result.step_id}>"

        # Add any explicitly provided variables
        if available_variables:
            context_variables.update(available_variables)

        # Sanitize variables to remove sensitive information
        sanitized_variables = self._sanitize_error_context_variables(context_variables)

        return ExecutionErrorContext(
            execution_id=execution_id,
            workflow_name=workflow_name,
            current_iteration=current_iteration or (workflow_context.current_iteration if workflow_context else None),
            step_id=step_id,
            agent_type=agent_type,
            execution_phase=execution_phase,
            available_variables=sanitized_variables,
            prompt_template=prompt_template,
            workflow_state=workflow_state,
            execution_state={
                "exception_type": type(error_exception).__name__ if error_exception else None,
                "exception_message": str(error_exception) if error_exception else None,
            } if error_exception else {},
            timing_info={
                "error_occurred_at": datetime.now(timezone.utc).isoformat(),
            },
        )

    def _sanitize_error_context_variables(self, variables: Dict[str, Any]) -> Dict[str, Any]:
        """
        Sanitize variables in error context to remove sensitive information.

        Args:
            variables: Dictionary of variables to sanitize

        Returns:
            Dictionary with sensitive variables redacted
        """
        sensitive_patterns = {
            "api_key", "password", "token", "secret", "credential",
            "auth", "bearer", "basic", "key", "pass"
        }

        sanitized = {}
        for key, value in variables.items():
            # Check if key contains sensitive patterns
            key_lower = key.lower()
            if any(pattern in key_lower for pattern in sensitive_patterns):
                sanitized[key] = "[REDACTED]"
            else:
                # For non-sensitive variables, include a truncated representation
                if isinstance(value, str) and len(value) > 100:
                    sanitized[key] = value[:100] + "...(truncated)"
                else:
                    sanitized[key] = value

        return sanitized

    def _extract_enhanced_context_variables(self, context: WorkflowExecutionContext) -> Dict[str, Any]:
        """
        Extract enhanced context variables for Phase 4 variable resolution transparency.

        This method creates comprehensive context variable information including:
        - Workflow input names and sources
        - Step output names from all iterations
        - Iteration-specific variables
        - Variable source tracking for debugging

        Args:
            context: The workflow execution context

        Returns:
            Dictionary with enhanced context variable information
        """
        enhanced_context = {
            "workflow_inputs": [],
            "step_outputs": [],
            "iteration_variables": [],
            "variable_sources": {}
        }

        # Extract workflow input names
        if context.workflow and context.workflow.inputs:
            for workflow_input in context.workflow.inputs:
                enhanced_context["workflow_inputs"].append(workflow_input.name)
                enhanced_context["variable_sources"][workflow_input.name] = "workflow_input"

        # Extract step output names from all iterations
        for iteration_result in context.iteration_results:
            if iteration_result.step_results:
                for step_result in iteration_result.step_results:
                    if step_result.status == ExecutionStatus.COMPLETED:
                        step_output_name = f"{step_result.step_id}.output"
                        enhanced_context["step_outputs"].append(step_output_name)
                        enhanced_context["variable_sources"][step_output_name] = f"step_output_iteration_{iteration_result.iteration_number}"

        # Add iteration-specific variables
        enhanced_context["iteration_variables"].append("current_iteration")
        enhanced_context["variable_sources"]["current_iteration"] = "execution_context"

        if hasattr(context, 'current_iteration') and context.current_iteration is not None:
            enhanced_context["iteration_variables"].append("total_iterations")
            enhanced_context["variable_sources"]["total_iterations"] = "execution_context"

        return enhanced_context