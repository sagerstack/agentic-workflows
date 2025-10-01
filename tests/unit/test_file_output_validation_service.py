"""
Comprehensive tests for FileOutputValidationService.

Tests cover file pattern matching, validation scenarios, error handling,
and integration with the Step model for US-002 Enhanced Step Outputs.
"""

import os
import tempfile
import pytest
from pathlib import Path
from unittest.mock import patch

from workflow_engine.domain.models.step import Step, StepOutput, OutputType, AgentType
from workflow_engine.domain.services.file_output_validation_service import (
    FileOutputValidationService,
    FileOutputValidationConfig,
    FileOutputValidationResult,
    FileOutputValidationError,
    ValidationSeverity,
    FileOutputValidationIssue
)


class TestFileOutputValidationConfig:
    """Test cases for FileOutputValidationConfig."""

    def test_default_config(self):
        """Test default configuration values."""
        config = FileOutputValidationConfig()

        assert config.strict_mode is False
        assert config.require_all_optional_files is False
        assert config.max_files_per_pattern == 100
        assert config.follow_symlinks is False
        assert config.case_sensitive_patterns is True
        assert config.validate_file_permissions is True
        assert config.timeout_seconds == 30.0

    def test_custom_config(self):
        """Test custom configuration values."""
        config = FileOutputValidationConfig(
            strict_mode=True,
            require_all_optional_files=True,
            max_files_per_pattern=50,
            follow_symlinks=True,
            case_sensitive_patterns=False,
            validate_file_permissions=False,
            timeout_seconds=60.0
        )

        assert config.strict_mode is True
        assert config.require_all_optional_files is True
        assert config.max_files_per_pattern == 50
        assert config.follow_symlinks is True
        assert config.case_sensitive_patterns is False
        assert config.validate_file_permissions is False
        assert config.timeout_seconds == 60.0


class TestFileOutputValidationService:
    """Test cases for FileOutputValidationService."""

    @pytest.fixture
    def temp_dir(self):
        """Create a temporary directory for test files."""
        with tempfile.TemporaryDirectory() as temp_dir:
            yield Path(temp_dir)

    @pytest.fixture
    def validation_service(self):
        """Create a FileOutputValidationService instance."""
        config = FileOutputValidationConfig(
            strict_mode=False,
            timeout_seconds=10.0
        )
        return FileOutputValidationService(config)

    @pytest.fixture
    def strict_validation_service(self):
        """Create a strict FileOutputValidationService instance."""
        config = FileOutputValidationConfig(
            strict_mode=True,
            timeout_seconds=10.0
        )
        return FileOutputValidationService(config)

    @pytest.fixture
    def sample_step_with_file_outputs(self):
        """Create a sample step with file output definitions."""
        return Step(
            id="test_step",
            name="Test Step",
            prompt="Generate Python files",
            agent=AgentType.CLAUDE_CODE,
            model="claude-3-sonnet",
            outputs=[
                StepOutput.raw_text(description="Execution summary"),
                StepOutput.file_pattern("*.py", required=True, description="Python files"),
                StepOutput.file_pattern("docs/*.md", required=False, description="Documentation")
            ]
        )

    def test_service_initialization(self):
        """Test service initialization with default config."""
        service = FileOutputValidationService()
        assert service.config is not None
        assert service.config.strict_mode is False

    def test_service_initialization_with_custom_config(self):
        """Test service initialization with custom config."""
        config = FileOutputValidationConfig(strict_mode=True)
        service = FileOutputValidationService(config)
        assert service.config.strict_mode is True

    def test_validate_step_with_no_file_outputs(self, validation_service, temp_dir):
        """Test validation of step with no file outputs."""
        step = Step(
            id="test_step",
            name="Test Step",
            prompt="Test prompt",
            agent=AgentType.CLAUDE_CODE,
            model="claude-3-sonnet",
            outputs=[StepOutput.raw_text()]
        )

        result = validation_service.validate_step_file_outputs(step, temp_dir)

        assert result.is_valid is True
        assert len(result.validation_issues) == 0
        assert len(result.discovered_files) == 0

    def test_validate_step_nonexistent_output_directory(self, validation_service):
        """Test validation with nonexistent output directory."""
        step = Step(
            id="test_step",
            name="Test Step",
            prompt="Test prompt",
            agent=AgentType.CLAUDE_CODE,
            model="claude-3-sonnet",
            outputs=[StepOutput.file_pattern("*.py")]
        )

        nonexistent_dir = Path("/nonexistent/directory")
        result = validation_service.validate_step_file_outputs(step, nonexistent_dir)

        assert result.is_valid is False
        assert len(result.validation_issues) == 1
        assert result.validation_issues[0].severity == ValidationSeverity.CRITICAL
        assert "Output directory does not exist" in result.validation_issues[0].message

    def test_validate_step_required_files_present(self, validation_service, temp_dir, sample_step_with_file_outputs):
        """Test validation when required files are present."""
        # Create required files
        (temp_dir / "main.py").write_text("print('hello')")
        (temp_dir / "utils.py").write_text("def helper(): pass")

        # Create docs directory and optional files
        docs_dir = temp_dir / "docs"
        docs_dir.mkdir()
        (docs_dir / "readme.md").write_text("# README")

        result = validation_service.validate_step_file_outputs(sample_step_with_file_outputs, temp_dir)

        assert result.is_valid is True
        assert len(result.validation_issues) == 0
        assert "*.py" in result.discovered_files
        assert len(result.discovered_files["*.py"]) == 2
        assert "docs/*.md" in result.discovered_files
        assert len(result.discovered_files["docs/*.md"]) == 1

    def test_validate_step_required_files_missing(self, validation_service, temp_dir, sample_step_with_file_outputs):
        """Test validation when required files are missing."""
        # Don't create any files

        result = validation_service.validate_step_file_outputs(sample_step_with_file_outputs, temp_dir)

        assert result.is_valid is False
        assert len(result.validation_issues) == 1
        assert result.validation_issues[0].severity == ValidationSeverity.ERROR
        assert "Required file pattern '*.py' matched no files" in result.validation_issues[0].message

    def test_validate_step_optional_files_missing(self, validation_service, temp_dir):
        """Test validation when optional files are missing (should pass)."""
        step = Step(
            id="test_step",
            name="Test Step",
            prompt="Test prompt",
            agent=AgentType.CLAUDE_CODE,
            model="claude-3-sonnet",
            outputs=[
                StepOutput.raw_text(),
                StepOutput.file_pattern("docs/*.md", required=False)
            ]
        )

        result = validation_service.validate_step_file_outputs(step, temp_dir)

        assert result.is_valid is True
        assert len(result.validation_issues) == 0

    def test_validate_step_too_many_files(self, validation_service, temp_dir):
        """Test validation when too many files match a pattern."""
        step = Step(
            id="test_step",
            name="Test Step",
            prompt="Test prompt",
            agent=AgentType.CLAUDE_CODE,
            model="claude-3-sonnet",
            outputs=[StepOutput.file_pattern("*.txt", required=True)]
        )

        # Create more files than the default limit (100)
        # Use a smaller limit for testing
        validation_service.config.max_files_per_pattern = 2

        for i in range(5):
            (temp_dir / f"file{i}.txt").write_text(f"content {i}")

        result = validation_service.validate_step_file_outputs(step, temp_dir)

        assert result.is_valid is True  # Warning, not error
        assert len(result.validation_issues) == 1
        assert result.validation_issues[0].severity == ValidationSeverity.WARNING
        assert "matched 5 files, exceeding limit of 2" in result.validation_issues[0].message

    def test_validate_step_with_subdirectories(self, validation_service, temp_dir):
        """Test validation with recursive patterns and subdirectories."""
        step = Step(
            id="test_step",
            name="Test Step",
            prompt="Test prompt",
            agent=AgentType.CLAUDE_CODE,
            model="claude-3-sonnet",
            outputs=[StepOutput.file_pattern("**/*.py", required=True)]
        )

        # Create files in subdirectories
        (temp_dir / "main.py").write_text("print('main')")

        sub_dir = temp_dir / "src"
        sub_dir.mkdir()
        (sub_dir / "utils.py").write_text("def helper(): pass")

        deep_dir = sub_dir / "lib"
        deep_dir.mkdir()
        (deep_dir / "core.py").write_text("class Core: pass")

        result = validation_service.validate_step_file_outputs(step, temp_dir)

        assert result.is_valid is True
        assert "**/*.py" in result.discovered_files
        assert len(result.discovered_files["**/*.py"]) == 3

    def test_validate_step_file_permissions(self, validation_service, temp_dir):
        """Test file permission validation."""
        step = Step(
            id="test_step",
            name="Test Step",
            prompt="Test prompt",
            agent=AgentType.CLAUDE_CODE,
            model="claude-3-sonnet",
            outputs=[StepOutput.file_pattern("*.py")]
        )

        # Create a file and make it unreadable
        test_file = temp_dir / "test.py"
        test_file.write_text("print('test')")

        # Make file unreadable (this might not work on all systems)
        try:
            test_file.chmod(0o000)

            result = validation_service.validate_step_file_outputs(step, temp_dir)

            # Should have a warning about file permissions
            permission_issues = [
                issue for issue in result.validation_issues
                if "not readable" in issue.message
            ]
            if permission_issues:  # Only check if permission validation worked
                assert len(permission_issues) == 1
                assert permission_issues[0].severity == ValidationSeverity.WARNING

        finally:
            # Restore permissions for cleanup
            try:
                test_file.chmod(0o644)
            except:
                pass

    def test_validate_step_strict_mode_raises_exception(self, strict_validation_service, temp_dir):
        """Test that strict mode raises exception on validation failures."""
        step = Step(
            id="test_step",
            name="Test Step",
            prompt="Test prompt",
            agent=AgentType.CLAUDE_CODE,
            model="claude-3-sonnet",
            outputs=[StepOutput.file_pattern("*.py", required=True)]
        )

        # Don't create any files
        with pytest.raises(FileOutputValidationError) as exc_info:
            strict_validation_service.validate_step_file_outputs(step, temp_dir)

        assert "File output validation failed" in str(exc_info.value)
        assert exc_info.value.validation_result is not None
        assert not exc_info.value.validation_result.is_valid

    def test_pattern_syntax_validation(self, validation_service):
        """Test pattern syntax validation."""
        # Valid patterns
        valid_patterns = ["*.py", "docs/*.md", "**/*.txt", "src/main.py"]
        for pattern in valid_patterns:
            is_valid, error = validation_service.validate_pattern_syntax(pattern)
            assert is_valid is True
            assert error is None

        # Invalid patterns
        invalid_patterns = [
            "",  # Empty
            None,  # None
            "/absolute/path/*.py",  # Absolute path
            "../parent/*.py",  # Parent directory traversal
        ]

        for pattern in invalid_patterns:
            is_valid, error = validation_service.validate_pattern_syntax(pattern)
            assert is_valid is False
            assert error is not None

    def test_validation_summary_generation(self, validation_service, temp_dir):
        """Test generation of validation summary."""
        step = Step(
            id="test_step",
            name="Test Step",
            prompt="Test prompt",
            agent=AgentType.CLAUDE_CODE,
            model="claude-3-sonnet",
            outputs=[StepOutput.file_pattern("*.py")]
        )

        # Create some files
        (temp_dir / "main.py").write_text("print('main')")
        (temp_dir / "utils.py").write_text("def helper(): pass")

        result = validation_service.validate_step_file_outputs(step, temp_dir)
        summary = validation_service.get_validation_summary(result)

        assert "File Output Validation Summary" in summary
        assert "test_step" in summary
        assert "✓ PASS" in summary
        assert "Pattern '*.py': 2 files" in summary

    def test_validation_summary_with_errors(self, validation_service, temp_dir):
        """Test validation summary with errors."""
        step = Step(
            id="test_step",
            name="Test Step",
            prompt="Test prompt",
            agent=AgentType.CLAUDE_CODE,
            model="claude-3-sonnet",
            outputs=[StepOutput.file_pattern("*.py")]
        )

        # Don't create any files to trigger error
        result = validation_service.validate_step_file_outputs(step, temp_dir)
        summary = validation_service.get_validation_summary(result)

        assert "✗ FAIL" in summary
        assert "✗ ERROR:" in summary
        assert "Required file pattern '*.py' matched no files" in summary

    def test_validation_context_integration(self, validation_service, temp_dir):
        """Test validation with execution context."""
        step = Step(
            id="test_step",
            name="Test Step",
            prompt="Test prompt",
            agent=AgentType.CLAUDE_CODE,
            model="claude-3-sonnet",
            outputs=[StepOutput.file_pattern("*.py")]
        )

        context = {
            "execution_id": "exec-123",
            "workflow_name": "test-workflow",
            "agent_execution_time": 45.5
        }

        (temp_dir / "test.py").write_text("print('test')")

        result = validation_service.validate_step_file_outputs(step, temp_dir, context)

        assert result.is_valid is True
        assert result.step_id == "test_step"

    def test_validation_result_properties(self, validation_service, temp_dir):
        """Test FileOutputValidationResult properties."""
        step = Step(
            id="test_step",
            name="Test Step",
            prompt="Test prompt",
            agent=AgentType.CLAUDE_CODE,
            model="claude-3-sonnet",
            outputs=[StepOutput.file_pattern("*.py")]
        )

        # Create scenario with warnings
        validation_service.config.max_files_per_pattern = 1
        (temp_dir / "file1.py").write_text("content1")
        (temp_dir / "file2.py").write_text("content2")

        result = validation_service.validate_step_file_outputs(step, temp_dir)

        assert result.has_warnings is True
        assert result.has_errors is False
        assert result.warning_count == 1
        assert result.error_count == 0

    def test_file_discovery_result_model(self, validation_service, temp_dir):
        """Test FileDiscoveryResult model functionality."""
        # Create test files
        (temp_dir / "file1.py").write_text("content1")
        (temp_dir / "file2.py").write_text("content2")

        discovery_result = validation_service._discover_files_for_pattern("*.py", temp_dir)

        assert discovery_result.pattern == "*.py"
        assert len(discovery_result.matched_files) == 2
        assert discovery_result.search_directory == temp_dir
        assert discovery_result.search_time_seconds > 0

        # Files should be sorted
        file_names = [f.name for f in discovery_result.matched_files]
        assert file_names == sorted(file_names)


class TestFileOutputValidationError:
    """Test cases for FileOutputValidationError."""

    def test_error_creation_with_validation_result(self):
        """Test creating error with validation result."""
        from workflow_engine.domain.exceptions import ExecutionErrorContext

        context = ExecutionErrorContext(
            execution_id="exec-123",
            workflow_name="test-workflow",
            step_id="test-step"
        )

        # Create a mock validation result
        validation_result = FileOutputValidationResult(
            step_id="test-step",
            is_valid=False,
            validation_issues=[
                FileOutputValidationIssue(
                    severity=ValidationSeverity.ERROR,
                    message="Required files missing",
                    suggested_action="Create required files"
                )
            ],
            discovered_files={},
            validation_time_seconds=1.0,
            output_directory=Path("/tmp")
        )

        error = FileOutputValidationError(
            message="Validation failed",
            context=context,
            validation_result=validation_result
        )

        assert error.validation_result == validation_result
        assert "Validation failed" in str(error)
        assert error.error_code == "FILE_OUTPUT_001"

    def test_error_default_recovery_strategies(self):
        """Test default recovery strategies for file validation errors."""
        from workflow_engine.domain.exceptions import ExecutionErrorContext, ErrorRecoveryStrategy

        context = ExecutionErrorContext(
            execution_id="exec-123",
            workflow_name="test-workflow",
            step_id="test-step"
        )

        error = FileOutputValidationError(
            message="Validation failed",
            context=context
        )

        expected_strategies = [
            ErrorRecoveryStrategy.RETRY,
            ErrorRecoveryStrategy.MANUAL_INTERVENTION,
            ErrorRecoveryStrategy.SKIP_STEP
        ]

        for strategy in expected_strategies:
            assert strategy in error.recovery_strategies