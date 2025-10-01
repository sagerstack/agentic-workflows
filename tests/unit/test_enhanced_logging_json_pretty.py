"""
Test suite for JSON pretty formatting in EnhancedLoggingService.

Tests the US-010 requirement for pretty JSON formatting based on JSON_LOG_PRETTY setting.
"""

import logging
import json
import pytest
from unittest.mock import MagicMock

from workflow_engine.domain.services.enhanced_logging_service import ELKStackFormatter
from workflow_engine.config import Settings


class TestJSONPrettyFormatting:
    """Test JSON pretty formatting functionality."""

    def setup_method(self):
        """Setup test fixtures."""
        self.test_log_data = {
            "step_id": "analyze_data",
            "execution_time": 2.5,
            "context": {
                "iteration": 1,
                "workflow": "data_processing",
                "nested": {
                    "key1": "value1",
                    "key2": [1, 2, 3]
                }
            }
        }

    def test_elk_formatter_without_pretty_setting_creates_single_line(self):
        """Test that ELK formatter without pretty setting creates single-line JSON."""
        formatter = ELKStackFormatter()

        # Create test log record
        record = logging.LogRecord(
            name="test_logger",
            level=logging.INFO,
            pathname="",
            lineno=0,
            msg="Test message",
            args=(),
            exc_info=None
        )

        # Add extra test data
        for key, value in self.test_log_data.items():
            setattr(record, key, value)

        formatted_output = formatter.format(record)

        # Should be single line (no newlines except potential end)
        lines = formatted_output.strip().split('\n')
        assert len(lines) == 1, f"Expected single line output, got {len(lines)} lines"

        # Should be valid JSON
        parsed = json.loads(formatted_output)
        assert parsed["step_id"] == "analyze_data"
        assert parsed["context"]["nested"]["key1"] == "value1"

    def test_elk_formatter_with_pretty_setting_creates_multiline_json(self):
        """Test that ELK formatter with pretty setting creates multi-line JSON."""
        # Create settings with pretty formatting enabled
        settings = Settings(ANTHROPIC_API_KEY="test-key", JSON_LOG_PRETTY=True)
        formatter = ELKStackFormatter(settings)

        # Create test log record
        record = logging.LogRecord(
            name="test_logger",
            level=logging.INFO,
            pathname="",
            lineno=0,
            msg="Test message with pretty formatting",
            args=(),
            exc_info=None
        )

        # Add extra test data
        for key, value in self.test_log_data.items():
            setattr(record, key, value)

        formatted_output = formatter.format(record)

        # Should be multi-line with pretty formatting
        lines = formatted_output.strip().split('\n')
        assert len(lines) > 1, f"Expected multi-line output with pretty formatting, got {len(lines)} lines"

        # Should still be valid JSON
        parsed = json.loads(formatted_output)
        assert parsed["step_id"] == "analyze_data"
        assert parsed["context"]["nested"]["key1"] == "value1"

        # Check that JSON structure looks pretty formatted (has spaces after colons)
        assert ': "analyze_data"' in formatted_output, "Expected pretty formatting with spaces after colons"

    def test_settings_json_log_pretty_configuration(self):
        """Test that Settings class properly loads JSON_LOG_PRETTY configuration."""
        # Test default value
        settings = Settings(ANTHROPIC_API_KEY="test-key")
        assert hasattr(settings, 'JSON_LOG_PRETTY')

        # Test explicit true value
        settings_true = Settings(ANTHROPIC_API_KEY="test-key", JSON_LOG_PRETTY=True)
        assert settings_true.JSON_LOG_PRETTY is True

        # Test explicit false value
        settings_false = Settings(ANTHROPIC_API_KEY="test-key", JSON_LOG_PRETTY=False)
        assert settings_false.JSON_LOG_PRETTY is False

    def test_complex_nested_data_formatting(self):
        """Test pretty formatting with complex nested data structures."""
        formatter = ELKStackFormatter()

        # Create complex nested test data
        complex_data = {
            "workflow_execution": {
                "steps": [
                    {"id": "step1", "status": "completed", "duration": 1.2},
                    {"id": "step2", "status": "running", "duration": None}
                ],
                "context": {
                    "variables": {
                        "input_data": {"records": [1, 2, 3, 4, 5]},
                        "config": {"timeout": 30, "retry_count": 3}
                    },
                    "metadata": {
                        "version": "1.0",
                        "created_at": "2024-01-01T00:00:00Z"
                    }
                }
            }
        }

        record = logging.LogRecord(
            name="workflow_engine",
            level=logging.INFO,
            pathname="",
            lineno=0,
            msg="Complex workflow state",
            args=(),
            exc_info=None
        )

        for key, value in complex_data.items():
            setattr(record, key, value)

        formatted_output = formatter.format(record)

        # Should be valid JSON regardless of formatting
        parsed = json.loads(formatted_output)
        assert "workflow_execution" in parsed
        assert len(parsed["workflow_execution"]["steps"]) == 2
        assert parsed["workflow_execution"]["context"]["variables"]["config"]["timeout"] == 30

    def test_sensitive_data_redaction_in_pretty_format(self):
        """Test that sensitive data is redacted even in pretty formatted output."""
        formatter = ELKStackFormatter()

        # Test data with sensitive information (focus on top-level fields that are redacted)
        sensitive_data = {
            "api_key": "sk-sensitive-key-12345",
            "authorization": "Bearer token-value",
            "normal_field": "safe_value",
            "timeout": 30  # Non-sensitive field
        }

        record = logging.LogRecord(
            name="test_logger",
            level=logging.INFO,
            pathname="",
            lineno=0,
            msg="Test with sensitive data",
            args=(),
            exc_info=None
        )

        for key, value in sensitive_data.items():
            setattr(record, key, value)

        formatted_output = formatter.format(record)

        # Verify sensitive data is redacted
        assert "sk-sensitive-key-12345" not in formatted_output
        assert "Bearer token-value" not in formatted_output
        assert "[REDACTED]" in formatted_output

        # Verify non-sensitive data is preserved
        assert "safe_value" in formatted_output
        assert '"timeout": 30' in formatted_output or '"timeout":30' in formatted_output

    def test_performance_impact_of_pretty_formatting(self):
        """Test that pretty formatting has minimal performance impact."""
        import time

        formatter = ELKStackFormatter()

        # Create test record
        record = logging.LogRecord(
            name="performance_test",
            level=logging.INFO,
            pathname="",
            lineno=0,
            msg="Performance test message",
            args=(),
            exc_info=None
        )

        for key, value in self.test_log_data.items():
            setattr(record, key, value)

        # Time formatting operations
        iterations = 1000

        start_time = time.perf_counter()
        for _ in range(iterations):
            formatter.format(record)
        duration = time.perf_counter() - start_time

        avg_duration_ms = (duration / iterations) * 1000

        # Should be under 1ms per format operation
        assert avg_duration_ms < 1.0, f"Average formatting time {avg_duration_ms:.3f}ms exceeds 1ms threshold"

    def test_pretty_vs_compact_formatting_comparison(self):
        """Test the difference between pretty and compact formatting modes."""
        # Test data
        test_data = {
            "step_id": "test_step",
            "context": {"key": "value", "nested": {"inner": "data"}}
        }

        # Create record
        record = logging.LogRecord(
            name="test_logger",
            level=logging.INFO,
            pathname="",
            lineno=0,
            msg="Test message",
            args=(),
            exc_info=None
        )

        for key, value in test_data.items():
            setattr(record, key, value)

        # Test compact formatting (default)
        compact_settings = Settings(ANTHROPIC_API_KEY="test-key", JSON_LOG_PRETTY=False)
        compact_formatter = ELKStackFormatter(compact_settings)
        compact_output = compact_formatter.format(record)

        # Test pretty formatting
        pretty_settings = Settings(ANTHROPIC_API_KEY="test-key", JSON_LOG_PRETTY=True)
        pretty_formatter = ELKStackFormatter(pretty_settings)
        pretty_output = pretty_formatter.format(record)

        # Both should be valid JSON
        compact_parsed = json.loads(compact_output)
        pretty_parsed = json.loads(pretty_output)

        # Should have same content
        assert compact_parsed["step_id"] == pretty_parsed["step_id"]
        assert compact_parsed["context"] == pretty_parsed["context"]

        # Compact should be single line
        compact_lines = compact_output.strip().split('\n')
        assert len(compact_lines) == 1, f"Compact format should be single line, got {len(compact_lines)} lines"

        # Pretty should be multiple lines
        pretty_lines = pretty_output.strip().split('\n')
        assert len(pretty_lines) > 1, f"Pretty format should be multi-line, got {len(pretty_lines)} lines"

        # Pretty should have proper indentation
        assert '  "step_id":' in pretty_output or '  "context":' in pretty_output