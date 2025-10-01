"""
Domain service for generating human-readable markdown files from workflow execution contexts.

This service encapsulates the business logic for converting workflow execution data
into structured markdown format suitable for documentation and analysis purposes.
Following Clean Architecture and Domain-Driven Design principles.
"""

import re
import statistics
from datetime import datetime
from typing import Dict, List, Optional, Any, Union, Protocol
from collections import defaultdict
from pathlib import Path
import tempfile
import os

from pydantic import BaseModel, Field, field_validator

from ..models.execution_context import WorkflowExecutionContext, StepExecutionResult, ExecutionStatus
from ..exceptions import WorkflowDomainError


class FileSystemProtocol(Protocol):
    """Protocol for file system operations to enable dependency injection."""

    def write_file(self, filepath: str, content: str) -> None:
        """Write content to a file."""
        ...

    def read_file(self, filepath: str) -> str:
        """Read content from a file."""
        ...

    def file_exists(self, filepath: str) -> bool:
        """Check if a file exists."""
        ...

    def create_directory(self, dirpath: str) -> None:
        """Create a directory."""
        ...


class ConversationMetrics(BaseModel):
    """Aggregate metrics for the entire workflow conversation."""

    total_duration_seconds: float = Field(..., ge=0.0, description="Total execution duration in seconds")
    total_steps: int = Field(..., ge=0, description="Total number of steps executed")
    successful_steps: int = Field(..., ge=0, description="Number of successfully completed steps")
    failed_steps: int = Field(..., ge=0, description="Number of failed steps")
    total_iterations: int = Field(..., ge=0, description="Total number of iterations")
    successful_iterations: int = Field(..., ge=0, description="Number of successful iterations")
    failed_iterations: int = Field(..., ge=0, description="Number of failed iterations")
    total_characters_processed: int = Field(default=0, ge=0, description="Total characters in inputs and outputs")
    average_step_duration_seconds: float = Field(default=0.0, ge=0.0, description="Average step duration")
    success_rate: float = Field(..., ge=0.0, le=1.0, description="Overall success rate")
    failure_rate: float = Field(..., ge=0.0, le=1.0, description="Overall failure rate")

    @field_validator('successful_steps')
    @classmethod
    def validate_successful_steps(cls, v: int, info: Any) -> int:
        """Ensure successful steps doesn't exceed total steps."""
        if info.data and 'total_steps' in info.data and v > info.data['total_steps']:
            raise ValueError("Successful steps cannot exceed total steps")
        return v

    @field_validator('failed_steps')
    @classmethod
    def validate_failed_steps(cls, v: int, info: Any) -> int:
        """Ensure failed steps is consistent with total and successful steps."""
        if info.data and 'total_steps' in info.data and 'successful_steps' in info.data:
            expected_failed = info.data['total_steps'] - info.data['successful_steps']
            if v != expected_failed:
                raise ValueError(f"Failed steps must be {expected_failed}")
        return v

    @field_validator('failure_rate')
    @classmethod
    def validate_failure_rate(cls, v: float, info: Any) -> float:
        """Ensure failure rate is consistent with success rate."""
        if info.data and 'success_rate' in info.data:
            expected_failure_rate = 1.0 - info.data['success_rate']
            if abs(v - expected_failure_rate) > 0.001:  # Allow for floating point precision
                raise ValueError("Failure rate must equal 1 - success_rate")
        return v


class AgentPerformanceMetrics(BaseModel):
    """Performance metrics for a specific agent across all its steps."""

    agent_name: str = Field(..., description="Name of the agent")
    model: str = Field(..., description="Model used by the agent")
    total_steps: int = Field(..., ge=0, description="Total steps executed by this agent")
    total_time_seconds: float = Field(..., ge=0.0, description="Total execution time for this agent")
    average_time_seconds: float = Field(default=0.0, ge=0.0, description="Average execution time per step")
    min_time_seconds: float = Field(default=0.0, ge=0.0, description="Minimum execution time")
    max_time_seconds: float = Field(default=0.0, ge=0.0, description="Maximum execution time")
    total_characters: int = Field(default=0, ge=0, description="Total characters processed")
    average_characters: int = Field(default=0, ge=0, description="Average characters per step")


class StepBreakdownMetrics(BaseModel):
    """Detailed metrics for a single step execution."""

    step_number: int = Field(..., ge=1, description="Sequential step number")
    step_name: str = Field(..., description="Human-readable step name")
    step_id: str = Field(..., description="Step identifier")
    agent_name: str = Field(..., description="Agent that executed the step")
    execution_time_seconds: float = Field(..., ge=0.0, description="Step execution time")
    input_characters: int = Field(default=0, ge=0, description="Input prompt character count")
    output_characters: int = Field(default=0, ge=0, description="Output response character count")
    status: str = Field(..., description="Step execution status")


class MarkdownGenerationError(WorkflowDomainError):
    """Raised when markdown generation fails."""

    def __init__(
        self,
        message: str,
        execution_id: Optional[str] = None,
        workflow_name: Optional[str] = None,
        generation_stage: Optional[str] = None,
        **kwargs: Any
    ) -> None:
        super().__init__(message, **kwargs)
        self.execution_id = execution_id
        self.workflow_name = workflow_name
        self.generation_stage = generation_stage


class IncrementalMarkdownError(MarkdownGenerationError):
    """Raised when incremental markdown operations fail."""

    def __init__(
        self,
        message: str,
        filepath: Optional[str] = None,
        operation: Optional[str] = None,
        **kwargs: Any
    ) -> None:
        super().__init__(message, **kwargs)
        self.filepath = filepath
        self.operation = operation


class ConversationMarkdownService:
    """
    Domain service for generating human-readable markdown files from workflow execution contexts.

    This service transforms workflow execution data into structured markdown format
    that includes conversation flow, comprehensive metrics, and analysis tables.
    It follows Clean Architecture principles by remaining independent of
    infrastructure concerns while providing rich domain functionality.

    Key Features:
    - Sequential chat format markdown generation
    - Comprehensive metrics calculation and formatting
    - Agent performance analysis
    - Step-by-step breakdown with timing information
    - Error handling and validation
    - Unicode and large content support
    """

    def generate_conversation_markdown(
        self,
        context: WorkflowExecutionContext,
        log_filename: str
    ) -> str:
        """
        Generate human-readable markdown from workflow execution context.

        Args:
            context: The workflow execution context containing all execution data
            log_filename: Name of the log file to reference in the markdown

        Returns:
            Complete markdown string with conversation and metrics

        Raises:
            MarkdownGenerationError: If generation fails due to invalid data or processing errors
        """
        try:
            # Input validation
            self._validate_inputs(context, log_filename)

            # Calculate metrics
            conversation_metrics = self._calculate_conversation_metrics(context)
            agent_metrics = self._calculate_agent_performance_metrics(context)
            step_metrics = self._calculate_step_breakdown_metrics(context)

            # Generate markdown sections
            header_section = self._format_header_section(context)
            conversation_section = self._format_conversation_section(context)
            metrics_section = self._format_metrics_tables(
                conversation_metrics, agent_metrics, step_metrics
            )
            related_files_section = self._format_related_files_section(log_filename)

            # Combine all sections
            markdown = "\n\n".join([
                header_section,
                conversation_section,
                metrics_section,
                related_files_section
            ])

            return markdown

        except Exception as e:
            if isinstance(e, MarkdownGenerationError):
                raise
            raise MarkdownGenerationError(
                f"Failed to generate markdown: {str(e)}",
                execution_id=getattr(context, 'execution_id', None),
                workflow_name=getattr(context.workflow, 'name', None) if context and context.workflow else None,
                generation_stage="markdown_generation"
            )

    def _extract_response_text(self, step_output: Any) -> str:
        """
        Extract clean, readable text from complex agent output structures.

        Handles nested ValidationResult objects and various output formats with
        comprehensive fallback logic and type safety.

        Args:
            step_output: The raw step output that may contain nested ValidationResult objects

        Returns:
            Clean text string suitable for markdown display

        Raises:
            MarkdownGenerationError: If text extraction fails completely
        """
        if step_output is None:
            return "No output"

        try:
            # Handle ValidationResult objects (most common case)
            if hasattr(step_output, 'validated_output') and hasattr(step_output, 'sanitized_output'):
                return self._extract_from_validation_result(step_output)

            # Handle dictionary structures (agent response format)
            if isinstance(step_output, dict):
                return self._extract_from_dict_structure(step_output)

            # Handle direct string output
            if isinstance(step_output, str):
                # Check if the string looks like a ValidationResult representation first
                if (step_output.startswith("ValidationResult(") or "is_valid=" in step_output or
                    "validated_output=" in step_output or "sanitized_output=" in step_output):
                    return self._extract_from_string_representation(step_output)
                return step_output.strip()

            # Handle primitive types
            if isinstance(step_output, (int, float, bool)):
                return str(step_output)

            # Handle list/tuple structures
            if isinstance(step_output, (list, tuple)):
                return self._extract_from_list_structure(step_output)

            # Fallback to string conversion
            output_str = str(step_output)

            # Check if the string representation looks like a ValidationResult
            if (output_str.startswith("ValidationResult(") or "is_valid=" in output_str or
                "validated_output=" in output_str or "sanitized_output=" in output_str):
                # Try to parse key information from string representation
                return self._extract_from_string_representation(output_str)

            return output_str

        except Exception as e:
            # Log the error but don't fail the entire markdown generation
            error_context = f"Error extracting text from output type {type(step_output).__name__}: {str(e)}"
            return f"**Text extraction error:** {error_context}"

    def _extract_from_validation_result(self, validation_result: Any) -> str:
        """Extract text from a ValidationResult object with nested structure handling."""
        try:
            # Try sanitized_output first (usually the cleanest)
            if hasattr(validation_result, 'sanitized_output'):
                sanitized = validation_result.sanitized_output
                if isinstance(sanitized, str) and sanitized.strip():
                    return sanitized.strip()
                # Handle nested structures in sanitized_output
                if isinstance(sanitized, dict):
                    text = self._extract_from_dict_structure(sanitized)
                    if text and text != "No output":
                        return text

            # Try validated_output next
            if hasattr(validation_result, 'validated_output'):
                validated = validation_result.validated_output
                if isinstance(validated, str) and validated.strip():
                    return validated.strip()
                # Handle nested structures in validated_output
                if isinstance(validated, dict):
                    text = self._extract_from_dict_structure(validated)
                    if text and text != "No output":
                        return text
                # Handle nested ValidationResult in validated_output
                if hasattr(validated, 'validated_output') or hasattr(validated, 'sanitized_output'):
                    return self._extract_from_validation_result(validated)

            # Fallback to string representation
            return str(validation_result)

        except Exception:
            return str(validation_result)

    def _extract_from_dict_structure(self, data: Dict[str, Any]) -> str:
        """Extract text from dictionary structures commonly used in agent responses."""
        try:
            # Handle agent response format: {'success': True, 'output': ValidationResult(...)}
            if 'output' in data and data.get('success', False):
                output = data['output']
                if hasattr(output, 'validated_output') or hasattr(output, 'sanitized_output'):
                    return self._extract_from_validation_result(output)
                if isinstance(output, str):
                    return output.strip()
                if isinstance(output, dict):
                    return self._extract_from_dict_structure(output)

            # Look for common text fields
            text_fields = ['validated_output', 'sanitized_output', 'output', 'text', 'content', 'result', 'response']
            for field in text_fields:
                if field in data:
                    value = data[field]
                    if isinstance(value, str) and value.strip():
                        return value.strip()
                    # Handle nested ValidationResult
                    if hasattr(value, 'validated_output') or hasattr(value, 'sanitized_output'):
                        return self._extract_from_validation_result(value)
                    # Handle nested dict
                    if isinstance(value, dict):
                        nested_text = self._extract_from_dict_structure(value)
                        if nested_text and nested_text != "No output":
                            return nested_text

            # Fallback: convert entire dict to string
            return str(data)

        except Exception:
            return str(data)

    def _extract_from_list_structure(self, data: Union[List[Any], tuple]) -> str:
        """Extract text from list or tuple structures."""
        try:
            if not data:
                return "Empty list"

            # If single item, extract from it
            if len(data) == 1:
                return self._extract_response_text(data[0])

            # Multiple items: join them or describe the structure
            text_items = []
            for item in data:
                if isinstance(item, str):
                    text_items.append(item.strip())
                elif hasattr(item, 'validated_output') or hasattr(item, 'sanitized_output'):
                    text_items.append(self._extract_from_validation_result(item))
                else:
                    text_items.append(str(item))

            if text_items:
                return " | ".join(text_items)

            return str(data)

        except Exception:
            return str(data)

    def _extract_from_string_representation(self, output_str: str) -> str:
        """Extract text from string representation of ValidationResult objects."""
        try:
            # Look for validated_output or sanitized_output in the string
            patterns = [
                r"validated_output='([^']*)'",
                r'validated_output="([^"]*)"',
                r"sanitized_output='([^']*)'",
                r'sanitized_output="([^"]*)"',
            ]

            for pattern in patterns:
                match = re.search(pattern, output_str)
                if match and match.group(1).strip():
                    return match.group(1).strip()

            # If no patterns match, look for the longest quoted string
            quoted_strings = re.findall(r"'([^']{20,})'", output_str)
            if quoted_strings:
                longest_string: str = max(quoted_strings, key=len)
                return longest_string.strip()

            quoted_strings = re.findall(r'"([^"]{20,})"', output_str)
            if quoted_strings:
                longest_double_quoted: str = max(quoted_strings, key=len)
                return longest_double_quoted.strip()

            # Fallback to original string
            return output_str

        except Exception:
            return output_str

    def _validate_inputs(self, context: WorkflowExecutionContext, log_filename: str) -> None:
        """Validate input parameters for markdown generation."""
        if context is None:
            raise MarkdownGenerationError("Execution context cannot be None")

        if not log_filename or not log_filename.strip():
            raise MarkdownGenerationError("Log filename cannot be empty")

        if not context.workflow:
            raise MarkdownGenerationError("Execution context must have a workflow")

        if not context.iteration_results:
            raise MarkdownGenerationError("No iterations found in execution context")

    def _calculate_conversation_metrics(self, context: WorkflowExecutionContext) -> ConversationMetrics:
        """Calculate overall conversation metrics from execution context."""
        total_steps = sum(len(iteration.step_results) for iteration in context.iteration_results)
        successful_steps = sum(
            1 for iteration in context.iteration_results
            for step in iteration.step_results
            if step.status == ExecutionStatus.COMPLETED
        )
        failed_steps = total_steps - successful_steps

        successful_iterations = sum(
            1 for iteration in context.iteration_results
            if iteration.status == ExecutionStatus.COMPLETED
        )
        failed_iterations = len(context.iteration_results) - successful_iterations

        # Calculate character counts
        total_characters = 0
        for iteration in context.iteration_results:
            for step in iteration.step_results:
                # Count input characters from resolved prompt
                if hasattr(step, 'resolved_prompt') and step.resolved_prompt:
                    total_characters += len(step.resolved_prompt)
                else:
                    # Fallback to original prompt if resolved prompt not available
                    step_def = next((s for s in context.workflow.steps if s.id == step.step_id), None)
                    if step_def and step_def.prompt:
                        total_characters += len(step_def.prompt)

                # Count output characters
                if step.output:
                    total_characters += len(str(step.output))

        # Calculate average step duration
        step_durations = [
            step.duration_seconds for iteration in context.iteration_results
            for step in iteration.step_results
            if step.duration_seconds is not None
        ]
        average_duration = statistics.mean(step_durations) if step_durations else 0.0

        # Calculate rates
        success_rate = successful_steps / total_steps if total_steps > 0 else 1.0
        failure_rate = 1.0 - success_rate

        return ConversationMetrics(
            total_duration_seconds=context.duration_seconds or 0.0,
            total_steps=total_steps,
            successful_steps=successful_steps,
            failed_steps=failed_steps,
            total_iterations=len(context.iteration_results),
            successful_iterations=successful_iterations,
            failed_iterations=failed_iterations,
            total_characters_processed=total_characters,
            average_step_duration_seconds=average_duration,
            success_rate=success_rate,
            failure_rate=failure_rate
        )

    def _calculate_agent_performance_metrics(self, context: WorkflowExecutionContext) -> List[AgentPerformanceMetrics]:
        """Calculate performance metrics grouped by agent."""
        agent_data: Dict[str, Dict[str, Any]] = defaultdict(lambda: {
            'steps': [],
            'total_time': 0.0,
            'total_chars': 0,
            'model': None
        })

        # Collect data by agent
        for iteration in context.iteration_results:
            for step in iteration.step_results:
                step_def = next((s for s in context.workflow.steps if s.id == step.step_id), None)
                if step_def:
                    agent_name = str(step_def.agent)
                    agent_data[agent_name]['model'] = step_def.model

                    if step.duration_seconds is not None:
                        agent_data[agent_name]['steps'].append(step.duration_seconds)
                        agent_data[agent_name]['total_time'] += step.duration_seconds

                    # Calculate character count using resolved prompt
                    if hasattr(step, 'resolved_prompt') and step.resolved_prompt:
                        chars = len(step.resolved_prompt)
                    else:
                        chars = len(step_def.prompt or "")
                    if step.output:
                        chars += len(str(step.output))
                    agent_data[agent_name]['total_chars'] += chars

        # Convert to metrics objects
        metrics = []
        for agent_name, data in agent_data.items():
            step_times = data['steps']
            total_steps = len(step_times)

            if total_steps > 0:
                avg_time = data['total_time'] / total_steps
                min_time = min(step_times) if step_times else 0.0
                max_time = max(step_times) if step_times else 0.0
                avg_chars = data['total_chars'] // total_steps if total_steps > 0 else 0
            else:
                avg_time = min_time = max_time = avg_chars = 0.0

            metrics.append(AgentPerformanceMetrics(
                agent_name=agent_name,
                model=data['model'] or "unknown",
                total_steps=total_steps,
                total_time_seconds=data['total_time'],
                average_time_seconds=avg_time,
                min_time_seconds=min_time,
                max_time_seconds=max_time,
                total_characters=data['total_chars'],
                average_characters=avg_chars
            ))

        return sorted(metrics, key=lambda x: x.agent_name)

    def _calculate_step_breakdown_metrics(self, context: WorkflowExecutionContext) -> List[StepBreakdownMetrics]:
        """Calculate detailed metrics for each step execution."""
        metrics = []
        step_number = 1

        for iteration in context.iteration_results:
            for step in iteration.step_results:
                step_def = next((s for s in context.workflow.steps if s.id == step.step_id), None)

                # Use resolved prompt for input character count
                if hasattr(step, 'resolved_prompt') and step.resolved_prompt:
                    input_chars = len(step.resolved_prompt)
                else:
                    input_chars = len(step_def.prompt or "") if step_def else 0
                output_chars = len(str(step.output)) if step.output else 0

                status_map = {
                    ExecutionStatus.COMPLETED: "completed",
                    ExecutionStatus.FAILED: "failed",
                    ExecutionStatus.CANCELLED: "cancelled",
                    ExecutionStatus.TIMEOUT: "timeout",
                    ExecutionStatus.RUNNING: "running",
                    ExecutionStatus.PENDING: "pending"
                }

                metrics.append(StepBreakdownMetrics(
                    step_number=step_number,
                    step_name=step_def.name if step_def else step.step_id,
                    step_id=step.step_id,
                    agent_name=str(step_def.agent) if step_def else "unknown",
                    execution_time_seconds=step.duration_seconds or 0.0,
                    input_characters=input_chars,
                    output_characters=output_chars,
                    status=status_map.get(step.status, str(step.status))
                ))
                step_number += 1

        return metrics

    def _format_header_section(self, context: WorkflowExecutionContext) -> str:
        """Format the header section with workflow metadata."""
        status_map = {
            ExecutionStatus.COMPLETED: "completed",
            ExecutionStatus.FAILED: "failed",
            ExecutionStatus.CANCELLED: "cancelled",
            ExecutionStatus.TIMEOUT: "timeout",
            ExecutionStatus.RUNNING: "running",
            ExecutionStatus.PENDING: "pending"
        }

        started_str = context.started_at.strftime("%Y-%m-%d %H:%M:%S UTC") if context.started_at else "N/A"
        completed_str = context.completed_at.strftime("%Y-%m-%d %H:%M:%S UTC") if context.completed_at else "N/A"
        duration_str = f"{context.duration_seconds:.1f} seconds" if context.duration_seconds else "N/A"
        status_str = status_map.get(context.status, str(context.status))
        iterations_str = f"{context.current_iteration}/{context.max_iterations}"

        return f"""# Workflow Conversation: {context.workflow.name}

**Execution ID:** `{context.execution_id}`
**Started:** {started_str}
**Completed:** {completed_str}
**Duration:** {duration_str}
**Status:** {status_str}
**Iterations:** {iterations_str}"""

    def _format_conversation_section(self, context: WorkflowExecutionContext) -> str:
        """Format the conversation section with step-by-step execution details."""
        sections = ["## Conversation"]
        step_number = 1

        for iteration in context.iteration_results:
            for step in iteration.step_results:
                step_def = next((s for s in context.workflow.steps if s.id == step.step_id), None)

                step_name = step_def.name if step_def else step.step_id
                agent_name = str(step_def.agent) if step_def else "unknown"
                model = step_def.model if step_def else "unknown"
                # Use resolved prompt from step result, fallback to original prompt if not available
                prompt = step.resolved_prompt if hasattr(step, 'resolved_prompt') and step.resolved_prompt else (step_def.prompt if step_def else "No prompt available")
                execution_time = f"{step.duration_seconds:.0f}s" if step.duration_seconds else "N/A"

                # Format response - handle both success and failure cases
                if step.status == ExecutionStatus.COMPLETED:
                    response = self._extract_response_text(step.output)
                else:
                    response = f"**Error:** {step.error_message or 'Unknown error'}"

                section = f"""### Step {step_number}: {step_name}
**Agent:** {agent_name} ({step.step_id})
**Model:** {model}
**Time:** {execution_time}

**Prompt:**
{prompt}

**Response:**
{response}"""

                sections.append(section)
                step_number += 1

        return "\n\n".join(sections)

    def _format_metrics_tables(
        self,
        conversation_metrics: ConversationMetrics,
        agent_metrics: List[AgentPerformanceMetrics],
        step_metrics: List[StepBreakdownMetrics]
    ) -> str:
        """Format the metrics section with comprehensive analysis tables."""
        sections = ["## Conversation Metrics"]

        # Overall workflow metrics table
        overall_table = f"""### Overall Workflow
| Metric | Value |
|--------|-------|
| Total Duration | {conversation_metrics.total_duration_seconds:.1f} seconds |
| Total Steps | {conversation_metrics.total_steps} |
| Successful Steps | {conversation_metrics.successful_steps} |
| Failed Steps | {conversation_metrics.failed_steps} |
| Total Iterations | {conversation_metrics.total_iterations} |
| Successful Iterations | {conversation_metrics.successful_iterations} |
| Failed Iterations | {conversation_metrics.failed_iterations} |
| Success Rate | {conversation_metrics.success_rate:.1%} |
| Average Step Duration | {conversation_metrics.average_step_duration_seconds:.1f}s |
| Total Characters Processed | {conversation_metrics.total_characters_processed:,} |"""

        sections.append(overall_table)

        # Agent performance table
        if agent_metrics:
            agent_table = """### Agent Performance
| Agent | Model | Steps | Total Time | Avg Time | Min Time | Max Time | Total Chars | Avg Chars |
|-------|-------|-------|------------|----------|----------|----------|-------------|-----------|"""

            for agent in agent_metrics:
                row = f"| {agent.agent_name} | {agent.model} | {agent.total_steps} | {agent.total_time_seconds:.1f}s | {agent.average_time_seconds:.1f}s | {agent.min_time_seconds:.1f}s | {agent.max_time_seconds:.1f}s | {agent.total_characters:,} | {agent.average_characters:,} |"
                agent_table += "\n" + row

            sections.append(agent_table)

        # Step-by-step breakdown table
        if step_metrics:
            step_table = """### Step-by-Step Breakdown
| Step | Step Name | Agent | Time | Input Chars | Output Chars | Status |
|------|-----------|-------|------|-------------|--------------|--------|"""

            for step in step_metrics:
                row = f"| {step.step_number} | {step.step_name} | {step.agent_name} | {step.execution_time_seconds:.1f}s | {step.input_characters:,} | {step.output_characters:,} | {step.status} |"
                step_table += "\n" + row

            sections.append(step_table)

        return "\n\n".join(sections)

    def _format_related_files_section(self, log_filename: str) -> str:
        """Format the related files section with log file links."""
        return f"""## Related Files
**Complete Log File:** [`{log_filename}`](./{log_filename})"""

    # ============================================================================
    # INCREMENTAL CONVERSATION GENERATION METHODS (US-004)
    # ============================================================================

    def get_incremental_conversation_filepath(self, workflow_name: str, timestamp: datetime) -> str:
        """
        Generate the filepath for incremental conversation documents.

        Uses the provided timestamp to ensure consistent filename generation throughout
        the workflow execution lifecycle. This prevents multiple conversation files
        being generated for the same workflow instance.

        Args:
            workflow_name: Name of the workflow
            timestamp: Timestamp to use for filename generation (ensures consistency across calls)

        Returns:
            Filepath in logs/conv/ directory with format: workflow-{name}-{YYYYMMDD-HHMMSS}_conversation.md
        """
        # Use the provided timestamp to ensure consistent filename throughout workflow execution
        # This prevents multiple conversation files being generated for the same workflow
        timestamp_str = timestamp.strftime('%Y%m%d-%H%M%S')
        filename = f"workflow-{workflow_name}-{timestamp_str}_conversation.md"
        return f"logs/conv/{filename}"

    def create_initial_conversation_document(
        self,
        context: WorkflowExecutionContext,
        filepath: str,
        log_filename: str,
        file_system: FileSystemProtocol
    ) -> None:
        """
        Create the initial conversation document at workflow start.

        This method creates the document with the header section and conversation section starter.
        The document will be updated incrementally as steps complete.

        Args:
            context: The workflow execution context
            filepath: Where to save the conversation document
            log_filename: Name of the log file to reference
            file_system: File system implementation for dependency injection

        Raises:
            IncrementalMarkdownError: If document creation fails
        """
        try:
            # Ensure the logs/conv directory exists
            self._ensure_directory_exists(filepath, file_system)

            # Generate initial content
            header_section = self._format_incremental_header_section(context)
            conversation_starter = "## Conversation\n\n*Workflow execution in progress...*"
            related_files_section = self._format_related_files_section(log_filename)

            initial_content = f"{header_section}\n\n{conversation_starter}\n\n{related_files_section}"

            # Write initial document
            self._atomic_write_file(filepath, initial_content, file_system)

        except Exception as e:
            raise IncrementalMarkdownError(
                f"Failed to create initial conversation document: {str(e)}",
                filepath=filepath,
                operation="create_initial",
                execution_id=context.execution_id,
                workflow_name=context.workflow.name
            ) from e

    def append_step_to_conversation_document(
        self,
        context: WorkflowExecutionContext,
        step_result: StepExecutionResult,
        step_number: int,
        filepath: str,
        file_system: FileSystemProtocol
    ) -> None:
        """
        Append a completed step to the existing conversation document.

        This method reads the existing document, formats the new step section,
        and appends it to the conversation section using atomic operations.

        Args:
            context: The workflow execution context
            step_result: The completed step result to append
            step_number: Sequential step number across all iterations
            filepath: Path to the conversation document
            file_system: File system implementation for dependency injection

        Raises:
            IncrementalMarkdownError: If step append fails
        """
        try:
            # Read existing content
            if not file_system.file_exists(filepath):
                raise IncrementalMarkdownError(
                    "Conversation document does not exist for step append",
                    filepath=filepath,
                    operation="append_step",
                    execution_id=context.execution_id
                )

            existing_content = file_system.read_file(filepath)

            # Format the step section
            step_section = self._format_incremental_step_section(step_result, step_number, context)

            # Find the insertion point (before related files section)
            related_files_marker = "## Related Files"
            if related_files_marker in existing_content:
                # Insert step before related files section
                parts = existing_content.split(related_files_marker)
                if len(parts) == 2:
                    updated_content = f"{parts[0]}{step_section}\n\n{related_files_marker}{parts[1]}"
                else:
                    # Fallback: append at the end
                    updated_content = f"{existing_content}\n\n{step_section}"
            else:
                # No related files section yet, append step
                updated_content = f"{existing_content}\n\n{step_section}"

            # Write updated document atomically
            self._atomic_write_file(filepath, updated_content, file_system)

        except Exception as e:
            if isinstance(e, IncrementalMarkdownError):
                raise
            raise IncrementalMarkdownError(
                f"Failed to append step to conversation document: {str(e)}",
                filepath=filepath,
                operation="append_step",
                execution_id=context.execution_id,
                workflow_name=context.workflow.name
            ) from e

    def finalize_conversation_document(
        self,
        context: WorkflowExecutionContext,
        filepath: str,
        log_filename: str,
        file_system: FileSystemProtocol
    ) -> None:
        """
        Finalize the conversation document at workflow completion.

        This method updates the document with final status, metrics, and completion information.
        It preserves all conversation content and adds comprehensive metrics tables.

        Args:
            context: The completed workflow execution context
            filepath: Path to the conversation document
            log_filename: Name of the log file to reference
            file_system: File system implementation for dependency injection

        Raises:
            IncrementalMarkdownError: If finalization fails
        """
        try:
            if not file_system.file_exists(filepath):
                # If document doesn't exist, generate full document
                full_markdown = self.generate_conversation_markdown(context, log_filename)
                self._atomic_write_file(filepath, full_markdown, file_system)
                return

            # Read existing content
            existing_content = file_system.read_file(filepath)

            # Update header with final status and timing
            updated_header = self._format_header_section(context)

            # Calculate final metrics
            conversation_metrics = self._calculate_conversation_metrics(context)
            agent_metrics = self._calculate_agent_performance_metrics(context)
            step_metrics = self._calculate_step_breakdown_metrics(context)

            # Generate metrics section
            metrics_section = self._format_metrics_tables(
                conversation_metrics, agent_metrics, step_metrics
            )

            # Improved approach: preserve existing conversation content and append metrics
            existing_lines = existing_content.split('\n')

            # Find the sections in the existing content
            header_end_idx = 0
            conversation_start_idx = -1
            conversation_end_idx = -1
            related_files_start_idx = -1

            for i, line in enumerate(existing_lines):
                # Find end of header (first line that starts with ##)
                if header_end_idx == 0 and line.startswith('##'):
                    header_end_idx = i

                # Find conversation section boundaries
                if line.strip() == '## Conversation':
                    conversation_start_idx = i
                elif line.strip() == '## Related Files':
                    if conversation_start_idx != -1 and conversation_end_idx == -1:
                        conversation_end_idx = i
                    related_files_start_idx = i
                    break
                elif conversation_start_idx != -1 and line.startswith('## ') and line.strip() != '## Conversation':
                    # Found another ## section after conversation (not ### which is step content)
                    conversation_end_idx = i
                    break

            # If conversation section extends to end of file
            if conversation_start_idx != -1 and conversation_end_idx == -1:
                if related_files_start_idx != -1:
                    conversation_end_idx = related_files_start_idx
                else:
                    conversation_end_idx = len(existing_lines)

            # Build the final content
            final_lines = []

            # 1. Add updated header
            final_lines.extend(updated_header.split('\n'))
            final_lines.append('')

            # 2. Preserve existing conversation content if it exists and has substantial content
            if conversation_start_idx != -1 and conversation_end_idx != -1:
                conversation_lines = existing_lines[conversation_start_idx:conversation_end_idx]

                # Check if conversation has meaningful content (not just "*Workflow execution in progress...*")
                has_meaningful_content = False
                for line in conversation_lines:
                    if '### Step' in line and ('Prompt Sent to Agent:' in '\n'.join(conversation_lines) or
                                               'Agent Response:' in '\n'.join(conversation_lines) or
                                               '**Completed:**' in '\n'.join(conversation_lines)):
                        has_meaningful_content = True
                        break

                if has_meaningful_content:
                    # Use existing conversation content (preserve it!)
                    final_lines.extend(conversation_lines)
                else:
                    # Generate conversation content from execution context
                    full_conversation_section = self._format_conversation_section(context)
                    final_lines.extend(full_conversation_section.split('\n'))
            else:
                # No existing conversation section, generate from context
                full_conversation_section = self._format_conversation_section(context)
                final_lines.extend(full_conversation_section.split('\n'))

            final_lines.append('')

            # 3. Add metrics section (new content)
            final_lines.extend(metrics_section.split('\n'))
            final_lines.append('')

            # 4. Add related files section
            related_files_section = self._format_related_files_section(log_filename)
            final_lines.extend(related_files_section.split('\n'))

            updated_content = '\n'.join(final_lines)

            # Write finalized document
            self._atomic_write_file(filepath, updated_content, file_system)

        except Exception as e:
            if isinstance(e, IncrementalMarkdownError):
                raise
            raise IncrementalMarkdownError(
                f"Failed to finalize conversation document: {str(e)}",
                filepath=filepath,
                operation="finalize",
                execution_id=context.execution_id,
                workflow_name=context.workflow.name
            ) from e

    def handle_workflow_failure_in_conversation_document(
        self,
        context: WorkflowExecutionContext,
        filepath: str,
        file_system: FileSystemProtocol
    ) -> None:
        """
        Handle workflow failure by updating the conversation document with failure information.

        This ensures conversation history is preserved even when workflows fail.

        Args:
            context: The failed workflow execution context
            filepath: Path to the conversation document
            file_system: File system implementation for dependency injection

        Raises:
            IncrementalMarkdownError: If failure handling fails
        """
        try:
            if not file_system.file_exists(filepath):
                # Document doesn't exist, create a basic failure document
                header_section = self._format_incremental_header_section(context)
                failure_section = f"""## Workflow Failed

**Error:** {context.error_message or 'Unknown error occurred'}
**Status:** {context.status.value}

The workflow execution failed. Any completed steps and conversation history are preserved above.
"""
                content = f"{header_section}\n\n{failure_section}"
                self._atomic_write_file(filepath, content, file_system)
                return

            # Read existing content and update header with failure status
            existing_content = file_system.read_file(filepath)
            updated_header = self._format_incremental_header_section(context)

            # Replace header section
            lines = existing_content.split('\n')
            new_lines = []
            in_header = True
            skip_until_conversation = False

            for line in lines:
                if in_header and line.startswith('#'):
                    if not skip_until_conversation:
                        new_lines.extend(updated_header.split('\n'))
                        skip_until_conversation = True
                elif line.startswith('## Conversation'):
                    in_header = False
                    skip_until_conversation = False
                    new_lines.append(line)
                elif not skip_until_conversation:
                    new_lines.append(line)

            updated_content = '\n'.join(new_lines)
            self._atomic_write_file(filepath, updated_content, file_system)

        except Exception as e:
            # Don't raise exceptions in failure handling to avoid masking original error
            # Log the error if logging is available
            pass

    def _format_incremental_header_section(self, context: WorkflowExecutionContext) -> str:
        """
        Format the header section for incremental documents.

        This is similar to _format_header_section but handles in-progress workflows.

        Args:
            context: The workflow execution context

        Returns:
            Formatted header section markdown
        """
        status_map = {
            ExecutionStatus.COMPLETED: "completed",
            ExecutionStatus.FAILED: "failed",
            ExecutionStatus.CANCELLED: "cancelled",
            ExecutionStatus.TIMEOUT: "timeout",
            ExecutionStatus.RUNNING: "running",
            ExecutionStatus.PENDING: "pending"
        }

        started_str = context.started_at.strftime("%Y-%m-%d %H:%M:%S UTC") if context.started_at else "N/A"
        completed_str = context.completed_at.strftime("%Y-%m-%d %H:%M:%S UTC") if context.completed_at else "In progress"
        duration_str = f"{context.duration_seconds:.1f} seconds" if context.duration_seconds else "In progress"
        status_str = status_map.get(context.status, str(context.status))
        iterations_str = f"{context.current_iteration}/{context.max_iterations}"

        return f"""# Workflow Conversation: {context.workflow.name}

**Execution ID:** `{context.execution_id}`
**Started:** {started_str}
**Completed:** {completed_str}
**Duration:** {duration_str}
**Status:** {status_str}
**Iterations:** {iterations_str}"""

    def _format_incremental_step_section(
        self,
        step_result: StepExecutionResult,
        step_number: int,
        context: WorkflowExecutionContext
    ) -> str:
        """
        Format a single step section for incremental appending.

        Args:
            step_result: The step execution result
            step_number: Sequential step number
            context: The workflow execution context

        Returns:
            Formatted step section markdown
        """
        # Find the step definition
        step_def = next((s for s in context.workflow.steps if s.id == step_result.step_id), None)

        step_name = step_def.name if step_def else step_result.step_id
        agent_name = str(step_def.agent) if step_def else "unknown"
        model = step_def.model if step_def else "unknown"
        prompt = step_result.resolved_prompt if hasattr(step_result, 'resolved_prompt') and step_result.resolved_prompt else (step_def.prompt if step_def else "No prompt available")
        execution_time = f"{step_result.duration_seconds:.0f}s" if step_result.duration_seconds else "N/A"

        # Format response - handle both success and failure cases
        if step_result.status == ExecutionStatus.COMPLETED:
            response = self._extract_response_text(step_result.output)
        else:
            response = f"**Error:** {step_result.error_message or 'Unknown error'}"

        return f"""### Step {step_number}: {step_name}
**Agent:** {agent_name} ({step_result.step_id})
**Model:** {model}
**Time:** {execution_time}

**Prompt:**
{prompt}

**Response:**
{response}"""

    def _atomic_write_file(self, filepath: str, content: str, file_system: FileSystemProtocol) -> None:
        """
        Atomically write content to a file to prevent corruption.

        Uses a temporary file and atomic rename to ensure file integrity
        even if the process is interrupted during writing.

        Args:
            filepath: Target file path
            content: Content to write
            file_system: File system implementation

        Raises:
            IncrementalMarkdownError: If atomic write fails
        """
        try:
            # Create temporary file in the same directory as target
            filepath_obj = Path(filepath)
            temp_filepath = str(filepath_obj.parent / f".tmp_{filepath_obj.name}_{os.getpid()}")

            # Write to temporary file first
            file_system.write_file(temp_filepath, content)

            # Attempt atomic rename (this is atomic on most filesystems)
            try:
                os.rename(temp_filepath, filepath)
            except OSError:
                # Fallback for cases where rename isn't atomic (rare)
                file_system.write_file(filepath, content)
                # Clean up temp file if it still exists
                try:
                    os.unlink(temp_filepath)
                except (OSError, FileNotFoundError):
                    pass

        except Exception as e:
            raise IncrementalMarkdownError(
                f"Atomic file write failed: {str(e)}",
                filepath=filepath,
                operation="atomic_write"
            ) from e

    def _ensure_directory_exists(self, filepath: str, file_system: FileSystemProtocol) -> None:
        """
        Ensure the directory for the given filepath exists.

        Args:
            filepath: The file path whose directory should exist
            file_system: File system implementation

        Raises:
            IncrementalMarkdownError: If directory creation fails
        """
        try:
            directory = str(Path(filepath).parent)
            file_system.create_directory(directory)
        except Exception as e:
            raise IncrementalMarkdownError(
                f"Failed to create directory: {str(e)}",
                filepath=filepath,
                operation="create_directory"
            ) from e

    # ============================================================================
    # REAL-TIME CONVERSATION UPDATE METHODS (US-011)
    # ============================================================================

    def append_step_pre_execution_to_conversation_document(
        self,
        context: WorkflowExecutionContext,
        step: Any,  # Step object
        step_number: int,
        filepath: str,
        file_system: FileSystemProtocol
    ) -> None:
        """
        Append a step's pre-execution information to the conversation document.

        This method adds the prompt being sent to the agent and execution start details
        to provide real-time visibility into workflow progress.

        Args:
            context: The workflow execution context
            step: The Step object about to be executed
            step_number: Sequential step number across all iterations
            filepath: Path to the conversation document
            file_system: File system implementation for dependency injection

        Raises:
            IncrementalMarkdownError: If step pre-execution append fails
        """
        try:
            # Read existing content
            if not file_system.file_exists(filepath):
                raise IncrementalMarkdownError(
                    "Conversation document does not exist for step pre-execution append",
                    filepath=filepath,
                    operation="append_step_pre_execution",
                    execution_id=context.execution_id
                )

            existing_content = file_system.read_file(filepath)

            # Format the pre-execution section
            pre_execution_section = self._format_step_pre_execution_section(step, step_number, context)

            # Find insertion point and update content
            updated_content = self._insert_step_section_before_related_files(
                existing_content, pre_execution_section
            )

            # Write updated document atomically
            self._atomic_write_file(filepath, updated_content, file_system)

        except Exception as e:
            if isinstance(e, IncrementalMarkdownError):
                raise
            raise IncrementalMarkdownError(
                f"Failed to append step pre-execution to conversation document: {str(e)}",
                filepath=filepath,
                operation="append_step_pre_execution",
                execution_id=context.execution_id,
                workflow_name=context.workflow.name
            ) from e

    def update_step_post_execution_in_conversation_document(
        self,
        context: WorkflowExecutionContext,
        step_result: StepExecutionResult,
        step_number: int,
        filepath: str,
        file_system: FileSystemProtocol
    ) -> None:
        """
        Update a step's section with post-execution information in the conversation document.

        This method finds the existing step section and adds the response and completion details
        to complete the real-time conversation tracking.

        Args:
            context: The workflow execution context
            step_result: The completed step execution result
            step_number: Sequential step number across all iterations
            filepath: Path to the conversation document
            file_system: File system implementation for dependency injection

        Raises:
            IncrementalMarkdownError: If step post-execution update fails
        """
        try:
            # Read existing content
            if not file_system.file_exists(filepath):
                raise IncrementalMarkdownError(
                    "Conversation document does not exist for step post-execution update",
                    filepath=filepath,
                    operation="update_step_post_execution",
                    execution_id=context.execution_id
                )

            existing_content = file_system.read_file(filepath)

            # Format the post-execution section
            post_execution_section = self._format_step_post_execution_section(step_result, context)

            # Find and update the existing step section
            updated_content = self._update_step_section_with_post_execution(
                existing_content, step_number, post_execution_section
            )

            # Write updated document atomically
            self._atomic_write_file(filepath, updated_content, file_system)

        except Exception as e:
            if isinstance(e, IncrementalMarkdownError):
                raise
            raise IncrementalMarkdownError(
                f"Failed to update step post-execution in conversation document: {str(e)}",
                filepath=filepath,
                operation="update_step_post_execution",
                execution_id=context.execution_id,
                workflow_name=context.workflow.name
            ) from e

    def _format_step_pre_execution_section(
        self,
        step: Any,  # Step object
        step_number: int,
        context: WorkflowExecutionContext
    ) -> str:
        """
        Format a step's pre-execution section for real-time conversation tracking.

        Args:
            step: The Step object about to be executed
            step_number: Sequential step number
            context: The workflow execution context

        Returns:
            Formatted pre-execution section markdown
        """
        from datetime import datetime, timezone

        step_name = getattr(step, 'name', step.id)
        agent_name = str(getattr(step, 'agent', 'unknown'))
        model = getattr(step, 'model', 'unknown')
        timeout = getattr(step, 'timeout', 'N/A')
        prompt = getattr(step, 'prompt', 'No prompt available')
        if prompt is None:
            prompt = 'No prompt available'

        # Get current timestamp
        started_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

        # Extract context files if available
        context_files = []
        if hasattr(step, 'context') and step.context:
            context_files.append("Context processing enabled")

        if hasattr(step, 'file_patterns') and step.file_patterns:
            context_files.extend([f"Pattern: {pattern}" for pattern in step.file_patterns])

        context_files_section = ""
        if context_files:
            context_files_section = f"""
**Context Files:**
{chr(10).join(f"- {cf}" for cf in context_files)}"""

        return f"""### Step {step_number}: {step_name}
**Started:** {started_at}
**Agent:** {agent_name} ({step.id})
**Model:** {model}
**Timeout:** {timeout} seconds

### Prompt Sent to Agent:
```
{prompt}
```{context_files_section}

**Status:** 🔄 Executing...

---"""

    def _format_step_post_execution_section(
        self,
        step_result: StepExecutionResult,
        context: WorkflowExecutionContext
    ) -> str:
        """
        Format a step's post-execution section for real-time conversation tracking.

        Args:
            step_result: The completed step execution result
            context: The workflow execution context

        Returns:
            Formatted post-execution section markdown
        """
        # Calculate duration and completion details
        completed_at = step_result.completed_at.strftime("%Y-%m-%d %H:%M:%S UTC") if step_result.completed_at else "N/A"
        duration_str = f"{step_result.duration_seconds:.0f}s" if step_result.duration_seconds else "N/A"

        # Format status
        if step_result.status == ExecutionStatus.COMPLETED:
            status = "✅ Success"
            response = self._extract_response_text(step_result.output)
        else:
            status = f"❌ {step_result.status.value.title()}"
            response = f"**Error:** {step_result.error_message or 'Unknown error'}"

        # Check for files created (placeholder for future enhancement)
        files_created_section = ""
        # This would be enhanced in future to detect actual files created

        return f"""
**Completed:** {completed_at}
**Duration:** {duration_str}
**Status:** {status}

### Agent Response:
```
{response}
```{files_created_section}

---"""

    def _insert_step_section_before_related_files(self, existing_content: str, step_section: str) -> str:
        """
        Insert a step section before the related files section in existing content.

        Args:
            existing_content: Current document content
            step_section: Step section to insert

        Returns:
            Updated content with step section inserted
        """
        related_files_marker = "## Related Files"
        if related_files_marker in existing_content:
            # Insert step before related files section
            parts = existing_content.split(related_files_marker)
            if len(parts) == 2:
                return f"{parts[0]}{step_section}\n\n{related_files_marker}{parts[1]}"
            else:
                # Fallback: append at the end
                return f"{existing_content}\n\n{step_section}"
        else:
            # No related files section yet, append step
            return f"{existing_content}\n\n{step_section}"

    def _update_step_section_with_post_execution(
        self,
        existing_content: str,
        step_number: int,
        post_execution_section: str
    ) -> str:
        """
        Update an existing step section with post-execution information.

        Args:
            existing_content: Current document content
            step_number: Step number to update
            post_execution_section: Post-execution content to add

        Returns:
            Updated content with post-execution information added
        """
        step_header = f"### Step {step_number}:"
        executing_status = "**Status:** 🔄 Executing..."

        # Find the step section and the executing status line
        lines = existing_content.split('\n')
        updated_lines = []
        in_target_step = False
        step_updated = False

        for line in lines:
            if line.startswith(step_header):
                in_target_step = True
                updated_lines.append(line)
            elif in_target_step and line.strip() == executing_status:
                # Replace the executing status with post-execution info
                updated_lines.extend(post_execution_section.split('\n'))
                step_updated = True
                in_target_step = False
            elif in_target_step and line.startswith('### Step ') and not line.startswith(step_header):
                # Entering next step, stop looking
                in_target_step = False
                updated_lines.append(line)
            else:
                updated_lines.append(line)

        if not step_updated:
            # Fallback: if we couldn't find the executing status, append at end
            return f"{existing_content}\n{post_execution_section}"

        return '\n'.join(updated_lines)