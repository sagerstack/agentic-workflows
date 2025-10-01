import logging
import json
import pytest
import sys

from workflow_engine.logging import JsonFormatter, configure_logging
from workflow_engine.config import Settings

# Helper function to create a LogRecord for testing
def create_log_record(
    name="test_logger",
    level=logging.INFO,
    msg="Test message",
    args=(),
    exc_info=None,
    extra=None,
):
    record = logging.LogRecord(
        name=name,
        level=level,
        pathname=__file__,
        lineno=1,
        msg=msg,
        args=args,
        exc_info=exc_info,
        func="test_func",
    )
    if extra:
        for key, value in extra.items():
            setattr(record, key, value)
    return record


def test_json_formatter_basic_log():
    """
    Tests that a basic log message is formatted as valid JSON.
    """
    formatter = JsonFormatter()
    record = create_log_record(msg="This is a test message.")
    formatted_log = formatter.format(record)
    parsed_log = json.loads(formatted_log)

    assert "timestamp" in parsed_log
    assert parsed_log["level"] == "INFO"
    assert parsed_log["name"] == "test_logger"
    assert parsed_log["message"] == "This is a test message."
    assert "exc_info" not in parsed_log


def test_json_formatter_extra_fields():
    """
    Tests that extra fields are included in the JSON output.
    """
    formatter = JsonFormatter()
    record = create_log_record(
        level=logging.WARNING,
        msg="Warning message.",
        extra={"user_id": 123, "transaction_id": "abc"},
    )
    formatted_log = formatter.format(record)
    parsed_log = json.loads(formatted_log)

    assert parsed_log["level"] == "WARNING"
    assert parsed_log["message"] == "Warning message."
    assert parsed_log["user_id"] == 123
    assert parsed_log["transaction_id"] == "abc"


def test_json_formatter_exception_info():
    """
    Tests that exception information is included in the JSON output.
    """
    formatter = JsonFormatter()
    try:
        raise ValueError("Something went wrong!")
    except ValueError:
        # Capture the actual exception info tuple
        exc_info_tuple = sys.exc_info()
        record = create_log_record(
            level=logging.ERROR, msg="An error occurred.", exc_info=exc_info_tuple
        )
        formatted_log = formatter.format(record)
        parsed_log = json.loads(formatted_log)

        assert parsed_log["level"] == "ERROR"
        assert parsed_log["message"] == "An error occurred."
        assert "exc_info" in parsed_log
        assert "ValueError: Something went wrong!" in parsed_log["exc_info"]


def test_configure_logging_setup():
    """
    Tests that configure_logging sets up the root logger with the correct level and JsonFormatter.
    """
    # Ensure a clean slate for logging configuration
    root_logger = logging.getLogger()
    original_handlers = root_logger.handlers[:] # Save original handlers
    root_logger.handlers = []
    original_level = root_logger.level
    original_propagate = root_logger.propagate
    root_logger.propagate = False  # Prevent logs from going to other handlers

    try:
        # Create a dummy settings object
        settings = Settings(LOG_LEVEL="DEBUG")
        configure_logging(settings)

        # Verify the root logger level
        assert root_logger.level == logging.DEBUG

        # Verify that a StreamHandler is present and uses JsonFormatter
        found_stream_handler = False
        for handler in root_logger.handlers:
            if isinstance(handler, logging.StreamHandler):
                found_stream_handler = True
                assert isinstance(handler.formatter, JsonFormatter)
                break
        assert found_stream_handler, "StreamHandler with JsonFormatter not found"

    finally:
        # Clean up: restore original handlers, level, and propagation
        root_logger.handlers = original_handlers
        root_logger.level = original_level
        root_logger.propagate = original_propagate


def test_json_formatter_pretty_printing_disabled():
    """
    Tests that when pretty printing is disabled, JSON is formatted as compact single line.
    """
    from workflow_engine.config import Settings

    # Mock settings with pretty printing disabled
    settings = Settings(JSON_LOG_PRETTY=False)
    formatter = JsonFormatter(settings)
    record = create_log_record(
        msg="Test message.",
        extra={"user_id": 123, "nested": {"key": "value", "list": [1, 2, 3]}}
    )
    formatted_log = formatter.format(record)

    # Should be a single line (no newlines)
    assert "\n" not in formatted_log
    assert "  " not in formatted_log  # No indentation spaces

    # Should still be valid JSON
    parsed_log = json.loads(formatted_log)
    assert parsed_log["message"] == "Test message."
    assert parsed_log["user_id"] == 123
    assert parsed_log["nested"]["key"] == "value"


def test_json_formatter_pretty_printing_enabled():
    """
    Tests that when pretty printing is enabled, JSON is formatted with proper indentation.
    """
    from workflow_engine.config import Settings

    # Mock settings with pretty printing enabled
    settings = Settings(JSON_LOG_PRETTY=True)
    formatter = JsonFormatter(settings)
    record = create_log_record(
        msg="Test message.",
        extra={"user_id": 123, "nested": {"key": "value", "list": [1, 2, 3]}}
    )
    formatted_log = formatter.format(record)

    # Should contain newlines and indentation
    assert "\n" in formatted_log
    assert "  " in formatted_log  # Should have indentation spaces

    # Should still be valid JSON
    parsed_log = json.loads(formatted_log)
    assert parsed_log["message"] == "Test message."
    assert parsed_log["user_id"] == 123
    assert parsed_log["nested"]["key"] == "value"

    # Check specific formatting patterns
    lines = formatted_log.split('\n')
    assert len(lines) > 5  # Should be multi-line
    # Should have proper indentation for nested objects
    nested_line = next(line for line in lines if '"nested"' in line)
    assert nested_line.startswith('  ')  # Should be indented


def test_json_formatter_pretty_printing_default():
    """
    Tests that the default behavior maintains backward compatibility (compact).
    """
    formatter = JsonFormatter()  # No settings provided
    record = create_log_record(
        msg="Test message.",
        extra={"user_id": 123, "nested": {"key": "value"}}
    )
    formatted_log = formatter.format(record)

    # Should be compact by default (backward compatibility)
    assert "\n" not in formatted_log
    assert "  " not in formatted_log  # No indentation spaces

    # Should still be valid JSON
    parsed_log = json.loads(formatted_log)
    assert parsed_log["message"] == "Test message."
    assert parsed_log["user_id"] == 123


def test_json_formatter_performance_comparison():
    """
    Tests that performance impact of pretty printing is minimal.
    """
    import time
    from workflow_engine.config import Settings

    # Create test data
    large_extra_data = {
        "user_id": 12345,
        "session_id": "abc123xyz",
        "nested_object": {
            "level1": {
                "level2": {
                    "level3": ["item1", "item2", "item3", "item4", "item5"]
                }
            },
            "metadata": {
                "timestamp": "2024-01-15T10:30:45Z",
                "source": "workflow_engine",
                "tags": ["performance", "test", "logging"]
            }
        },
        "array_data": list(range(100))
    }

    # Test compact formatting performance
    compact_settings = Settings(JSON_LOG_PRETTY=False)
    compact_formatter = JsonFormatter(compact_settings)
    record = create_log_record(
        msg="Performance test message with large data structure.",
        extra=large_extra_data
    )

    start_time = time.time()
    for _ in range(1000):  # Run 1000 times for meaningful measurement
        compact_formatter.format(record)
    compact_time = time.time() - start_time

    # Test pretty formatting performance
    pretty_settings = Settings(JSON_LOG_PRETTY=True)
    pretty_formatter = JsonFormatter(pretty_settings)

    start_time = time.time()
    for _ in range(1000):  # Run 1000 times for meaningful measurement
        pretty_formatter.format(record)
    pretty_time = time.time() - start_time

    # Pretty printing should not be more than 3x slower than compact
    # This is a reasonable performance threshold for readability improvement
    performance_ratio = pretty_time / compact_time
    assert performance_ratio < 3.0, f"Pretty printing is {performance_ratio:.2f}x slower than compact (threshold: 3.0x)"

    # Both should produce valid JSON
    compact_output = compact_formatter.format(record)
    pretty_output = pretty_formatter.format(record)

    compact_parsed = json.loads(compact_output)
    pretty_parsed = json.loads(pretty_output)

    # Content should be identical
    assert compact_parsed == pretty_parsed


def test_json_formatter_with_configure_logging_integration():
    """
    Tests that JsonFormatter works correctly with the configure_logging function
    when pretty printing is enabled.
    """
    import logging
    from workflow_engine.config import Settings

    # Clean logging setup
    root_logger = logging.getLogger()
    original_handlers = root_logger.handlers[:]
    root_logger.handlers = []

    try:
        # Configure with pretty printing enabled
        settings = Settings(LOG_LEVEL="INFO", JSON_LOG_PRETTY=True)
        configure_logging(settings)

        # Verify that handlers are configured with JsonFormatter that has pretty printing enabled
        stream_handlers = [h for h in root_logger.handlers if isinstance(h, logging.StreamHandler)]
        assert len(stream_handlers) > 0, "No StreamHandler found"

        formatter = stream_handlers[0].formatter
        assert isinstance(formatter, JsonFormatter), "Handler should use JsonFormatter"
        assert hasattr(formatter, 'settings'), "JsonFormatter should have settings attribute"
        assert formatter.settings.JSON_LOG_PRETTY is True, "Pretty printing should be enabled"

        # Test that the formatter produces pretty output
        record = create_log_record(
            msg="Integration test message",
            extra={"test_key": "test_value", "nested": {"data": "value"}}
        )
        formatted_output = formatter.format(record)

        # Verify pretty formatting
        assert "\n" in formatted_output, "Pretty formatting should contain newlines"
        assert "  " in formatted_output, "Pretty formatting should contain indentation"

        # Should still be valid JSON
        parsed_log = json.loads(formatted_output)
        assert parsed_log["message"] == "Integration test message"
        assert parsed_log["test_key"] == "test_value"

    finally:
        # Clean up: restore original handlers
        root_logger.handlers = original_handlers