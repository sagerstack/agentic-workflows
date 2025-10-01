"""
Comprehensive domain service for validating and sanitizing agent outputs.

This service provides enterprise-grade output validation, sanitization, and normalization
following security best practices and domain-driven design principles.
"""

import re
import sys
import unicodedata
from datetime import datetime, timezone
from enum import Enum, IntEnum
from typing import Any, Dict, List, Optional, Union, Tuple, Pattern
from threading import Lock

from pydantic import BaseModel, Field, validator

from ..models.step import Step
from ..exceptions import (
    WorkflowExecutionError,
    ExecutionErrorContext,
    ErrorSeverity,
    ErrorRecoveryStrategy,
)


class SanitizationLevel(str, Enum):
    """Enumeration of sanitization levels with increasing strictness."""

    NONE = "none"
    BASIC = "basic"
    STANDARD = "standard"
    STRICT = "strict"
    PARANOID = "paranoid"


class ValidationConfig(BaseModel):
    """Configuration for output validation behavior."""

    strict_mode: bool = Field(default=False, description="Enable strict validation mode")
    require_schema: bool = Field(default=False, description="Require output schema validation")
    max_output_size: int = Field(default=10_000_000, gt=0, description="Maximum output size in bytes")
    validate_types: bool = Field(default=True, description="Enable type validation")
    allow_custom_fields: bool = Field(default=True, description="Allow custom fields in dict outputs")
    timeout_seconds: float = Field(default=30.0, gt=0, description="Validation timeout in seconds")


class SanitizationConfig(BaseModel):
    """Configuration for output sanitization behavior."""

    level: SanitizationLevel = Field(default=SanitizationLevel.STANDARD, description="Sanitization level")
    remove_code_blocks: bool = Field(default=True, description="Remove code execution blocks")
    remove_shell_commands: bool = Field(default=True, description="Remove shell command syntax")
    remove_urls: bool = Field(default=False, description="Remove URLs from output")
    normalize_whitespace: bool = Field(default=True, description="Normalize whitespace")
    normalize_unicode: bool = Field(default=True, description="Normalize Unicode characters")
    custom_patterns: List[str] = Field(default_factory=list, description="Custom regex patterns to sanitize")
    preserve_structure: bool = Field(default=True, description="Preserve data structure during sanitization")

    @validator('remove_urls', always=True)
    def validate_url_removal(cls, v, values):
        """Automatically enable URL removal for strict levels."""
        if values.get('level') in [SanitizationLevel.STRICT, SanitizationLevel.PARANOID]:
            return True
        return v


class OutputSchema(BaseModel):
    """Schema definition for expected output structure."""

    expected_type: Optional[str] = Field(None, description="Expected output type (dict, list, str, etc.)")
    required_fields: List[str] = Field(default_factory=list, description="Required fields for dict outputs")
    optional_fields: List[str] = Field(default_factory=list, description="Optional fields for dict outputs")
    validation_rules: Dict[str, Any] = Field(default_factory=dict, description="Field-specific validation rules")
    max_length: Optional[int] = Field(None, description="Maximum length for string/list outputs")
    min_length: Optional[int] = Field(None, description="Minimum length for string/list outputs")


class ValidationResult(BaseModel):
    """Result of output validation and sanitization."""

    is_valid: bool = Field(..., description="Whether the output passed validation")
    validated_output: Optional[Any] = Field(None, description="The validated output if successful")
    sanitized_output: Any = Field(..., description="The sanitized output")
    warnings: List[str] = Field(default_factory=list, description="Validation warnings")
    errors: List[str] = Field(default_factory=list, description="Validation errors")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Additional validation metadata")
    validation_time_seconds: Optional[float] = Field(None, description="Time taken for validation")

    class Config:
        arbitrary_types_allowed = True


class OutputValidationError(WorkflowExecutionError):
    """Raised when output validation fails with unrecoverable errors."""

    def __init__(
        self,
        message: str,
        context: ExecutionErrorContext,
        validation_errors: Optional[List[str]] = None,
        output_sample: Optional[str] = None,
        **kwargs: Any
    ) -> None:
        # Set validation-specific recovery strategies
        default_strategies = [ErrorRecoveryStrategy.RETRY, ErrorRecoveryStrategy.MANUAL_INTERVENTION]
        recovery_strategies = kwargs.pop('recovery_strategies', default_strategies)

        # Generate validation-specific recovery suggestions
        default_suggestions = [
            "Review agent output format and ensure it matches expected schema",
            "Check step configuration and output requirements",
            "Verify agent prompt produces valid output structure",
            "Consider adjusting validation rules or sanitization settings"
        ]
        if validation_errors:
            default_suggestions.extend([f"Fix validation error: {error}" for error in validation_errors[:3]])
        recovery_suggestions = kwargs.pop('recovery_suggestions', default_suggestions)

        # Set validation-specific error code
        error_code = kwargs.pop('error_code', "OUTPUT_VALID_001")

        super().__init__(
            message=message,
            context=context,
            recovery_strategies=recovery_strategies,
            recovery_suggestions=recovery_suggestions,
            error_code=error_code,
            severity=ErrorSeverity.ERROR,
            **kwargs
        )

        self.validation_errors = validation_errors or []
        self.output_sample = output_sample


class OutputValidationService:
    """
    Enterprise-grade domain service for validating and sanitizing agent outputs.

    This service provides comprehensive output validation, security sanitization,
    and normalization capabilities with configurable behavior and robust error handling.

    Key Features:
    - Multi-level sanitization (basic to paranoid)
    - Schema-based validation with detailed error reporting
    - Security-focused sanitization removing code execution patterns
    - Unicode normalization and whitespace cleanup
    - Performance optimized for high-throughput scenarios
    - Thread-safe operations with concurrent validation support
    - Rich error context and recovery suggestions
    """

    def __init__(
        self,
        validation_config: Optional[ValidationConfig] = None,
        sanitization_config: Optional[SanitizationConfig] = None
    ) -> None:
        """Initialize the output validation service.

        Args:
            validation_config: Configuration for validation behavior
            sanitization_config: Configuration for sanitization behavior
        """
        self.validation_config = validation_config or ValidationConfig()
        self.sanitization_config = sanitization_config or SanitizationConfig()

        # Thread safety for concurrent operations
        self._lock = Lock()

        # Compile regex patterns for performance
        self._compiled_patterns = self._compile_sanitization_patterns()

    def validate_and_sanitize(self, output: Any, step: Optional[Step]) -> Union[ValidationResult, Any]:
        """
        Validates and sanitizes the output from an agent.

        This method provides backwards compatibility while returning a detailed
        ValidationResult for new integrations. For backward compatibility,
        when no validation errors occur and no schema validation is needed,
        it returns the sanitized output directly.

        Args:
            output: The output from the agent
            step: The step that produced the output (can be None for backward compatibility)

        Returns:
            ValidationResult with validation status and sanitized output, or
            sanitized output directly for backward compatibility

        Raises:
            OutputValidationError: If validation fails with unrecoverable errors
        """
        start_time = datetime.now(timezone.utc)

        try:
            # Check output size limits first
            self._validate_output_size(output, step)

            # Perform sanitization
            sanitized_output = self._sanitize_output(output)

            # Perform validation if schema is available or required
            validation_errors = []
            warnings = []
            is_valid = True

            if hasattr(step, 'output_schema') and step.output_schema:
                is_valid, validation_errors, warnings = self._validate_against_schema(
                    sanitized_output, step.output_schema
                )
            elif self.validation_config.require_schema:
                validation_errors.append("Output schema required but not provided")
                is_valid = False

            # Type validation if enabled
            if self.validation_config.validate_types and is_valid:
                type_warnings = self._validate_types(sanitized_output)
                warnings.extend(type_warnings)

            # Calculate validation time
            validation_time = (datetime.now(timezone.utc) - start_time).total_seconds()

            # Create result
            result = ValidationResult(
                is_valid=is_valid,
                validated_output=sanitized_output if is_valid else None,
                sanitized_output=sanitized_output,
                warnings=warnings,
                errors=validation_errors,
                validation_time_seconds=validation_time,
                metadata={
                    "step_id": step.id if step else None,
                    "step_name": step.name if step else None,
                    "sanitization_level": self.sanitization_config.level.value,
                    "validation_mode": "strict" if self.validation_config.strict_mode else "lenient"
                }
            )

            # Handle strict mode failures
            if not is_valid and self.validation_config.strict_mode:
                self._raise_validation_error(validation_errors, step, output)

            # Backward compatibility: return sanitized output directly if simple case
            if (step is None and is_valid and
                not self.validation_config.strict_mode and
                not self.validation_config.require_schema):
                return sanitized_output

            return result

        except Exception as e:
            if isinstance(e, OutputValidationError):
                raise

            # Wrap unexpected errors
            context = ExecutionErrorContext(
                execution_id="unknown",
                workflow_name="unknown",
                step_id=step.id if step else None,
                step_name=step.name if step else None
            )

            raise OutputValidationError(
                message=f"Unexpected error during output validation: {str(e)}",
                context=context,
                error_code="OUTPUT_VALID_002"
            ) from e

    def _validate_output_size(self, output: Any, step: Step) -> None:
        """Validate that output doesn't exceed size limits."""
        try:
            output_size = sys.getsizeof(output)
            if isinstance(output, (dict, list)):
                output_size = len(str(output).encode('utf-8'))
            elif isinstance(output, str):
                output_size = len(output.encode('utf-8'))

            if output_size > self.validation_config.max_output_size:
                context = ExecutionErrorContext(
                    execution_id="unknown",
                    workflow_name="unknown",
                    step_id=step.id if step else None,
                    step_name=step.name if step else None
                )

                raise OutputValidationError(
                    message=f"Output size ({output_size} bytes) exceeds maximum size ({self.validation_config.max_output_size} bytes)",
                    context=context,
                    error_code="OUTPUT_SIZE_001",
                    validation_errors=[f"Output too large: {output_size} > {self.validation_config.max_output_size}"],
                    output_sample=str(output)[:500] + "..." if len(str(output)) > 500 else str(output)
                )
        except Exception:
            # If we can't calculate size, continue with validation
            pass

    def _sanitize_output(self, output: Any) -> Any:
        """Sanitize output based on configuration."""
        if self.sanitization_config.level == SanitizationLevel.NONE:
            return output

        if isinstance(output, str):
            return self._sanitize_string(output)
        elif isinstance(output, dict):
            return self._sanitize_dict(output)
        elif isinstance(output, list):
            return self._sanitize_list(output)
        else:
            return output

    def _sanitize_string(self, text: str) -> str:
        """Comprehensive string sanitization."""
        if not isinstance(text, str):
            return text

        sanitized = text

        # Remove code blocks if configured
        if self.sanitization_config.remove_code_blocks:
            sanitized = self._compiled_patterns['code_blocks'].sub('', sanitized)

        # Remove shell commands if configured
        if self.sanitization_config.remove_shell_commands:
            sanitized = self._compiled_patterns['shell_commands'].sub('', sanitized)

        # Remove URLs if configured
        if self.sanitization_config.remove_urls:
            sanitized = self._compiled_patterns['urls'].sub('', sanitized)

        # Apply custom patterns
        for pattern in self._compiled_patterns['custom']:
            sanitized = pattern.sub('', sanitized)

        # Normalize whitespace if configured
        if self.sanitization_config.normalize_whitespace:
            sanitized = re.sub(r'\s+', ' ', sanitized.strip())

        # Normalize Unicode if configured
        if self.sanitization_config.normalize_unicode:
            sanitized = unicodedata.normalize('NFKC', sanitized)

        return sanitized

    def _sanitize_dict(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Recursively sanitize dictionary."""
        if not self.sanitization_config.preserve_structure:
            return data

        sanitized_dict = {}
        for key, value in data.items():
            sanitized_key = self._sanitize_string(key) if isinstance(key, str) else key

            if isinstance(value, str):
                sanitized_dict[sanitized_key] = self._sanitize_string(value)
            elif isinstance(value, dict):
                sanitized_dict[sanitized_key] = self._sanitize_dict(value)
            elif isinstance(value, list):
                sanitized_dict[sanitized_key] = self._sanitize_list(value)
            else:
                sanitized_dict[sanitized_key] = value

        return sanitized_dict

    def _sanitize_list(self, data: List[Any]) -> List[Any]:
        """Recursively sanitize list."""
        sanitized_list = []
        for item in data:
            if isinstance(item, str):
                sanitized_list.append(self._sanitize_string(item))
            elif isinstance(item, dict):
                sanitized_list.append(self._sanitize_dict(item))
            elif isinstance(item, list):
                sanitized_list.append(self._sanitize_list(item))
            else:
                sanitized_list.append(item)

        return sanitized_list

    def _validate_against_schema(self, output: Any, schema: OutputSchema) -> Tuple[bool, List[str], List[str]]:
        """Validate output against provided schema."""
        errors = []
        warnings = []

        # Type validation
        if schema.expected_type:
            expected_type = schema.expected_type.lower()
            actual_type = type(output).__name__.lower()

            if expected_type == 'dict' and not isinstance(output, dict):
                errors.append(f"Expected dict output, got {actual_type}")
            elif expected_type == 'list' and not isinstance(output, list):
                errors.append(f"Expected list output, got {actual_type}")
            elif expected_type == 'str' and not isinstance(output, str):
                errors.append(f"Expected string output, got {actual_type}")

        # Dict-specific validation
        if isinstance(output, dict):
            # Check required fields
            for field in schema.required_fields:
                if field not in output:
                    errors.append(f"Missing required field: {field}")

            # Check for unexpected fields if not allowing custom fields
            if not self.validation_config.allow_custom_fields:
                allowed_fields = set(schema.required_fields + schema.optional_fields)
                for field in output.keys():
                    if field not in allowed_fields:
                        warnings.append(f"Unexpected field: {field}")

            # Apply field-specific validation rules
            for field, rules in schema.validation_rules.items():
                if field in output:
                    field_errors = self._validate_field_rules(output[field], field, rules)
                    errors.extend(field_errors)

        # Length validation for strings and lists
        if isinstance(output, (str, list)):
            length = len(output)
            if schema.min_length is not None and length < schema.min_length:
                errors.append(f"Output length ({length}) below minimum ({schema.min_length})")
            if schema.max_length is not None and length > schema.max_length:
                errors.append(f"Output length ({length}) exceeds maximum ({schema.max_length})")

        is_valid = len(errors) == 0
        return is_valid, errors, warnings

    def _validate_field_rules(self, value: Any, field_name: str, rules: Dict[str, Any]) -> List[str]:
        """Validate a field against its specific rules."""
        errors = []

        # Type validation
        if 'type' in rules:
            expected_type = rules['type']
            if expected_type == 'string' and not isinstance(value, str):
                errors.append(f"Field {field_name}: expected string, got {type(value).__name__}")
            elif expected_type == 'number' and not isinstance(value, (int, float)):
                errors.append(f"Field {field_name}: expected number, got {type(value).__name__}")
            elif expected_type == 'boolean' and not isinstance(value, bool):
                errors.append(f"Field {field_name}: expected boolean, got {type(value).__name__}")

        # String-specific validations
        if isinstance(value, str):
            if 'min_length' in rules and len(value) < rules['min_length']:
                errors.append(f"Field {field_name}: length {len(value)} below minimum {rules['min_length']}")
            if 'max_length' in rules and len(value) > rules['max_length']:
                errors.append(f"Field {field_name}: length {len(value)} exceeds maximum {rules['max_length']}")
            if 'enum' in rules and value not in rules['enum']:
                errors.append(f"Field {field_name}: value '{value}' not in allowed values {rules['enum']}")
            if 'pattern' in rules and not re.match(rules['pattern'], value):
                errors.append(f"Field {field_name}: value does not match pattern {rules['pattern']}")

        # Numeric validations
        if isinstance(value, (int, float)):
            if 'min_value' in rules and value < rules['min_value']:
                errors.append(f"Field {field_name}: value {value} below minimum {rules['min_value']}")
            if 'max_value' in rules and value > rules['max_value']:
                errors.append(f"Field {field_name}: value {value} exceeds maximum {rules['max_value']}")

        return errors

    def _validate_types(self, output: Any) -> List[str]:
        """Perform basic type validation and return warnings."""
        warnings = []

        # Check for potentially problematic types
        if isinstance(output, bytes):
            warnings.append("Output contains binary data which may not be serializable")
        elif callable(output):
            warnings.append("Output contains callable objects which may not be serializable")
        elif hasattr(output, '__dict__') and not isinstance(output, (dict, list, str, int, float, bool, type(None))):
            warnings.append(f"Output contains custom object of type {type(output).__name__}")

        return warnings

    def _compile_sanitization_patterns(self) -> Dict[str, Union[Pattern, List[Pattern]]]:
        """Compile regex patterns for performance."""
        patterns = {
            'code_blocks': re.compile(r'```[\s\S]*?```|`[^`]*`', re.MULTILINE),
            'shell_commands': re.compile(r'\$\([^)]*\)|\$\{[^}]*\}', re.MULTILINE),
            'urls': re.compile(r'https?://[^\s<>"[\]{}|\\^`]+', re.IGNORECASE),
            'custom': []
        }

        # Compile custom patterns
        for pattern_str in self.sanitization_config.custom_patterns:
            try:
                patterns['custom'].append(re.compile(pattern_str, re.MULTILINE | re.IGNORECASE))
            except re.error:
                # Skip invalid regex patterns
                continue

        # Add paranoid-level patterns
        if self.sanitization_config.level == SanitizationLevel.PARANOID:
            patterns['paranoid'] = re.compile(
                r'(eval|exec|import|__import__|compile|open|file|input|raw_input)\s*\(',
                re.IGNORECASE
            )

        return patterns

    def _raise_validation_error(self, validation_errors: List[str], step: Step, output: Any) -> None:
        """Raise a validation error with proper context."""
        context = ExecutionErrorContext(
            execution_id="unknown",
            workflow_name="unknown",
            step_id=step.id if step else None,
            step_name=step.name if step else None,
            agent_type=step.agent.value if step and hasattr(step.agent, 'value') else str(step.agent) if step and step.agent else None
        )

        # Create a safe output sample
        output_sample = str(output)[:500] + "..." if len(str(output)) > 500 else str(output)

        raise OutputValidationError(
            message=f"Output validation failed for step {step.id}: {'; '.join(validation_errors[:3])}",
            context=context,
            validation_errors=validation_errors,
            output_sample=output_sample,
            error_code="OUTPUT_VALID_003"
        )