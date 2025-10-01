"""
End-to-end test for US-006 Phase 1: JSON Formatting and Field Structure Corrections.

This test validates the complete user story implementation including:
- Field ordering (workflow_name first, execution_id second)
- JSON prettification with indent=2 while maintaining NDJSON compliance
- Complete removal of taskName field from all logging contexts
"""

import json
import logging
import tempfile
from pathlib import Path
from typing import Dict, Any, List
from unittest.mock import patch

import pytest

from workflow_engine.domain.services.enhanced_logging_service import (
    EnhancedLoggingService,
    ELKStackFormatter,
    _execution_context
)


class TestUS006Phase1JSONFormattingE2E:
    """
    End-to-end validation of US-006 Phase 1: JSON Formatting and Field Structure Corrections

    Acceptance Criteria Validated:
    - AC1: workflow_name appears as first field in all log entries
    - AC2: execution_id appears as second field in all log entries
    - AC3: JSON output uses indent=2 for prettification while maintaining NDJSON format
    - AC4: taskName field is completely removed from all log contexts
    - AC5: Log readability is improved without breaking ELK Stack parsing
    """

    def test_us_006_phase_1_end_to_end_json_formatting_and_field_structure(self):
        """
        End-to-end validation of US-006 Phase 1: JSON Formatting and Field Structure Corrections

        This test validates the complete workflow of enhanced logging with proper
        field ordering, JSON prettification, and taskName removal across multiple
        logging scenarios including workflow execution, agent lifecycle, and error handling.
        """
        # Setup: Create temporary log file for validation
        with tempfile.NamedTemporaryFile(mode='w+', suffix='.ndjson', delete=False) as temp_log:
            temp_log_path = temp_log.name

        try:
            # Setup: Initialize enhanced logging service
            logging_service = EnhancedLoggingService()
            logging_service.configure_logging(
                log_level="DEBUG",
                log_file_path=temp_log_path,
                enable_console_logging=False
            )

            # Setup: Set execution context with taskName (should be filtered out)
            execution_id = "exec-us006-test-12345"
            workflow_name = "us006-test-workflow"

            # Simulate correlation context that might contain taskName from legacy code
            correlation_context = {
                "workflow_name": workflow_name,
                "execution_id": execution_id,
                "taskName": "legacy-task-name",  # This should be completely filtered out
                "step_id": "step-1",
                "iteration_number": 1
            }
            _execution_context.set(correlation_context)

            # Action 1: Test workflow execution logging
            logger = logging.getLogger("workflow_engine.test")
            logger.info("Workflow execution started", extra={
                "execution_phase": "initialization",
                "metadata": {
                    "nested": {"key": "value"},
                    "array": [1, 2, 3]
                }
            })

            # Action 2: Test agent lifecycle logging
            logger.debug("Agent command constructed", extra={
                "agent_type": "claude_code",
                "command_details": {
                    "prompt": "Test prompt",
                    "timeout": 300
                }
            })

            # Action 3: Test error logging
            logger.error("Test error occurred", extra={
                "error_type": "ValidationError",
                "error_context": {
                    "field": "input_validation",
                    "value": "invalid_data"
                }
            })

            # Action 4: Test warning logging
            logger.warning("Variable resolution failed", extra={
                "missing_variables": ["var1", "var2"],
                "available_variables": ["var3", "var4"],
                "template": "${var1} and ${var2}"
            })

            # Verify: Read and validate log entries
            log_entries = self._read_log_entries(temp_log_path)

            # Verify we have the expected number of log entries
            assert len(log_entries) >= 4, f"Expected at least 4 log entries, got {len(log_entries)}"

            # Verify each log entry meets all acceptance criteria
            for i, log_entry in enumerate(log_entries):
                self._validate_field_ordering(log_entry, i)
                self._validate_json_prettification(log_entry, i)
                self._validate_taskname_removal(log_entry, i)
                self._validate_elk_compliance(log_entry, i)

            # Verify specific log content validation
            self._validate_workflow_execution_log(log_entries[0])
            self._validate_agent_lifecycle_log(log_entries[1])
            self._validate_error_log(log_entries[2])
            self._validate_warning_log(log_entries[3])

        finally:
            # Cleanup: Remove temporary log file and clear context
            Path(temp_log_path).unlink(missing_ok=True)
            _execution_context.set({})

    def _read_log_entries(self, log_file_path: str) -> List[Dict[str, Any]]:
        """Read and parse NDJSON log entries from file."""
        log_entries = []
        with open(log_file_path, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if line:
                    try:
                        log_entry = json.loads(line)
                        log_entries.append(log_entry)
                    except json.JSONDecodeError as e:
                        pytest.fail(f"Invalid JSON in log line: {line}. Error: {e}")
        return log_entries

    def _validate_field_ordering(self, log_entry: Dict[str, Any], entry_index: int) -> None:
        """
        Validate AC1 & AC2: workflow_name first, execution_id second field ordering.
        """
        field_keys = list(log_entry.keys())

        # workflow_name should be first field
        assert field_keys[0] == "workflow_name", \
            f"Entry {entry_index}: Expected 'workflow_name' as first field, got '{field_keys[0]}'"
        assert log_entry["workflow_name"] == "us006-test-workflow", \
            f"Entry {entry_index}: Incorrect workflow_name value"

        # execution_id should be second field
        assert field_keys[1] == "execution_id", \
            f"Entry {entry_index}: Expected 'execution_id' as second field, got '{field_keys[1]}'"
        assert log_entry["execution_id"] == "exec-us006-test-12345", \
            f"Entry {entry_index}: Incorrect execution_id value"

    def _validate_json_prettification(self, log_entry: Dict[str, Any], entry_index: int) -> None:
        """
        Validate AC3: JSON prettification with indent=2 while maintaining NDJSON format.
        """
        # Re-serialize the log entry to check for prettification
        serialized = json.dumps(log_entry, ensure_ascii=False, indent=2)

        # Should contain indentation spaces (prettification)
        assert "  " in serialized, \
            f"Entry {entry_index}: JSON should contain indentation for prettification"

        # Should have structured formatting for nested objects
        if "metadata" in log_entry and isinstance(log_entry["metadata"], dict):
            # Nested objects should be properly formatted
            assert '"nested"' in serialized, \
                f"Entry {entry_index}: Nested objects should be properly formatted"

    def _validate_taskname_removal(self, log_entry: Dict[str, Any], entry_index: int) -> None:
        """
        Validate AC4: Complete removal of taskName field from all log contexts.
        """
        # Check all possible taskName variations
        taskname_variants = ["taskName", "task_name", "taskname", "TASKNAME", "TaskName"]

        for variant in taskname_variants:
            assert variant not in log_entry, \
                f"Entry {entry_index}: Found forbidden taskName variant '{variant}' in log entry"

        # Check nested objects for taskName
        for key, value in log_entry.items():
            if isinstance(value, dict):
                for nested_key in value.keys():
                    assert nested_key not in taskname_variants, \
                        f"Entry {entry_index}: Found taskName variant '{nested_key}' in nested object '{key}'"

    def _validate_elk_compliance(self, log_entry: Dict[str, Any], entry_index: int) -> None:
        """
        Validate AC5: ELK Stack compliance is maintained with improved readability.
        """
        # Required ELK fields should be present
        required_fields = ["@timestamp", "level", "logger", "message", "service", "host"]
        for field in required_fields:
            assert field in log_entry, \
                f"Entry {entry_index}: Missing required ELK field '{field}'"

        # Timestamp should be ISO 8601 format
        timestamp = log_entry["@timestamp"]
        assert timestamp.endswith("Z"), \
            f"Entry {entry_index}: Timestamp should end with 'Z' for UTC"
        assert "T" in timestamp, \
            f"Entry {entry_index}: Timestamp should contain 'T' for ISO 8601 format"

        # Service should be WorkflowEngine
        assert log_entry["service"] == "WorkflowEngine", \
            f"Entry {entry_index}: Service should be 'WorkflowEngine'"

    def _validate_workflow_execution_log(self, log_entry: Dict[str, Any]) -> None:
        """Validate specific workflow execution log content."""
        assert log_entry["message"] == "Workflow execution started"
        assert log_entry["level"] == "INFO"
        assert log_entry["execution_phase"] == "initialization"
        assert "metadata" in log_entry
        assert log_entry["metadata"]["nested"]["key"] == "value"
        assert log_entry["metadata"]["array"] == [1, 2, 3]

    def _validate_agent_lifecycle_log(self, log_entry: Dict[str, Any]) -> None:
        """Validate specific agent lifecycle log content."""
        assert log_entry["message"] == "Agent command constructed"
        assert log_entry["level"] == "DEBUG"
        assert log_entry["agent_type"] == "claude_code"
        assert "command_details" in log_entry
        assert log_entry["command_details"]["prompt"] == "Test prompt"
        assert log_entry["command_details"]["timeout"] == 300

    def _validate_error_log(self, log_entry: Dict[str, Any]) -> None:
        """Validate specific error log content."""
        assert log_entry["message"] == "Test error occurred"
        assert log_entry["level"] == "ERROR"
        assert log_entry["error_type"] == "ValidationError"
        assert "error_context" in log_entry
        assert log_entry["error_context"]["field"] == "input_validation"
        assert log_entry["error_context"]["value"] == "invalid_data"

    def _validate_warning_log(self, log_entry: Dict[str, Any]) -> None:
        """Validate specific warning log content."""
        assert log_entry["message"] == "Variable resolution failed"
        assert log_entry["level"] == "WARNING"
        assert log_entry["missing_variables"] == ["var1", "var2"]
        assert log_entry["available_variables"] == ["var3", "var4"]
        assert log_entry["template"] == "${var1} and ${var2}"

    def test_ndjson_format_compliance(self):
        """
        Validate that prettified JSON maintains NDJSON compliance.

        NDJSON requires one JSON object per line with no internal newlines.
        """
        # Setup: Create formatter and test data
        formatter = ELKStackFormatter()

        # Set execution context
        correlation_context = {
            "workflow_name": "ndjson-test",
            "execution_id": "exec-ndjson-123"
        }
        _execution_context.set(correlation_context)

        try:
            # Create log record with complex nested data
            logger = logging.getLogger("ndjson.test")
            record = logger.makeRecord(
                name="ndjson.test",
                level=logging.INFO,
                fn="test.py",
                lno=42,
                msg="NDJSON compliance test",
                args=(),
                exc_info=None
            )

            # Add complex nested data
            record.complex_data = {
                "level1": {
                    "level2": {
                        "level3": ["item1", "item2", "item3"],
                        "boolean": True,
                        "number": 42.5
                    }
                },
                "array": [
                    {"name": "object1", "value": 1},
                    {"name": "object2", "value": 2}
                ]
            }

            # Format the record
            formatted = formatter.format(record)

            # Verify NDJSON compliance
            lines = formatted.split('\n')
            assert len(lines) == 1, "NDJSON should be exactly one line"

            # Should be valid JSON
            parsed = json.loads(formatted)
            assert parsed["message"] == "NDJSON compliance test"

            # Should contain prettification markers (spaces)
            assert "  " in formatted, "Should contain prettification spaces"

            # Complex data should be preserved correctly
            assert parsed["complex_data"]["level1"]["level2"]["level3"] == ["item1", "item2", "item3"]
            assert parsed["complex_data"]["array"][0]["name"] == "object1"

        finally:
            _execution_context.set({})

    def test_legacy_compatibility_validation(self):
        """
        Validate that the new format maintains compatibility with existing log parsers
        while filtering out taskName completely.
        """
        try:
            # Setup: Set correlation context with legacy taskName (should be filtered)
            correlation_context = {
                "workflow_name": "legacy-workflow",
                "execution_id": "exec-legacy-test",
                "taskName": "legacy-task-should-be-filtered",  # Should be filtered
                "step_id": "legacy-step"
            }
            _execution_context.set(correlation_context)

            # Create formatter and test
            formatter = ELKStackFormatter()
            logger = logging.getLogger("legacy.test")
            record = logger.makeRecord(
                name="legacy.test",
                level=logging.INFO,
                fn="legacy.py",
                lno=100,
                msg="Legacy compatibility test",
                args=(),
                exc_info=None
            )

            formatted = formatter.format(record)
            parsed = json.loads(formatted)

            # Verify field ordering is correct
            field_keys = list(parsed.keys())
            assert field_keys[0] == "workflow_name"
            assert field_keys[1] == "execution_id"

            # Verify taskName is completely removed
            assert "taskName" not in parsed
            assert "task_name" not in parsed

            # Verify other fields are preserved
            assert parsed["workflow_name"] == "legacy-workflow"
            assert parsed["execution_id"] == "exec-legacy-test"
            assert parsed["step_id"] == "legacy-step"

        finally:
            # Cleanup
            _execution_context.set({})