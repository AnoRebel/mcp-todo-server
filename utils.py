"""
Utility functions for the MCP server.
"""

import logging
import sys
from datetime import datetime

from config import Config


def setup_logging(name: str, config: Config | None = None) -> logging.Logger:
    """
    Set up logging configuration.

    Args:
        name: Logger name
        config: Configuration object (optional)

    Returns:
        Configured logger
    """
    logger = logging.getLogger(name)

    # Prevent duplicate handlers
    if logger.handlers:
        return logger

    # Determine log level
    log_level = "INFO"
    log_file = None

    if config:
        log_level = config.log_level
        log_file = config.log_file

    # Set log level
    numeric_level = getattr(logging, log_level.upper(), logging.INFO)
    logger.setLevel(numeric_level)

    # Create formatter
    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )

    # Console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    # File handler (if specified)
    if log_file:
        file_handler = logging.FileHandler(log_file)
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)

    return logger


def validate_priority(priority: str) -> bool:
    """
    Validate priority value.

    Args:
        priority: Priority string to validate

    Returns:
        True if valid, False otherwise
    """
    valid_priorities = {"low", "medium", "high", "urgent"}
    return priority.lower() in valid_priorities


def format_datetime(dt_string: str | None) -> str:
    """
    Format datetime string for display.

    Args:
        dt_string: ISO format datetime string

    Returns:
        Formatted datetime string
    """
    if not dt_string:
        return "N/A"

    try:
        dt = datetime.fromisoformat(dt_string.replace('Z', '+00:00'))
        return dt.strftime("%Y-%m-%d %H:%M")
    except (ValueError, TypeError):
        return dt_string


def validate_due_date(due_date: str) -> bool:
    """
    Validate due date format.

    Args:
        due_date: Date string to validate (YYYY-MM-DD format)

    Returns:
        True if valid, False otherwise
    """
    if not due_date:
        return True  # Empty due date is valid

    try:
        datetime.strptime(due_date, "%Y-%m-%d")
        return True
    except ValueError:
        return False


def sanitize_message(message: str) -> str:
    """
    Sanitize user input message.

    Args:
        message: Raw message string

    Returns:
        Sanitized message
    """
    if not message:
        return ""

    # Strip whitespace and limit length
    sanitized = message.strip()[:500]  # Max 500 characters

    # Remove potential harmful characters (basic sanitization)
    # In production, you might want more sophisticated sanitization
    forbidden_chars = ['<', '>', '&', '"', "'"]
    for char in forbidden_chars:
        sanitized = sanitized.replace(char, '')

    return sanitized


def calculate_priority_score(priority: str) -> int:
    """
    Convert priority to numeric score for sorting.

    Args:
        priority: Priority string

    Returns:
        Numeric priority score
    """
    priority_scores = {
        "urgent": 4,
        "high": 3,
        "medium": 2,
        "low": 1
    }
    return priority_scores.get(priority.lower(), 2)


class PerformanceLimiter:
    """Helper class to enforce performance limits."""

    def __init__(self, config: Config):
        self.config = config

    def check_todo_limit(self, current_count: int) -> bool:
        """Check if we can add more todos."""
        return current_count < self.config.max_todos

    def check_task_limit(self, current_count: int) -> bool:
        """Check if we can add more tasks."""
        return current_count < self.config.max_tasks

    def check_task_todo_limit(self, current_todos_in_task: int) -> bool:
        """Check if we can add more todos to a task."""
        return current_todos_in_task < self.config.max_todos_per_task
