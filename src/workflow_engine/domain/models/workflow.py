from pydantic import BaseModel, Field, field_validator
from typing import List, Any, Union, Dict
from enum import Enum
from .step import Step

class ExecutionMode(str, Enum):
    LOOP = "loop"
    SINGLE = "single"

class DurationType(str, Enum):
    SECONDS = "seconds"
    MINUTES = "minutes"
    HOURS = "hours"

class WorkflowSettings(BaseModel):
    execution_mode: ExecutionMode
    max_iterations: int = Field(default=5, gt=0)
    max_duration: int = Field(default=7200, gt=0)
    max_duration_type: DurationType = DurationType.SECONDS

class WorkflowInput(BaseModel):
    name: str
    value: Any

class Workflow(BaseModel):
    name: str
    inputs: List[WorkflowInput]  # Always converted to this format internally
    settings: WorkflowSettings
    steps: List[Step]

    @field_validator('inputs', mode='before')
    @classmethod
    def convert_inputs_to_workflow_input_list(cls, v):
        """
        Convert various input formats to List[WorkflowInput] for internal consistency.

        Supports:
        1. Legacy format: List[WorkflowInput] - passes through unchanged
        2. New dict format: Dict[str, str] - converts to List[WorkflowInput]
        3. Empty dict/list - handles gracefully

        This ensures backward compatibility while enabling the new simplified format.
        """
        if isinstance(v, list):
            # Legacy format: already List[WorkflowInput] or list of dicts
            return v
        elif isinstance(v, dict):
            # New dict format: convert to List[WorkflowInput]
            return [WorkflowInput(name=key, value=value) for key, value in v.items()]
        else:
            # Invalid format - let Pydantic handle the error
            return v

