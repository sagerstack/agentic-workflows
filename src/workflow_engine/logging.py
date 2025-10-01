import logging
import json
import os
from pathlib import Path
from typing import Any, Dict, Optional

from .config import Settings

class JsonFormatter(logging.Formatter):
    """A custom formatter that outputs log records as JSON strings."""

    def __init__(self, settings: Optional[Settings] = None, fmt: Optional[str] = None, datefmt: Optional[str] = None):
        """
        Initialize JsonFormatter with optional settings for pretty printing.

        Args:
            settings: Settings object containing JSON_LOG_PRETTY configuration
            fmt: Format string (ignored but kept for compatibility)
            datefmt: Date format string
        """
        super().__init__(fmt, datefmt)
        self.settings = settings

    def format(self, record: logging.LogRecord) -> str:
        log_record = {
            "timestamp": self.formatTime(record, self.datefmt),
            "level": record.levelname,
            "name": record.name,
            "message": record.getMessage(),
        }

        # Add extra attributes if present
        if hasattr(record, 'json') and record.json is not None:
            log_record.update(record.json)
        else:
            # Add all other extra attributes directly
            for key, value in record.__dict__.items():
                if key not in {'name', 'levelname', 'pathname', 'lineno', 'asctime',
                               'message', 'args', 'exc_info', 'exc_text', 'stack_info',
                               'filename', 'funcName', 'created', 'msecs', 'relativeCreated',
                               'thread', 'threadName', 'processName', 'process', 'json'}:
                    log_record[key] = value

        # Add exception info if present
        if record.exc_info:
            log_record["exc_info"] = self.formatException(record.exc_info)

        # Determine if pretty printing should be used
        use_pretty_printing = (
            self.settings is not None and
            hasattr(self.settings, 'JSON_LOG_PRETTY') and
            self.settings.JSON_LOG_PRETTY
        )

        # Format JSON with or without pretty printing
        if use_pretty_printing:
            return json.dumps(log_record, indent=2, separators=(',', ': '))
        else:
            return json.dumps(log_record)

def configure_logging(settings: Settings, log_filename: Optional[str] = None) -> None:
    """
    Configures the application's structured logging.

    Args:
        settings: The application settings containing logging configuration.
        log_filename: Optional log filename to create a specific log file.
    """
    root_logger = logging.getLogger()
    root_logger.setLevel(settings.LOG_LEVEL.upper())

    # Clear existing handlers to avoid duplicates
    for handler in root_logger.handlers[:]:
        root_logger.removeHandler(handler)

    # Add a console handler with JSON formatter
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(JsonFormatter(settings))
    root_logger.addHandler(console_handler)

    # Add a file handler if log_filename is provided
    if log_filename:
        log_dir = Path("logs")
        log_dir.mkdir(parents=True, exist_ok=True)
        log_file = log_dir / log_filename

        file_handler = logging.FileHandler(log_file)
        file_handler.setFormatter(JsonFormatter(settings))
        root_logger.addHandler(file_handler)
