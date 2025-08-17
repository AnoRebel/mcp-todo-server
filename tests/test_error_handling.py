"""
Tests for comprehensive error handling system.
"""

from unittest.mock import Mock

import pytest

from error_handling import (
    CircuitBreaker,
    ErrorCategory,
    ErrorContext,
    ErrorReporter,
    ErrorSeverity,
    LimitExceededError,
    MCPServerError,
    StorageError,
    ValidationError,
    handle_mcp_errors,
    handle_storage_error,
    retry_on_transient_error,
)


class TestCustomExceptions:
    """Test custom exception classes."""

    def test_mcp_server_error_creation(self):
        """Test creating MCPServerError with all parameters."""
        context = ErrorContext.create("test_function")
        error = MCPServerError(
            message="Test error",
            category=ErrorCategory.STORAGE,
            severity=ErrorSeverity.HIGH,
            context=context,
            user_message="Custom user message"
        )

        assert error.message == "Test error"
        assert error.category == ErrorCategory.STORAGE
        assert error.severity == ErrorSeverity.HIGH
        assert error.context == context
        assert error.user_message == "Custom user message"
        assert error.timestamp

    def test_storage_error_defaults(self):
        """Test StorageError has correct defaults."""
        error = StorageError("Storage failed")
        assert error.category == ErrorCategory.STORAGE
        assert error.severity == ErrorSeverity.HIGH
        assert "Unable to save or retrieve data" in error.user_message

    def test_validation_error_with_field(self):
        """Test ValidationError with field specification."""
        error = ValidationError("Invalid format", field="email")
        assert error.field == "email"
        assert "Invalid email" in error.user_message

    def test_limit_exceeded_error(self):
        """Test LimitExceededError with specific limits."""
        error = LimitExceededError("Too many items", "todos", 150, 100)
        assert error.limit_type == "todos"
        assert error.current == 150
        assert error.maximum == 100
        assert "150/100" in error.user_message


class TestErrorContext:
    """Test error context functionality."""

    def test_error_context_creation(self):
        """Test creating error context."""
        context = ErrorContext.create(
            function_name="test_function",
            user_id="user123",
            session_id="session456",
            request_data={"key": "value"}
        )

        assert context.function_name == "test_function"
        assert context.user_id == "user123"
        assert context.session_id == "session456"
        assert context.request_data == {"key": "value"}
        assert context.timestamp
        assert context.stack_trace


class TestErrorReporter:
    """Test error reporting functionality."""

    def test_error_reporting(self):
        """Test error reporting and tracking."""
        mock_logger = Mock()
        reporter = ErrorReporter(mock_logger)

        error = StorageError("Test storage error")
        reporter.report_error(error)

        # Check that error was logged
        mock_logger.error.assert_called_once()

        # Check error counting
        assert reporter.error_counts["storage:StorageError"] == 1

    def test_repeated_error_alerting(self):
        """Test alerting on repeated errors."""
        mock_logger = Mock()
        reporter = ErrorReporter(mock_logger)

        error = ValidationError("Test validation error")

        # Report the same error multiple times
        for _ in range(12):
            reporter.report_error(error)

        # Should have logged the repeated error alert
        assert mock_logger.error.call_count >= 2  # Initial errors + repeated error alert


class TestErrorDecorators:
    """Test error handling decorators."""

    def test_handle_mcp_errors_decorator(self):
        """Test MCP error handling decorator."""
        @handle_mcp_errors(return_format="user_message")
        def failing_function():
            raise StorageError("Storage failed")

        result = failing_function()
        assert "Unable to save or retrieve data" in result

    def test_handle_mcp_errors_with_dict_format(self):
        """Test MCP error decorator with dict format."""
        @handle_mcp_errors(return_format="dict")
        def failing_function():
            raise ValidationError("Invalid input")

        result = failing_function()
        assert isinstance(result, dict)
        assert result["error"] is True
        assert "message" in result
        assert "details" in result

    def test_handle_storage_error_decorator(self):
        """Test storage error decorator."""
        @handle_storage_error
        def failing_storage_function():
            raise FileNotFoundError("File not found")

        with pytest.raises(StorageError):
            failing_storage_function()

    def test_handle_storage_error_classification(self):
        """Test storage error classification."""
        @handle_storage_error
        def permission_error_function():
            raise PermissionError("Permission denied")

        with pytest.raises(StorageError) as exc_info:
            permission_error_function()

        assert "Permission denied" in str(exc_info.value)


class TestCircuitBreaker:
    """Test circuit breaker functionality."""

    def test_circuit_breaker_normal_operation(self):
        """Test circuit breaker in normal state."""
        breaker = CircuitBreaker(failure_threshold=3, recovery_timeout=1)

        @breaker
        def normal_function():
            return "success"

        result = normal_function()
        assert result == "success"
        assert breaker.state == "closed"

    def test_circuit_breaker_opens_after_failures(self):
        """Test circuit breaker opens after threshold failures."""
        breaker = CircuitBreaker(failure_threshold=2, recovery_timeout=1)

        @breaker
        def failing_function():
            raise Exception("Test failure")

        # First failure
        with pytest.raises(Exception):
            failing_function()
        assert breaker.state == "closed"

        # Second failure - should open circuit
        with pytest.raises(Exception):
            failing_function()
        assert breaker.state == "open"

        # Third call should be blocked
        with pytest.raises(MCPServerError) as exc_info:
            failing_function()
        assert "temporarily unavailable" in str(exc_info.value)

    def test_circuit_breaker_recovery(self):
        """Test circuit breaker recovery after timeout."""
        import time

        breaker = CircuitBreaker(failure_threshold=1, recovery_timeout=10)

        call_count = 0

        @breaker
        def sometimes_failing_function():
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                raise Exception("First failure")
            return "success"

        # First call fails, opens circuit
        with pytest.raises(Exception):
            sometimes_failing_function()
        assert breaker.state == "open"

        # Wait for recovery timeout
        time.sleep(0.2)

        # Should now work and reset circuit
        result = sometimes_failing_function()
        assert result == "success"
        assert breaker.state == "closed"


class TestRetryDecorator:
    """Test retry functionality."""

    def test_retry_success_after_failures(self):
        """Test retry succeeds after initial failures."""
        call_count = 0

        @retry_on_transient_error(max_retries=2, delay=0.01)
        def sometimes_failing_function():
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                raise StorageError("Transient error")
            return "success"

        result = sometimes_failing_function()
        assert result == "success"
        assert call_count == 3

    def test_retry_gives_up_after_max_attempts(self):
        """Test retry gives up after max attempts."""
        @retry_on_transient_error(max_retries=2, delay=0.01)
        def always_failing_function():
            raise StorageError("Persistent error")

        with pytest.raises(StorageError):
            always_failing_function()

    def test_retry_doesnt_retry_non_transient_errors(self):
        """Test retry doesn't retry non-transient errors."""
        call_count = 0

        @retry_on_transient_error(max_retries=3, delay=0.01)
        def validation_error_function():
            nonlocal call_count
            call_count += 1
            raise ValidationError("Not transient")

        with pytest.raises(ValidationError):
            validation_error_function()

        # Should only be called once (no retries)
        assert call_count == 1
