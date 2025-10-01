import os
import re
import logging
import difflib
from typing import Dict, Any, Optional, TYPE_CHECKING

from ..exceptions import VariableSubstitutionError

if TYPE_CHECKING:
    from ..models.execution_context import WorkflowExecutionContext
    from .enhanced_logging_service import EnhancedLoggingService


class VariableSubstitutionService:
    """Handles variable substitution in prompts and other template strings.

    Enhanced to support:
    - Environment variables: {ENV_VAR_NAME}
    - Default values: {variable:default_value}
    - Cross-iteration step outputs: {step_id.output[iteration-1]}
    - WorkflowExecutionContext integration
    - Variable resolution priority
    - Enhanced error handling with suggestions
    - Variable debugging and logging
    """

    def __init__(self, debug: bool = False, correlation_id: Optional[str] = None,
                 enhanced_logging_service: Optional["EnhancedLoggingService"] = None):
        """
        Initialize the variable substitution service.

        Args:
            debug: Enable debug logging for variable substitution
            correlation_id: Correlation ID for tracing and logging
            enhanced_logging_service: Enhanced logging service for Phase 4 transparency
        """
        # Pattern to match both ${variable_name} and {variable_name} formats
        # This supports:
        # - ${variable_name} (legacy format with $ prefix)
        # - {variable_name} (new format without $ prefix)
        # - ${step_id.output} or {step_id.output}
        # - ${variable:default} or {variable:default}
        # But EXCLUDES nested braces like {{literal}} to avoid conflicts
        self.variable_pattern = re.compile(r'(?<!\{)(?:\$)?\{([^}]+)\}(?!\})')

        # Pattern to match step output with iteration reference: {step_id.output[iteration-1]}
        self.iteration_pattern = re.compile(r'^([^.]+)\.output\[(.+)\]$')

        # Pattern to match default value: {variable:default_value}
        self.default_pattern = re.compile(r'^([^:]+):(.*)$')

        # Pattern to match step output reference: {step_id.output}
        self.step_output_pattern = re.compile(r'^([^.]+)\.output$')

        # Pattern to match file content reference: {file:path/to/file}
        self.file_pattern = re.compile(r'^file:(.+)$')

        # Pattern to validate step property references
        self.step_property_pattern = re.compile(r'^([^.]+)\.([^.]+)$')

        self.debug = debug
        self.correlation_id = correlation_id
        self.logger = logging.getLogger(__name__)

        # Phase 4: Enhanced logging integration
        self._enhanced_logging_service = enhanced_logging_service

        if self.debug:
            self.logger.setLevel(logging.DEBUG)

    def substitute(self, template: str, context: Dict[str, Any]) -> str:
        """
        Substitutes all variables in the template string with values from the context.

        Args:
            template: The string containing variables to be substituted.
            context: A dictionary containing the values for substitution.

        Returns:
            The template string with all variables replaced.

        Raises:
            VariableSubstitutionError: If a variable is not found in any source.
        """
        if self.debug:
            self.logger.debug(
                "Starting variable substitution",
                extra={
                    "template": template,
                    "context_keys": list(context.keys()),
                    "correlation_id": self.correlation_id
                }
            )

        # Phase 4: Collect missing variables for enhanced logging
        missing_vars = []
        resolved_vars = []

        def replace_variable(match):
            var_name = match.group(1)
            try:
                resolved_value = self._resolve_variable(var_name, context)
                resolved_vars.append(var_name)

                if self.debug:
                    self.logger.debug(
                        "Variable resolved",
                        extra={
                            "variable": var_name,
                            "resolved_value": str(resolved_value)[:100],  # Truncate for logging
                            "correlation_id": self.correlation_id
                        }
                    )

                return resolved_value
            except VariableSubstitutionError:
                missing_vars.append(var_name)
                raise

        try:
            result = self.variable_pattern.sub(replace_variable, template)

            # Phase 4: Log successful variable resolution with context
            if self._enhanced_logging_service:
                self._log_variable_resolution_success(template, context, resolved_vars)

            if self.debug:
                self.logger.debug(
                    "Variable substitution completed",
                    extra={
                        "original_template": template,
                        "final_result": result[:200],  # Truncate for logging
                        "correlation_id": self.correlation_id
                    }
                )

            return result
        except VariableSubstitutionError as e:
            # Phase 4: Log failed variable resolution with comprehensive context
            if self._enhanced_logging_service:
                self._log_variable_resolution_failure(template, context, missing_vars)

            if self.debug:
                self.logger.error(
                    "Variable substitution failed",
                    extra={
                        "template": template,
                        "error": str(e),
                        "correlation_id": self.correlation_id
                    }
                )
            raise e

    def substitute_with_execution_context(
        self,
        template: str,
        context: Dict[str, Any],
        execution_context: "WorkflowExecutionContext"
    ) -> str:
        """
        Substitutes variables with access to WorkflowExecutionContext for step outputs.

        Args:
            template: The string containing variables to be substituted
            context: Dictionary containing context variables
            execution_context: WorkflowExecutionContext for accessing step outputs

        Returns:
            The template string with all variables replaced

        Raises:
            VariableSubstitutionError: If a variable is not found in any source
        """
        if self.debug:
            self.logger.debug(
                "Starting variable substitution with execution context",
                extra={
                    "template": template,
                    "context_keys": list(context.keys()),
                    "execution_id": execution_context.execution_id,
                    "current_iteration": execution_context.current_iteration,
                    "correlation_id": self.correlation_id
                }
            )

        # Phase 4: Collect variables and scope information for enhanced logging
        missing_vars = []
        resolved_vars = []
        cross_iteration_accesses = []

        def replace_variable(match):
            var_name = match.group(1)
            try:
                resolved_value = self._resolve_variable_with_execution_context(
                    var_name, context, execution_context
                )
                resolved_vars.append(var_name)

                # Phase 4: Track cross-iteration access patterns
                if self.iteration_pattern.match(var_name):
                    cross_iteration_accesses.append(self._analyze_cross_iteration_access(
                        var_name, execution_context
                    ))

                if self.debug:
                    self.logger.debug(
                        "Variable resolved with execution context",
                        extra={
                            "variable": var_name,
                            "resolved_value": str(resolved_value)[:100],
                            "correlation_id": self.correlation_id
                        }
                    )

                return resolved_value
            except VariableSubstitutionError:
                missing_vars.append(var_name)
                raise

        try:
            result = self.variable_pattern.sub(replace_variable, template)

            # Phase 4: Log comprehensive variable resolution with execution context
            if self._enhanced_logging_service:
                self._log_execution_context_variable_resolution(
                    template, context, execution_context, resolved_vars, cross_iteration_accesses
                )

            if self.debug:
                self.logger.debug(
                    "Variable substitution with execution context completed",
                    extra={
                        "original_template": template,
                        "final_result": result[:200],
                        "correlation_id": self.correlation_id
                    }
                )

            return result
        except VariableSubstitutionError as e:
            # Phase 4: Log failed execution context variable resolution
            if self._enhanced_logging_service:
                self._log_execution_context_variable_failure(
                    template, context, execution_context, missing_vars
                )

            if self.debug:
                self.logger.error(
                    "Variable substitution with execution context failed",
                    extra={
                        "template": template,
                        "error": str(e),
                        "correlation_id": self.correlation_id
                    }
                )
            raise e

    def _resolve_variable(self, var_name: str, context: Dict[str, Any]) -> str:
        """
        Resolves a single variable reference using priority order:
        1. Context variables (including step outputs)
        2. Environment variables
        3. Default values

        Args:
            var_name: The variable name to resolve
            context: Context dictionary

        Returns:
            The resolved value as a string

        Raises:
            VariableSubstitutionError: If variable cannot be resolved
        """
        # Check for default value pattern: {variable:default_value}
        default_match = self.default_pattern.match(var_name)
        if default_match:
            base_var_name = default_match.group(1)
            default_value = default_match.group(2)

            # Try to resolve the base variable first
            try:
                return self._resolve_simple_variable(base_var_name, context)
            except VariableSubstitutionError:
                # Use default value if base variable not found
                return default_value

        # No default value pattern, resolve directly
        return self._resolve_simple_variable(var_name, context)

    def _resolve_simple_variable(self, var_name: str, context: Dict[str, Any]) -> str:
        """
        Resolves a simple variable (no default value) using priority order.

        Priority order:
        1. Context variables (step outputs and regular variables)
        2. File content references
        3. Environment variables

        Args:
            var_name: The variable name to resolve
            context: Context dictionary

        Returns:
            The resolved value as a string

        Raises:
            VariableSubstitutionError: If variable cannot be resolved
        """
        # Priority 1: Context variables (including step outputs)
        if var_name in context:
            value = context[var_name]
            return str(value) if value is not None else ""

        # Priority 2: File content references
        file_match = self.file_pattern.match(var_name)
        if file_match:
            file_path = file_match.group(1)
            try:
                with open(file_path, 'r') as f:
                    return f.read()
            except FileNotFoundError:
                self._raise_file_error(f"File not found for variable: {var_name}", var_name, file_path)
            except Exception as e:
                self._raise_file_error(f"Could not read file for variable {var_name}: {e}", var_name, file_path)

        # Handle step output references: {step_id.output}
        if self.step_output_pattern.match(var_name):
            # Return empty string for missing step outputs (existing behavior)
            return str(context.get(var_name, ""))

        # Validate step property references (only .output is supported)
        step_property_match = self.step_property_pattern.match(var_name)
        if step_property_match:
            step_id = step_property_match.group(1)
            property_name = step_property_match.group(2)
            if property_name != 'output':
                self._raise_invalid_step_property_error(var_name, step_id, property_name)

        # Priority 3: Environment variables
        env_value = os.environ.get(var_name)
        if env_value is not None:
            return env_value

        # Variable not found - provide helpful error message
        self._raise_variable_not_found_error(var_name, context)

    def _resolve_variable_with_execution_context(
        self,
        var_name: str,
        context: Dict[str, Any],
        execution_context: "WorkflowExecutionContext"
    ) -> str:
        """
        Resolves a variable with access to execution context for cross-iteration step outputs.

        Priority order:
        1. Step outputs from current iteration
        2. Step outputs from previous iterations
        3. Context variables
        4. File content references
        5. Environment variables
        6. Default values

        Args:
            var_name: The variable name to resolve
            context: Context dictionary
            execution_context: WorkflowExecutionContext for accessing step outputs

        Returns:
            The resolved value as a string

        Raises:
            VariableSubstitutionError: If variable cannot be resolved
        """
        # Check for default value pattern
        default_match = self.default_pattern.match(var_name)
        if default_match:
            base_var_name = default_match.group(1)
            default_value = default_match.group(2)

            try:
                return self._resolve_with_execution_context_no_default(
                    base_var_name, context, execution_context
                )
            except VariableSubstitutionError:
                return default_value

        # No default value pattern
        return self._resolve_with_execution_context_no_default(
            var_name, context, execution_context
        )

    def _resolve_with_execution_context_no_default(
        self,
        var_name: str,
        context: Dict[str, Any],
        execution_context: "WorkflowExecutionContext"
    ) -> str:
        """
        Resolves a variable with execution context (no default value handling).
        """
        # Check for cross-iteration step output: {step_id.output[iteration-1]}
        iteration_match = self.iteration_pattern.match(var_name)
        if iteration_match:
            step_id = iteration_match.group(1)
            iteration_ref = iteration_match.group(2)

            # Parse iteration reference
            if iteration_ref == "iteration-1":
                # Previous iteration
                target_iteration = execution_context.current_iteration - 1
            else:
                # Specific iteration number
                try:
                    target_iteration = int(iteration_ref)
                except ValueError:
                    self._raise_invalid_iteration_error(var_name, iteration_ref)

            if target_iteration < 1:
                self._raise_invalid_iteration_range_error(var_name, iteration_ref)

            try:
                output = execution_context.get_step_output(step_id, target_iteration)
                return str(output) if output is not None else ""
            except Exception as e:
                self._raise_step_output_access_error(step_id, target_iteration, str(e))

        # Priority 1: Step outputs from current iteration via execution context
        step_output_match = self.step_output_pattern.match(var_name)
        if step_output_match:
            step_id = step_output_match.group(1)
            try:
                output = execution_context.get_step_output(step_id)
                return str(output) if output is not None else ""
            except Exception:
                # Fallback to context or return empty string
                return str(context.get(var_name, ""))

        # Priority 2: Regular context variables
        if var_name in context:
            value = context[var_name]
            return str(value) if value is not None else ""

        # Priority 3: File content references
        file_match = self.file_pattern.match(var_name)
        if file_match:
            file_path = file_match.group(1)
            try:
                with open(file_path, 'r') as f:
                    return f.read()
            except FileNotFoundError:
                self._raise_file_error(f"File not found for variable: {var_name}", var_name, file_path)
            except Exception as e:
                self._raise_file_error(f"Could not read file for variable {var_name}: {e}", var_name, file_path)

        # Priority 4: Environment variables
        env_value = os.environ.get(var_name)
        if env_value is not None:
            return env_value

        # Variable not found
        self._raise_variable_not_found_error(var_name, context)

    def _raise_variable_not_found_error(self, var_name: str, context: Dict[str, Any], template: str = "") -> None:
        """
        Raises a helpful VariableSubstitutionError with suggestions.

        Args:
            var_name: The variable name that was not found
            context: Context dictionary for generating suggestions

        Raises:
            VariableSubstitutionError: Always raises with helpful message
        """
        error_parts = [f"Variable '{var_name}' not found"]

        # Get available context variables
        context_vars = list(context.keys())

        # Get available environment variables (limit to reasonable number)
        env_vars = list(os.environ.keys())[:20]  # Show first 20 env vars

        # Add suggestions for similar variable names
        similar_context = difflib.get_close_matches(var_name, context_vars, n=3, cutoff=0.6)
        similar_env = difflib.get_close_matches(var_name, env_vars, n=3, cutoff=0.6)

        if similar_context or similar_env:
            suggestions = []
            if similar_context:
                suggestions.extend(similar_context)
            if similar_env:
                suggestions.extend(similar_env)
            error_parts.append(f"Did you mean: {', '.join(suggestions[:3])}?")

        # Add available variables info
        if context_vars:
            error_parts.append(f"Available context variables: {', '.join(context_vars[:10])}")
            if len(context_vars) > 10:
                error_parts.append(f"... and {len(context_vars) - 10} more")

        if env_vars:
            error_parts.append(f"Available environment variables: {', '.join(env_vars[:5])}")
            if len(env_vars) > 5:
                error_parts.append(f"... and {len(env_vars) - 5} more")

        # Add usage examples
        error_parts.append(
            "Usage examples: {variable_name}, {step_id.output}, "
            "{ENV_VAR}, {variable:default_value}, {step_id.output[iteration-1]}"
        )

        from ..exceptions import ExecutionErrorContext

        error_context = ExecutionErrorContext(
            execution_id=context.get("execution_id", "unknown"),
            workflow_name=context.get("workflow_name", "unknown"),
            current_iteration=context.get("current_iteration"),
            step_id=context.get("step_id")
        )

        raise VariableSubstitutionError(
            message=". ".join(error_parts),
            context=error_context,
            template=template,
            missing_variables=[var_name]
        )

    def _create_error_context(self, var_name: str = "", context: Dict[str, Any] = None) -> "ExecutionErrorContext":
        """Create an ExecutionErrorContext for error reporting."""
        from ..exceptions import ExecutionErrorContext

        context = context or {}
        return ExecutionErrorContext(
            execution_id=context.get("execution_id", "unknown"),
            workflow_name=context.get("workflow_name", "unknown"),
            correlation_id=self.correlation_id,
            current_iteration=context.get("current_iteration"),
            step_id=context.get("step_id")
        )

    def _raise_file_error(self, message: str, var_name: str, file_path: str, template: str = "") -> None:
        """Raise a VariableSubstitutionError for file-related issues."""
        error_context = self._create_error_context(var_name)
        raise VariableSubstitutionError(
            message=message,
            context=error_context,
            template=template,
            missing_variables=[var_name]
        )

    def _raise_invalid_step_property_error(self, var_name: str, step_id: str, property_name: str, template: str = "") -> None:
        """Raise a VariableSubstitutionError for invalid step property references."""
        message = (
            f"Invalid step reference format '{var_name}'. "
            f"Step references only support '.output' property. "
            f"Use '{step_id}.output' instead."
        )
        error_context = self._create_error_context(var_name)
        raise VariableSubstitutionError(
            message=message,
            context=error_context,
            template=template,
            missing_variables=[var_name]
        )

    def _raise_invalid_iteration_error(self, var_name: str, iteration_ref: str, template: str = "") -> None:
        """Raise a VariableSubstitutionError for invalid iteration references."""
        message = (
            f"Invalid iteration reference '{iteration_ref}' in '{var_name}'. "
            f"Use 'iteration-1' for previous iteration or a specific number like '1', '2', etc."
        )
        error_context = self._create_error_context(var_name)
        raise VariableSubstitutionError(
            message=message,
            context=error_context,
            template=template,
            missing_variables=[var_name]
        )

    def _raise_invalid_iteration_range_error(self, var_name: str, iteration_ref: str, template: str = "") -> None:
        """Raise a VariableSubstitutionError for invalid iteration range."""
        message = (
            f"Invalid iteration reference '{iteration_ref}' in '{var_name}'. "
            f"Iteration numbers must be >= 1."
        )
        error_context = self._create_error_context(var_name)
        raise VariableSubstitutionError(
            message=message,
            context=error_context,
            template=template,
            missing_variables=[var_name]
        )

    def _raise_step_output_access_error(self, step_id: str, target_iteration: int, error_details: str, template: str = "") -> None:
        """Raise a VariableSubstitutionError for step output access failures."""
        message = f"Failed to access step output '{step_id}' from iteration {target_iteration}: {error_details}"
        error_context = self._create_error_context()
        error_context.step_id = step_id
        error_context.current_iteration = target_iteration
        raise VariableSubstitutionError(
            message=message,
            context=error_context,
            template=template,
            missing_variables=[f"{step_id}.output"]
        )

    # ============================================================================
    # PHASE 4: ENHANCED LOGGING INTEGRATION METHODS
    # ============================================================================

    def _log_variable_resolution_success(self, template: str, context: Dict[str, Any], resolved_vars: list) -> None:
        """Log successful variable resolution with comprehensive context (Phase 4)."""
        # Generate variable origins information
        variable_origins = self._analyze_variable_origins(context, resolved_vars)

        # Log with context (includes before/after values)
        self._enhanced_logging_service.log_variable_resolution_with_context(
            template, context, []  # empty missing_vars for success
        )

        # Log variable origins
        self._enhanced_logging_service.log_variable_origins(
            template, context, variable_origins
        )

    def _log_variable_resolution_failure(self, template: str, context: Dict[str, Any], missing_vars: list) -> None:
        """Log failed variable resolution with comprehensive context (Phase 4)."""
        # Generate variable origins for available variables
        available_vars = [var for var in context.keys()]
        variable_origins = self._analyze_variable_origins(context, available_vars)

        # Log with context (includes before/after values showing failure)
        self._enhanced_logging_service.log_variable_resolution_with_context(
            template, context, missing_vars
        )

        # Log variable origins for debugging
        self._enhanced_logging_service.log_variable_origins(
            template, context, variable_origins
        )

    def _log_execution_context_variable_resolution(
        self, template: str, context: Dict[str, Any], execution_context: "WorkflowExecutionContext",
        resolved_vars: list, cross_iteration_accesses: list
    ) -> None:
        """Log execution context variable resolution with scope tracking (Phase 4)."""
        # Analyze variable scope
        variable_scope_info = self._analyze_variable_scope(context, resolved_vars, execution_context)

        # Log scope tracking
        self._enhanced_logging_service.log_variable_scope_tracking(
            template, context, variable_scope_info
        )

        # Log cross-iteration access patterns
        for access_pattern in cross_iteration_accesses:
            self._enhanced_logging_service.log_cross_iteration_access_pattern(
                template, access_pattern
            )

        # Log with context
        self._enhanced_logging_service.log_variable_resolution_with_context(
            template, context, []  # empty missing_vars for success
        )

    def _log_execution_context_variable_failure(
        self, template: str, context: Dict[str, Any], execution_context: "WorkflowExecutionContext",
        missing_vars: list
    ) -> None:
        """Log execution context variable resolution failure (Phase 4)."""
        # Analyze variable scope for available variables
        available_vars = [var for var in context.keys()]
        variable_scope_info = self._analyze_variable_scope(context, available_vars, execution_context)

        # Log scope tracking
        self._enhanced_logging_service.log_variable_scope_tracking(
            template, context, variable_scope_info
        )

        # Log with context showing failure
        self._enhanced_logging_service.log_variable_resolution_with_context(
            template, context, missing_vars
        )

    def _analyze_variable_origins(self, context: Dict[str, Any], variables: list) -> Dict[str, Any]:
        """Analyze the origins of variables for logging transparency (Phase 4)."""
        origins = {}

        for var_name in variables:
            if var_name in context:
                # Determine origin based on variable name patterns
                if self.step_output_pattern.match(var_name):
                    origins[var_name] = {
                        "origin": "step_output",
                        "source": var_name.split('.')[0],
                        "type": "step_execution_result"
                    }
                elif var_name.startswith("workflow_"):
                    origins[var_name] = {
                        "origin": "workflow_input",
                        "source": "CLI parameter or YAML definition",
                        "type": "workflow_configuration"
                    }
                else:
                    origins[var_name] = {
                        "origin": "context_variable",
                        "source": "execution_context",
                        "type": "runtime_variable"
                    }

        return origins

    def _analyze_variable_scope(self, context: Dict[str, Any], variables: list,
                               execution_context: "WorkflowExecutionContext") -> Dict[str, Any]:
        """Analyze variable scope across step, iteration, and workflow levels (Phase 4)."""
        scope_info = {
            "step_level_vars": [],
            "iteration_level_vars": [],
            "workflow_level_vars": [],
            "step_outputs": [],
            "cross_iteration_vars": []
        }

        for var_name in variables:
            if self.step_output_pattern.match(var_name):
                scope_info["step_outputs"].append(var_name)
            elif self.iteration_pattern.match(var_name):
                scope_info["cross_iteration_vars"].append(var_name)
            elif "iteration" in var_name.lower():
                scope_info["iteration_level_vars"].append(var_name)
            elif "workflow" in var_name.lower():
                scope_info["workflow_level_vars"].append(var_name)
            else:
                scope_info["step_level_vars"].append(var_name)

        return scope_info

    def _analyze_cross_iteration_access(self, var_name: str, execution_context: "WorkflowExecutionContext") -> Dict[str, Any]:
        """Analyze cross-iteration variable access patterns (Phase 4)."""
        iteration_match = self.iteration_pattern.match(var_name)
        if iteration_match:
            step_id = iteration_match.group(1)
            iteration_ref = iteration_match.group(2)

            return {
                "variable_name": var_name,
                "source_step": step_id,
                "source_iteration": self._parse_iteration_reference(iteration_ref, execution_context),
                "current_iteration": execution_context.current_iteration,
                "access_type": "cross_iteration_step_output",
                "resolved_successfully": True
            }

        return {}

    def _parse_iteration_reference(self, iteration_ref: str, execution_context: "WorkflowExecutionContext") -> int:
        """Parse iteration reference for cross-iteration access analysis."""
        if iteration_ref == "iteration-1":
            return execution_context.current_iteration - 1
        else:
            try:
                return int(iteration_ref)
            except ValueError:
                return -1  # Invalid reference

    # Placeholder methods for future enhancements
    def substitute_recursive(self, template: str, context: Dict[str, Any]) -> str:
        """
        Future enhancement: Recursive variable substitution for nested references.
        """
        raise NotImplementedError("Recursive variable substitution not yet implemented")

    def substitute_with_transformations(self, template: str, context: Dict[str, Any]) -> str:
        """
        Future enhancement: Variable substitution with transformations/formatting.
        """
        raise NotImplementedError("Variable transformations not yet implemented")
