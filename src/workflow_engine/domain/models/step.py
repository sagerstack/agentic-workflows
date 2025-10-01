from pydantic import BaseModel, Field, field_validator, model_validator
from typing import Optional, List, Dict, Any, Union, Literal
from enum import Enum
import glob
import re

class AgentType(str, Enum):
    """Enumeration of supported agent types for workflow execution."""
    CLAUDE_CODE = "claude_code"
    CLAUDE_CLI = "claude_cli"
    GEMINI_CLI = "gemini_cli"
    CURSOR_CLI = "cursor_cli"


class ContextFormat(str, Enum):
    """Enumeration of supported context formats for step execution."""
    TEXT = "text"
    FILE = "file"


class OutputType(str, Enum):
    """Enumeration of supported output types for step outputs."""
    RAW_TEXT = "raw-text"
    FILE = "file"


class StepContext(BaseModel):
    """Domain model representing context configuration for a workflow step.

    This model defines how additional context (text instructions or file references)
    should be provided to agents during step execution. It supports two formats:
    - TEXT: Direct text instructions appended to the prompt
    - FILE: CSV list of file paths referenced using native CLI @ syntax
    """

    format: ContextFormat = Field(..., description="Context format: text or file")
    content: str = Field(..., min_length=1, description="Context content: text or CSV file list")

    @field_validator('content')
    @classmethod
    def validate_content(cls, v):
        """Validate context content is not empty or whitespace-only."""
        if not v or not v.strip():
            raise ValueError("Context content must be non-empty and not whitespace-only")
        return v

    class Config:
        """Pydantic configuration."""
        use_enum_values = True
        validate_assignment = True
        extra = "forbid"  # Prevent unknown fields for data integrity


class StepOutput(BaseModel):
    """Domain model representing a single output definition for a workflow step.

    This model defines what outputs are expected from a step execution,
    supporting both raw text capture and file pattern matching for
    deterministic output validation.
    """

    type: OutputType = Field(..., description="Type of output to capture or validate")
    pattern: Optional[str] = Field(None, description="Pattern for file outputs (glob pattern)")
    required: bool = Field(default=True, description="Whether this output is required for step success")
    description: Optional[str] = Field(None, description="Human-readable description of the output")

    @model_validator(mode='after')
    def validate_file_pattern(self):
        """Validate that file outputs have patterns and raw-text outputs don't."""
        if self.type == OutputType.FILE:
            if not self.pattern:
                raise ValueError("File outputs must specify a pattern")
            # Validate glob pattern is reasonable
            if not isinstance(self.pattern, str) or len(self.pattern.strip()) == 0:
                raise ValueError("File pattern must be a non-empty string")
            # Basic validation for glob syntax
            try:
                # Test if pattern contains valid glob characters
                if not any(char in self.pattern for char in ['*', '?', '[', ']']):
                    # Pattern without wildcards should at least be a valid filename
                    if '/' in self.pattern and not self.pattern.startswith('./'):
                        # Absolute paths not allowed for security
                        raise ValueError("File patterns should be relative paths")
            except Exception as e:
                raise ValueError(f"Invalid file pattern '{self.pattern}': {str(e)}")

        elif self.type == OutputType.RAW_TEXT:
            if self.pattern is not None:
                raise ValueError("Raw text outputs should not specify a pattern")

        return self

    @classmethod
    def raw_text(cls, required: bool = True, description: Optional[str] = None) -> 'StepOutput':
        """Factory method for creating raw text output definitions."""
        return cls(
            type=OutputType.RAW_TEXT,
            required=required,
            description=description or "Primary text output from agent execution"
        )

    @classmethod
    def file_pattern(cls, pattern: str, required: bool = True, description: Optional[str] = None) -> 'StepOutput':
        """Factory method for creating file pattern output definitions."""
        return cls(
            type=OutputType.FILE,
            pattern=pattern,
            required=required,
            description=description or f"Files matching pattern: {pattern}"
        )

    def __str__(self) -> str:
        """String representation for debugging and logging."""
        if self.type == OutputType.RAW_TEXT:
            return f"raw-text output ({'required' if self.required else 'optional'})"
        else:
            return f"file output '{self.pattern}' ({'required' if self.required else 'optional'})"

class Step(BaseModel):
    """Domain model representing a single step in a workflow.

    A Step defines the execution unit of a workflow, including the agent to use,
    the prompt to execute, and the expected outputs for validation.

    This model supports both legacy field names (reusable_prompt) and new field
    names (prompt) for backward compatibility during the transition period.
    """

    id: str = Field(..., description="Unique identifier for the step")
    name: str = Field(..., description="Human-readable name for the step")

    # Support both old and new field names for backward compatibility
    prompt: Optional[str] = Field(None, description="Prompt to execute with the agent")
    reusable_prompt: Optional[str] = Field(None, description="Legacy field name for prompt (deprecated)")

    agent: AgentType = Field(..., description="Primary agent to execute this step")
    fallback_agent: Optional[AgentType] = Field(None, description="Fallback agent if primary fails")
    model: str = Field(..., description="Model identifier for the agent")
    timeout: Optional[int] = Field(default=300, gt=0, description="Execution timeout in seconds")
    color: Optional[str] = Field(None, description="Color for UI display")
    mcp_server_file: Optional[str] = Field(None, description="MCP server configuration file")

    # Legacy file handling (deprecated, use outputs instead)
    file_patterns: Optional[List[str]] = Field(None, description="Legacy file patterns (deprecated)")
    file_search_dir: Optional[str] = Field(None, description="Legacy file search directory (deprecated)")

    # New outputs field for US-002
    outputs: Optional[List[StepOutput]] = Field(
        default_factory=lambda: [StepOutput.raw_text()],
        description="List of expected outputs from this step"
    )

    # New context field for US-008
    context: Optional[StepContext] = Field(None, description="Step context configuration")

    @model_validator(mode='after')
    def validate_prompt_compatibility(self):
        """Ensure either prompt or reusable_prompt is provided, with prompt taking precedence."""
        if not self.prompt and not self.reusable_prompt:
            raise ValueError("Either 'prompt' or 'reusable_prompt' must be provided")

        # If both are provided, prompt takes precedence and we clear reusable_prompt
        if self.prompt and self.reusable_prompt:
            self.reusable_prompt = None

        # If only reusable_prompt is provided, copy it to prompt for internal use
        if not self.prompt and self.reusable_prompt:
            self.prompt = self.reusable_prompt

        return self

    @field_validator('outputs')
    @classmethod
    def validate_outputs(cls, v):
        """Validate outputs configuration."""
        if not v:
            # Default to raw text output if none specified
            return [StepOutput.raw_text()]

        # Ensure at least one output is defined
        if len(v) == 0:
            return [StepOutput.raw_text()]

        # Validate that file patterns don't overlap dangerously
        file_patterns = [output.pattern for output in v if output.type == OutputType.FILE and output.pattern]
        if len(file_patterns) != len(set(file_patterns)):
            raise ValueError("Duplicate file patterns are not allowed")

        return v

    @field_validator('id')
    @classmethod
    def validate_id(cls, v):
        """Validate step ID format."""
        if not v or not isinstance(v, str):
            raise ValueError("Step ID must be a non-empty string")

        # Ensure ID is suitable for references (alphanumeric, underscore, hyphen)
        if not re.match(r'^[a-zA-Z0-9_-]+$', v):
            raise ValueError("Step ID must contain only alphanumeric characters, underscores, and hyphens")

        return v

    @property
    def effective_prompt(self) -> str:
        """Get the effective prompt, preferring the new prompt field."""
        return self.prompt or self.reusable_prompt or ""

    @property
    def has_file_outputs(self) -> bool:
        """Check if this step expects file outputs."""
        return any(output.type == OutputType.FILE for output in (self.outputs or []))

    @property
    def required_file_patterns(self) -> List[str]:
        """Get list of required file patterns."""
        return [
            output.pattern for output in (self.outputs or [])
            if output.type == OutputType.FILE and output.required and output.pattern
        ]

    @property
    def optional_file_patterns(self) -> List[str]:
        """Get list of optional file patterns."""
        return [
            output.pattern for output in (self.outputs or [])
            if output.type == OutputType.FILE and not output.required and output.pattern
        ]

    def add_output(self, output: StepOutput) -> None:
        """Add an output definition to this step."""
        if self.outputs is None:
            self.outputs = []
        self.outputs.append(output)

    def add_file_output(self, pattern: str, required: bool = True, description: Optional[str] = None) -> None:
        """Convenience method to add a file output."""
        self.add_output(StepOutput.file_pattern(pattern, required, description))

    def add_raw_text_output(self, required: bool = True, description: Optional[str] = None) -> None:
        """Convenience method to add a raw text output."""
        self.add_output(StepOutput.raw_text(required, description))

    class Config:
        """Pydantic configuration."""
        use_enum_values = True
        validate_assignment = True
        extra = "forbid"  # Prevent unknown fields for data integrity
