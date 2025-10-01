"""Universal variable substitution service for all fields in workflow YAML files.

This service provides comprehensive variable substitution capabilities that work
across all string fields in Step objects, not just prompts. It recursively
processes nested objects and lists while preserving data types and structure.
"""

import logging
from typing import Any, Dict, List, Union, Optional, TYPE_CHECKING
from pydantic import BaseModel

from .variable_substitution_service import VariableSubstitutionService
from ..exceptions import VariableSubstitutionError

if TYPE_CHECKING:
    from ..models.execution_context import WorkflowExecutionContext


class UniversalSubstitutionService:
    """Service that provides universal variable substitution across all Step fields.

    This service extends the existing VariableSubstitutionService to work on:
    - All string fields in Step objects (prompt, model, timeout, etc.)
    - Nested objects like StepContext and StepOutput
    - Lists of objects and strings
    - Preserves data types and object structure
    """

    def __init__(self, variable_substitution_service: VariableSubstitutionService):
        """Initialize with existing variable substitution service.

        Args:
            variable_substitution_service: The core variable substitution service
        """
        self._variable_service = variable_substitution_service
        self.logger = logging.getLogger(__name__)

    def substitute_step_fields(
        self,
        step: BaseModel,
        context: Dict[str, Any],
        execution_context: Optional["WorkflowExecutionContext"] = None
    ) -> BaseModel:
        """Apply universal variable substitution to all fields in a Step object.

        Args:
            step: The Step object to process
            context: Variable substitution context
            execution_context: Optional execution context for cross-iteration support

        Returns:
            New Step object with all string fields having variables substituted

        Raises:
            VariableSubstitutionError: If variable substitution fails
        """
        self.logger.debug(f"Starting universal substitution for step: {step.id}")

        try:
            # Convert step to dict for processing
            step_dict = step.model_dump()

            # Apply recursive substitution to all fields
            processed_dict = self._substitute_recursive(
                step_dict, context, execution_context
            )

            # Create new step instance with substituted values
            substituted_step = step.__class__.model_validate(processed_dict)

            self.logger.debug(
                f"Universal substitution completed for step: {step.id}",
                extra={
                    "step_id": step.id,
                    "fields_processed": len(processed_dict)
                }
            )

            return substituted_step

        except Exception as e:
            self.logger.error(
                f"Universal substitution failed for step: {step.id}",
                exc_info=True,
                extra={"step_id": step.id, "error": str(e)}
            )

            # Create error context for the exception
            from ..exceptions import ExecutionErrorContext
            error_context = ExecutionErrorContext(
                execution_id="unknown",
                workflow_name="unknown",
                step_id=step.id
            )

            raise VariableSubstitutionError(
                message=f"Universal substitution failed for step {step.id}: {str(e)}",
                context=error_context,
                template="<universal_step_substitution>",
                missing_variables=[]
            ) from e

    def _substitute_recursive(
        self,
        obj: Any,
        context: Dict[str, Any],
        execution_context: Optional["WorkflowExecutionContext"] = None
    ) -> Any:
        """Recursively apply variable substitution to an object.

        Args:
            obj: Object to process (dict, list, string, or primitive)
            context: Variable substitution context
            execution_context: Optional execution context

        Returns:
            Object with all string values having variables substituted
        """
        if isinstance(obj, str):
            # Apply variable substitution to string values
            return self._substitute_string_value(obj, context, execution_context)

        elif isinstance(obj, dict):
            # Recursively process dictionary values
            return {
                key: self._substitute_recursive(value, context, execution_context)
                for key, value in obj.items()
            }

        elif isinstance(obj, list):
            # Recursively process list items
            return [
                self._substitute_recursive(item, context, execution_context)
                for item in obj
            ]

        else:
            # Return primitive values unchanged (int, bool, None, etc.)
            return obj

    def _substitute_string_value(
        self,
        value: str,
        context: Dict[str, Any],
        execution_context: Optional["WorkflowExecutionContext"] = None
    ) -> str:
        """Apply variable substitution to a single string value.

        Args:
            value: String value to process
            context: Variable substitution context
            execution_context: Optional execution context

        Returns:
            String with variables substituted
        """
        if not value or not isinstance(value, str):
            return value

        # Skip substitution if no variables are present
        if not self._contains_variables(value):
            return value

        try:
            if execution_context:
                return self._variable_service.substitute_with_execution_context(
                    value, context, execution_context
                )
            else:
                return self._variable_service.substitute(value, context)

        except VariableSubstitutionError:
            # Re-raise substitution errors for proper handling upstream
            raise
        except Exception as e:
            # Create error context for the exception
            from ..exceptions import ExecutionErrorContext
            error_context = ExecutionErrorContext(
                execution_id="unknown",
                workflow_name="unknown"
            )

            # Wrap unexpected errors in substitution error
            raise VariableSubstitutionError(
                message=f"Unexpected error during variable substitution: {str(e)}",
                context=error_context,
                template=value,
                missing_variables=[]
            ) from e

    def _contains_variables(self, value: str) -> bool:
        """Check if a string contains variable references.

        Args:
            value: String to check

        Returns:
            True if string contains variable patterns like ${var} or {var}
        """
        # Use the same pattern as VariableSubstitutionService
        return bool(self._variable_service.variable_pattern.search(value))

    def substitute_context_content(
        self,
        content: str,
        context: Dict[str, Any],
        execution_context: Optional["WorkflowExecutionContext"] = None
    ) -> str:
        """Specialized method for substituting variables in context content.

        This handles the specific case of context.content which can contain
        comma-separated file paths with variables.

        Args:
            content: Context content (usually CSV file paths)
            context: Variable substitution context
            execution_context: Optional execution context

        Returns:
            Content with all variables substituted
        """
        if not content or not self._contains_variables(content):
            return content

        self.logger.debug(f"Substituting variables in context content: {content[:100]}...")

        try:
            # Handle CSV content by processing each part separately to maintain structure
            if ',' in content:
                parts = [part.strip() for part in content.split(',')]
                substituted_parts = [
                    self._substitute_string_value(part, context, execution_context)
                    for part in parts
                ]
                result = ','.join(substituted_parts)
            else:
                result = self._substitute_string_value(content, context, execution_context)

            self.logger.debug(f"Context content substitution completed: {result[:100]}...")
            return result

        except Exception as e:
            self.logger.error(
                f"Context content substitution failed: {str(e)}",
                extra={"original_content": content[:200]}
            )
            raise

    def get_substitution_summary(self, original_step: BaseModel, substituted_step: BaseModel) -> Dict[str, Any]:
        """Generate a summary of substitutions made for debugging and logging.

        Args:
            original_step: Original step before substitution
            substituted_step: Step after substitution

        Returns:
            Dictionary with substitution summary information
        """
        summary = {
            "step_id": getattr(original_step, 'id', 'unknown'),
            "substitutions_made": [],
            "fields_processed": 0,
            "variables_found": []
        }

        try:
            original_dict = original_step.model_dump()
            substituted_dict = substituted_step.model_dump()

            self._compare_and_collect_changes(
                original_dict, substituted_dict, summary, path=""
            )

        except Exception as e:
            summary["error"] = str(e)

        return summary

    def _compare_and_collect_changes(
        self,
        original: Any,
        substituted: Any,
        summary: Dict[str, Any],
        path: str
    ) -> None:
        """Recursively compare original and substituted values to collect changes.

        Args:
            original: Original value
            substituted: Substituted value
            summary: Summary dictionary to update
            path: Current field path for logging
        """
        if isinstance(original, dict) and isinstance(substituted, dict):
            for key in original.keys():
                new_path = f"{path}.{key}" if path else key
                self._compare_and_collect_changes(
                    original.get(key), substituted.get(key), summary, new_path
                )
        elif isinstance(original, list) and isinstance(substituted, list):
            for i, (orig_item, subst_item) in enumerate(zip(original, substituted)):
                new_path = f"{path}[{i}]"
                self._compare_and_collect_changes(orig_item, subst_item, summary, new_path)
        elif isinstance(original, str) and isinstance(substituted, str):
            summary["fields_processed"] += 1
            if original != substituted:
                if self._contains_variables(original):
                    summary["substitutions_made"].append({
                        "field": path,
                        "original": original[:100] + "..." if len(original) > 100 else original,
                        "substituted": substituted[:100] + "..." if len(substituted) > 100 else substituted
                    })
                    # Extract variable names from original
                    variables = self._variable_service.variable_pattern.findall(original)
                    summary["variables_found"].extend(variables)