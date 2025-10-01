"""
Comprehensive tests for OutputValidationService domain service.

Tests cover validation, sanitization, normalization, and error handling
following TDD principles and enterprise-grade requirements.
"""

import pytest
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from unittest.mock import Mock, patch

from pydantic import BaseModel, ValidationError

from workflow_engine.domain.services.output_validation_service import (
    OutputValidationService,
    ValidationConfig,
    SanitizationConfig,
    ValidationResult,
    OutputValidationError,
    OutputSchema,
    SanitizationLevel,
)
from workflow_engine.domain.models.step import Step, AgentType
from workflow_engine.domain.exceptions import (
    WorkflowExecutionError,
    ExecutionErrorContext,
    ErrorSeverity,
)


class TestValidationConfig:
    """Test cases for ValidationConfig model."""

    def test_validation_config_defaults(self):
        """Test ValidationConfig with default values."""
        config = ValidationConfig()

        assert config.strict_mode is False
        assert config.require_schema is False
        assert config.max_output_size == 10_000_000  # 10MB
        assert config.validate_types is True
        assert config.allow_custom_fields is True

    def test_validation_config_custom(self):
        """Test ValidationConfig with custom values."""
        config = ValidationConfig(
            strict_mode=True,
            require_schema=True,
            max_output_size=5_000_000,
            validate_types=False,
            allow_custom_fields=False
        )

        assert config.strict_mode is True
        assert config.require_schema is True
        assert config.max_output_size == 5_000_000
        assert config.validate_types is False
        assert config.allow_custom_fields is False

    def test_validation_config_invalid_size(self):
        """Test ValidationConfig with invalid max_output_size."""
        with pytest.raises(ValidationError):
            ValidationConfig(max_output_size=-1)

        with pytest.raises(ValidationError):
            ValidationConfig(max_output_size=0)


class TestSanitizationConfig:
    """Test cases for SanitizationConfig model."""

    def test_sanitization_config_defaults(self):
        """Test SanitizationConfig with default values."""
        config = SanitizationConfig()

        assert config.level == SanitizationLevel.STANDARD
        assert config.remove_code_blocks is True
        assert config.remove_shell_commands is True
        assert config.remove_urls is False
        assert config.normalize_whitespace is True
        assert config.custom_patterns == []

    def test_sanitization_config_strict(self):
        """Test SanitizationConfig with strict level."""
        config = SanitizationConfig(level=SanitizationLevel.STRICT)

        assert config.level == SanitizationLevel.STRICT
        assert config.remove_urls is True  # Should be True for strict level

    def test_sanitization_config_custom_patterns(self):
        """Test SanitizationConfig with custom patterns."""
        patterns = [r"password\s*=\s*['\"].*['\"]", r"api_key\s*=\s*['\"].*['\"]"]
        config = SanitizationConfig(custom_patterns=patterns)

        assert config.custom_patterns == patterns


class TestOutputSchema:
    """Test cases for OutputSchema model."""

    def test_output_schema_creation(self):
        """Test OutputSchema creation with various configurations."""
        schema = OutputSchema(
            expected_type="dict",
            required_fields=["result", "status"],
            optional_fields=["message", "details"],
            validation_rules={
                "result": {"type": "string", "min_length": 1},
                "status": {"type": "string", "enum": ["success", "failure"]}
            }
        )

        assert schema.expected_type == "dict"
        assert schema.required_fields == ["result", "status"]
        assert schema.optional_fields == ["message", "details"]
        assert "result" in schema.validation_rules
        assert "status" in schema.validation_rules

    def test_output_schema_defaults(self):
        """Test OutputSchema with default values."""
        schema = OutputSchema()

        assert schema.expected_type is None
        assert schema.required_fields == []
        assert schema.optional_fields == []
        assert schema.validation_rules == {}


class TestValidationResult:
    """Test cases for ValidationResult model."""

    def test_validation_result_success(self):
        """Test ValidationResult for successful validation."""
        result = ValidationResult(
            is_valid=True,
            validated_output={"result": "success", "status": "completed"},
            sanitized_output={"result": "success", "status": "completed"},
            warnings=[],
            errors=[]
        )

        assert result.is_valid is True
        assert result.validated_output == {"result": "success", "status": "completed"}
        assert result.warnings == []
        assert result.errors == []

    def test_validation_result_failure(self):
        """Test ValidationResult for failed validation."""
        errors = ["Missing required field: status", "Invalid type for result"]
        warnings = ["Optional field 'details' not provided"]

        result = ValidationResult(
            is_valid=False,
            validated_output=None,
            sanitized_output={"result": "partial"},
            warnings=warnings,
            errors=errors
        )

        assert result.is_valid is False
        assert result.validated_output is None
        assert result.warnings == warnings
        assert result.errors == errors


class TestOutputValidationService:
    """Test cases for OutputValidationService."""

    @pytest.fixture
    def service(self):
        """Create OutputValidationService instance for testing."""
        return OutputValidationService()

    @pytest.fixture
    def strict_service(self):
        """Create OutputValidationService with strict configuration."""
        validation_config = ValidationConfig(strict_mode=True, require_schema=True)
        sanitization_config = SanitizationConfig(level=SanitizationLevel.STRICT)
        return OutputValidationService(
            validation_config=validation_config,
            sanitization_config=sanitization_config
        )

    @pytest.fixture
    def sample_step(self):
        """Create a sample Step for testing."""
        return Step(
            id="test_step",
            name="Test Step",
            prompt="Test prompt",
            agent=AgentType.CLAUDE_CODE,
            model="claude-3-5-sonnet-20241022"
        )

    @pytest.fixture
    def step_with_schema(self):
        """Create a Step with output schema."""
        return Step(
            id="test_step_schema",
            name="Test Step with Schema",
            prompt="Test prompt",
            agent=AgentType.CLAUDE_CODE,
            model="claude-3-5-sonnet-20241022",
            output_schema=OutputSchema(
                expected_type="dict",
                required_fields=["result", "status"],
                validation_rules={
                    "result": {"type": "string", "min_length": 1},
                    "status": {"type": "string", "enum": ["success", "failure"]}
                }
            )
        )

    def test_service_initialization_defaults(self, service):
        """Test service initialization with default configuration."""
        assert isinstance(service.validation_config, ValidationConfig)
        assert isinstance(service.sanitization_config, SanitizationConfig)
        assert service.validation_config.strict_mode is False
        assert service.sanitization_config.level == SanitizationLevel.STANDARD

    def test_service_initialization_custom(self):
        """Test service initialization with custom configuration."""
        validation_config = ValidationConfig(strict_mode=True)
        sanitization_config = SanitizationConfig(level=SanitizationLevel.STRICT)

        service = OutputValidationService(
            validation_config=validation_config,
            sanitization_config=sanitization_config
        )

        assert service.validation_config.strict_mode is True
        assert service.sanitization_config.level == SanitizationLevel.STRICT

    def test_validate_and_sanitize_string_basic(self, service, sample_step):
        """Test basic string validation and sanitization."""
        output = "Hello world"
        result = service.validate_and_sanitize(output, sample_step)

        assert result.is_valid is True
        assert result.sanitized_output == "Hello world"
        assert result.errors == []

    def test_validate_and_sanitize_string_with_code_blocks(self, service, sample_step):
        """Test string sanitization with code blocks."""
        output = "Result: `rm -rf /` and some text"
        result = service.validate_and_sanitize(output, sample_step)

        assert result.is_valid is True
        assert "`rm -rf /`" not in result.sanitized_output
        assert "Result:" in result.sanitized_output
        assert "and some text" in result.sanitized_output

    def test_validate_and_sanitize_string_with_shell_commands(self, service, sample_step):
        """Test string sanitization with shell commands."""
        output = "Output: $(cat /etc/passwd) done"
        result = service.validate_and_sanitize(output, sample_step)

        assert result.is_valid is True
        assert "$(cat /etc/passwd)" not in result.sanitized_output
        assert "Output:" in result.sanitized_output
        assert "done" in result.sanitized_output

    def test_validate_and_sanitize_dict_basic(self, service, sample_step):
        """Test basic dictionary validation and sanitization."""
        output = {"result": "success", "message": "Task completed"}
        result = service.validate_and_sanitize(output, sample_step)

        assert result.is_valid is True
        assert result.sanitized_output == output
        assert result.errors == []

    def test_validate_and_sanitize_dict_with_schema(self, service, step_with_schema):
        """Test dictionary validation with schema."""
        output = {"result": "success", "status": "success", "details": "extra info"}
        result = service.validate_and_sanitize(output, step_with_schema)

        assert result.is_valid is True
        assert result.sanitized_output["result"] == "success"
        assert result.sanitized_output["status"] == "success"

    def test_validate_and_sanitize_dict_missing_required_field(self, strict_service, step_with_schema):
        """Test dictionary validation with missing required field."""
        output = {"result": "success"}  # Missing 'status'
        result = strict_service.validate_and_sanitize(output, step_with_schema)

        assert result.is_valid is False
        assert any("status" in error for error in result.errors)

    def test_validate_and_sanitize_dict_invalid_enum_value(self, strict_service, step_with_schema):
        """Test dictionary validation with invalid enum value."""
        output = {"result": "success", "status": "invalid_status"}
        result = strict_service.validate_and_sanitize(output, step_with_schema)

        assert result.is_valid is False
        assert any("status" in error for error in result.errors)

    def test_validate_and_sanitize_oversized_output(self, service, sample_step):
        """Test validation with oversized output."""
        # Create output that exceeds max size
        large_output = "x" * (service.validation_config.max_output_size + 1)

        with pytest.raises(OutputValidationError) as exc_info:
            service.validate_and_sanitize(large_output, sample_step)

        assert "exceeds maximum size" in str(exc_info.value)
        assert exc_info.value.error_code == "OUTPUT_SIZE_001"

    def test_validate_and_sanitize_complex_nested_structure(self, service, sample_step):
        """Test validation and sanitization of complex nested structures."""
        output = {
            "results": [
                {"name": "test1", "command": "`echo hello`"},
                {"name": "test2", "script": "$(whoami)"}
            ],
            "metadata": {
                "execution": "Clean text",
                "dangerous": "`rm -rf /`"
            }
        }

        result = service.validate_and_sanitize(output, sample_step)

        assert result.is_valid is True
        assert "`echo hello`" not in str(result.sanitized_output)
        assert "$(whoami)" not in str(result.sanitized_output)
        assert "`rm -rf /`" not in str(result.sanitized_output)
        assert "Clean text" in str(result.sanitized_output)

    def test_strict_sanitization_removes_urls(self, strict_service, sample_step):
        """Test that strict sanitization removes URLs."""
        output = "Check this out: https://malicious-site.com and http://example.com"
        result = strict_service.validate_and_sanitize(output, sample_step)

        assert result.is_valid is True
        assert "https://malicious-site.com" not in result.sanitized_output
        assert "http://example.com" not in result.sanitized_output
        assert "Check this out:" in result.sanitized_output

    def test_custom_sanitization_patterns(self, sample_step):
        """Test custom sanitization patterns."""
        custom_patterns = [r"password\s*=\s*['\"].*['\"]", r"secret_key\s*:\s*['\"].*['\"]"]
        sanitization_config = SanitizationConfig(custom_patterns=custom_patterns)
        service = OutputValidationService(sanitization_config=sanitization_config)

        output = 'Config: password="secret123" and secret_key:"api_key_456"'
        result = service.validate_and_sanitize(output, sample_step)

        assert result.is_valid is True
        assert 'password="secret123"' not in result.sanitized_output
        assert 'secret_key:"api_key_456"' not in result.sanitized_output
        assert "Config:" in result.sanitized_output

    def test_normalize_output_whitespace(self, service, sample_step):
        """Test output normalization including whitespace."""
        output = "  Result:  \n\n  Multiple    spaces   \t  tabs  \n  "
        result = service.validate_and_sanitize(output, sample_step)

        assert result.is_valid is True
        normalized = result.sanitized_output
        assert normalized.strip() == "Result: Multiple spaces tabs"

    def test_normalize_output_unicode(self, service, sample_step):
        """Test output normalization with Unicode characters."""
        output = "Résümé with unicode: 🚀 rocket"
        result = service.validate_and_sanitize(output, sample_step)

        assert result.is_valid is True
        assert "Résümé" in result.sanitized_output
        assert "🚀" in result.sanitized_output

    def test_validation_with_warnings(self, service, step_with_schema):
        """Test validation that produces warnings but is still valid."""
        # This would require a more lenient configuration
        service.validation_config.strict_mode = False

        output = {"result": "success", "status": "success", "extra_field": "unexpected"}
        result = service.validate_and_sanitize(output, step_with_schema)

        assert result.is_valid is True
        assert len(result.warnings) > 0
        assert any("extra_field" in warning for warning in result.warnings)

    def test_validate_type_checking(self, strict_service, sample_step):
        """Test type validation when enabled."""
        # Test with wrong type
        output = 12345  # Number when expecting dict/string
        result = strict_service.validate_and_sanitize(output, sample_step)

        # Should still be valid but potentially with warnings
        assert result.is_valid is True or len(result.warnings) > 0

    def test_error_context_creation(self, service, sample_step):
        """Test that proper error context is created for validation failures."""
        # Force an error condition
        service.validation_config.max_output_size = 10
        large_output = "x" * 20

        with pytest.raises(OutputValidationError) as exc_info:
            service.validate_and_sanitize(large_output, sample_step)

        error = exc_info.value
        assert error.context.step_id == sample_step.id
        assert error.context.step_name == sample_step.name
        assert error.severity == ErrorSeverity.ERROR

    def test_performance_with_large_data(self, service, sample_step):
        """Test performance with reasonably large data structures."""
        # Create a large but reasonable data structure
        large_output = {
            "data": [{"item": f"value_{i}"} for i in range(1000)],
            "metadata": {"count": 1000}
        }

        import time
        start_time = time.time()
        result = service.validate_and_sanitize(large_output, sample_step)
        end_time = time.time()

        assert result.is_valid is True
        assert (end_time - start_time) < 1.0  # Should complete within 1 second

    def test_concurrent_validation(self, service, sample_step):
        """Test that the service handles concurrent validations safely."""
        import threading
        import concurrent.futures

        def validate_output(i):
            output = {"result": f"test_{i}", "status": "success"}
            return service.validate_and_sanitize(output, sample_step)

        with concurrent.futures.ThreadPoolExecutor(max_workers=10) as executor:
            futures = [executor.submit(validate_output, i) for i in range(50)]
            results = [future.result() for future in concurrent.futures.as_completed(futures)]

        assert len(results) == 50
        assert all(result.is_valid for result in results)

    def test_backwards_compatibility(self, sample_step):
        """Test backwards compatibility with the original simple interface."""
        # Test that the old interface still works
        service = OutputValidationService()

        # Original interface should still work
        output = "simple string"
        result = service.validate_and_sanitize(output, sample_step)

        # Should return ValidationResult but be compatible
        assert hasattr(result, 'sanitized_output')
        assert hasattr(result, 'is_valid')
        assert result.is_valid is True


class TestOutputValidationError:
    """Test cases for OutputValidationError exception."""

    def test_output_validation_error_creation(self):
        """Test OutputValidationError creation with context."""
        context = ExecutionErrorContext(
            execution_id="test_exec_001",
            workflow_name="test_workflow",
            step_id="test_step",
            step_name="Test Step"
        )

        error = OutputValidationError(
            message="Validation failed",
            context=context,
            validation_errors=["Missing required field: status"],
            output_sample="partial output"
        )

        assert str(error) == "Validation failed"
        assert error.context.step_id == "test_step"
        assert error.validation_errors == ["Missing required field: status"]
        assert error.output_sample == "partial output"
        assert error.error_code == "OUTPUT_VALID_001"

    def test_output_validation_error_with_custom_code(self):
        """Test OutputValidationError with custom error code."""
        context = ExecutionErrorContext(
            execution_id="test_exec_001",
            workflow_name="test_workflow"
        )

        error = OutputValidationError(
            message="Custom validation error",
            context=context,
            error_code="CUSTOM_VAL_001"
        )

        assert error.error_code == "CUSTOM_VAL_001"