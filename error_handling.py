"""
Comprehensive error handling utilities and custom exceptions for MCP server.
"""

import functools
import logging
import traceback
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Any


class ErrorSeverity(Enum):
    """Error severity levels."""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class ErrorCategory(Enum):
    """Error categories for better classification."""
    STORAGE = "storage"
    VALIDATION = "validation"
    AUTHENTICATION = "authentication"
    AUTHORIZATION = "authorization"
    RATE_LIMIT = "rate_limit"
    NETWORK = "network"
    SYSTEM = "system"
    USER_INPUT = "user_input"


@dataclass
class ErrorContext:
    """Context information for errors."""
    timestamp: str
    function_name: str
    user_id: str | None = None
    session_id: str | None = None
    request_data: dict[str, Any] | None = None
    stack_trace: str | None = None

    @classmethod
    def create(cls,
               function_name: str,
               user_id: str | None = None,
               session_id: str | None = None,
               request_data: dict[str, Any] | None = None) -> "ErrorContext":
        """Create error context with current timestamp."""
        return cls(
            timestamp=datetime.now().isoformat(),
            function_name=function_name,
            user_id=user_id,
            session_id=session_id,
            request_data=request_data,
            stack_trace=traceback.format_exc()
        )


class MCPServerError(Exception):
    """Base exception for MCP server errors."""

    def __init__(self,
                 message: str,
                 category: ErrorCategory = ErrorCategory.SYSTEM,
                 severity: ErrorSeverity = ErrorSeverity.MEDIUM,
                 context: ErrorContext | None = None,
                 user_message: str | None = None):
        super().__init__(message)
        self.message = message
        self.category = category
        self.severity = severity
        self.context = context
        self.user_message = user_message or self._generate_user_message()
        self.timestamp = datetime.now().isoformat()

    def _generate_user_message(self) -> str:
        """Generate user-friendly error message."""
        if self.category == ErrorCategory.STORAGE:
            return "❌ Unable to save or retrieve data. Please try again."
        elif self.category == ErrorCategory.VALIDATION:
            return "❌ Invalid input provided. Please check your data and try again."
        elif self.category == ErrorCategory.AUTHENTICATION:
            return "❌ Authentication required. Please verify your credentials."
        elif self.category == ErrorCategory.AUTHORIZATION:
            return "❌ You don't have permission to perform this action."
        elif self.category == ErrorCategory.RATE_LIMIT:
            return "❌ Too many requests. Please wait and try again."
        else:
            return "❌ An error occurred. Please try again later."

    def to_dict(self) -> dict[str, Any]:
        """Convert error to dictionary for logging/serialization."""
        return {
            "error_type": self.__class__.__name__,
            "message": self.message,
            "user_message": self.user_message,
            "category": self.category.value,
            "severity": self.severity.value,
            "timestamp": self.timestamp,
            "context": self.context.__dict__ if self.context else None
        }


class StorageError(MCPServerError):
    """Storage backend error."""

    def __init__(self, message: str, context: ErrorContext | None = None):
        super().__init__(
            message=message,
            category=ErrorCategory.STORAGE,
            severity=ErrorSeverity.HIGH,
            context=context
        )


class ValidationError(MCPServerError):
    """Input validation error."""

    def __init__(self, message: str, field: str | None = None, context: ErrorContext | None = None):
        self.field = field
        user_msg = f"❌ Invalid {field}: {message}" if field else f"❌ Validation error: {message}"
        super().__init__(
            message=message,
            category=ErrorCategory.VALIDATION,
            severity=ErrorSeverity.LOW,
            context=context,
            user_message=user_msg
        )


class LimitExceededError(MCPServerError):
    """Performance limit exceeded error."""

    def __init__(self, message: str, limit_type: str, current: int, maximum: int, context: ErrorContext | None = None):
        self.limit_type = limit_type
        self.current = current
        self.maximum = maximum
        user_msg = f"❌ {limit_type.title()} limit exceeded ({current}/{maximum}). Please clean up some items first."
        super().__init__(
            message=message,
            category=ErrorCategory.RATE_LIMIT,
            severity=ErrorSeverity.MEDIUM,
            context=context,
            user_message=user_msg
        )


class AuthenticationError(MCPServerError):
    """Authentication error."""

    def __init__(self, message: str, context: ErrorContext | None = None):
        super().__init__(
            message=message,
            category=ErrorCategory.AUTHENTICATION,
            severity=ErrorSeverity.HIGH,
            context=context
        )


class AuthorizationError(MCPServerError):
    """Authorization error."""

    def __init__(self, message: str, required_permission: str | None = None, context: ErrorContext | None = None):
        self.required_permission = required_permission
        user_msg = f"❌ Permission denied. Required: {required_permission}" if required_permission else "❌ Permission denied"
        super().__init__(
            message=message,
            category=ErrorCategory.AUTHORIZATION,
            severity=ErrorSeverity.HIGH,
            context=context,
            user_message=user_msg
        )


class NetworkError(MCPServerError):
    """Network-related error."""

    def __init__(self, message: str, context: ErrorContext | None = None):
        super().__init__(
            message=message,
            category=ErrorCategory.NETWORK,
            severity=ErrorSeverity.MEDIUM,
            context=context,
            user_message="❌ Network error. Please check your connection and try again."
        )


class ErrorReporter:
    """Centralized error reporting and logging."""

    def __init__(self, logger: logging.Logger | None = None):
        self.logger = logger or logging.getLogger(__name__)
        self.error_counts: dict[str, int] = {}

    def report_error(self, error: MCPServerError, extra_context: dict[str, Any] | None = None):
        """Report an error with proper logging and tracking."""
        # Track error frequency
        error_key = f"{error.category.value}:{error.__class__.__name__}"
        self.error_counts[error_key] = self.error_counts.get(error_key, 0) + 1

        # Log based on severity
        log_data = error.to_dict()
        if extra_context:
            log_data["extra_context"] = extra_context

        if error.severity == ErrorSeverity.CRITICAL:
            self.logger.critical(f"Critical error: {error.message}", extra=log_data)
        elif error.severity == ErrorSeverity.HIGH:
            self.logger.error(f"High severity error: {error.message}", extra=log_data)
        elif error.severity == ErrorSeverity.MEDIUM:
            self.logger.warning(f"Medium severity error: {error.message}", extra=log_data)
        else:
            self.logger.info(f"Low severity error: {error.message}", extra=log_data)

        # Alert on repeated errors
        if self.error_counts[error_key] > 10:
            self.logger.error(f"Repeated error detected: {error_key} occurred {self.error_counts[error_key]} times")

    def get_error_summary(self) -> dict[str, int]:
        """Get summary of error counts."""
        return self.error_counts.copy()


# Global error reporter instance
_error_reporter = ErrorReporter()


def get_error_reporter() -> ErrorReporter:
    """Get the global error reporter instance."""
    return _error_reporter


def handle_mcp_errors(
    return_format: str = "user_message",
    log_errors: bool = True,
    raise_critical: bool = True
):
    """
    Decorator to handle MCP server errors gracefully.

    Args:
        return_format: How to format error return ("user_message", "full_error", "dict")
        log_errors: Whether to log errors
        raise_critical: Whether to re-raise critical errors
    """
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            try:
                return func(*args, **kwargs)
            except MCPServerError as e:
                # Handle known MCP errors
                if log_errors:
                    _error_reporter.report_error(e)

                if raise_critical and e.severity == ErrorSeverity.CRITICAL:
                    raise

                if return_format == "user_message":
                    return e.user_message
                elif return_format == "dict":
                    return {"error": True, "message": e.user_message, "details": e.to_dict()}
                else:
                    return str(e)

            except Exception as e:
                # Handle unexpected errors
                context = ErrorContext.create(function_name=func.__name__)
                mcp_error = MCPServerError(
                    message=f"Unexpected error in {func.__name__}: {str(e)}",
                    severity=ErrorSeverity.HIGH,
                    context=context
                )

                if log_errors:
                    _error_reporter.report_error(mcp_error)

                if raise_critical:
                    raise mcp_error

                if return_format == "user_message":
                    return mcp_error.user_message
                elif return_format == "dict":
                    return {"error": True, "message": mcp_error.user_message, "details": mcp_error.to_dict()}
                else:
                    return str(mcp_error)

        return wrapper
    return decorator


def handle_storage_error(func: Callable) -> Callable:
    """Decorator specifically for storage operations."""
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except Exception as e:
            context = ErrorContext.create(function_name=func.__name__)

            # Classify the error
            error_msg = str(e).lower()
            if "not found" in error_msg or "no such" in error_msg:
                raise StorageError(f"Item not found: {str(e)}", context=context)
            elif "permission" in error_msg or "access" in error_msg:
                raise StorageError(f"Permission denied: {str(e)}", context=context)
            elif "disk" in error_msg or "space" in error_msg:
                raise StorageError(f"Storage full: {str(e)}", context=context)
            elif "lock" in error_msg or "busy" in error_msg:
                raise StorageError(f"Storage busy: {str(e)}", context=context)
            else:
                raise StorageError(f"Storage operation failed: {str(e)}", context=context)

    return wrapper


def handle_validation_error(func: Callable) -> Callable:
    """Decorator specifically for validation operations."""
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except ValueError as e:
            context = ErrorContext.create(function_name=func.__name__)
            raise ValidationError(str(e), context=context)
        except TypeError as e:
            context = ErrorContext.create(function_name=func.__name__)
            raise ValidationError(f"Type error: {str(e)}", context=context)

    return wrapper


def validate_limits(max_items: int, limit_type: str):
    """Decorator to enforce item limits."""
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            # This would need to be customized based on your storage implementation
            # For now, it's a placeholder that demonstrates the pattern
            try:
                result = func(*args, **kwargs)
                return result
            except Exception as e:
                if "limit" in str(e).lower():
                    context = ErrorContext.create(function_name=func.__name__)
                    raise LimitExceededError(
                        message=str(e),
                        limit_type=limit_type,
                        current=0,  # Would be calculated from actual data
                        maximum=max_items,
                        context=context
                    )
                raise

        return wrapper
    return decorator


class ErrorMiddleware:
    """Middleware for handling errors in request/response cycle."""

    def __init__(self, error_reporter: ErrorReporter | None = None):
        self.error_reporter = error_reporter or _error_reporter

    def __call__(self, func: Callable) -> Callable:
        """Make the middleware callable as a decorator."""
        return self.wrap_function(func)

    def wrap_function(self, func: Callable) -> Callable:
        """Wrap a function with error handling middleware."""
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            try:
                return func(*args, **kwargs)
            except MCPServerError as e:
                self.error_reporter.report_error(e)
                return self.format_error_response(e)
            except Exception as e:
                # Convert unknown errors to MCP errors
                context = ErrorContext.create(function_name=func.__name__)
                mcp_error = MCPServerError(
                    message=f"Unexpected error: {str(e)}",
                    severity=ErrorSeverity.HIGH,
                    context=context
                )
                self.error_reporter.report_error(mcp_error)
                return self.format_error_response(mcp_error)

        return wrapper

    def format_error_response(self, error: MCPServerError) -> str:
        """Format error response for user."""
        return error.user_message


# Circuit breaker pattern for resilient error handling
class CircuitBreaker:
    """Circuit breaker to prevent cascading failures."""

    def __init__(self, failure_threshold: int = 5, recovery_timeout: int = 60):
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.failure_count = 0
        self.last_failure_time = None
        self.state = "closed"  # closed, open, half-open

    def __call__(self, func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            if self.state == "open":
                if self._should_attempt_reset():
                    self.state = "half-open"
                else:
                    raise MCPServerError(
                        "Service temporarily unavailable",
                        severity=ErrorSeverity.HIGH,
                        user_message="❌ Service temporarily unavailable. Please try again later."
                    )

            try:
                result = func(*args, **kwargs)
                self._on_success()
                return result
            except Exception:
                self._on_failure()
                raise

        return wrapper

    def _should_attempt_reset(self) -> bool:
        """Check if enough time has passed to attempt reset."""
        if self.last_failure_time is None:
            return True

        time_since_failure = datetime.now().timestamp() - self.last_failure_time
        return time_since_failure >= self.recovery_timeout

    def _on_success(self):
        """Handle successful operation."""
        self.failure_count = 0
        self.state = "closed"

    def _on_failure(self):
        """Handle failed operation."""
        self.failure_count += 1
        self.last_failure_time = datetime.now().timestamp()

        if self.failure_count >= self.failure_threshold:
            self.state = "open"


# Retry decorator for transient errors
def retry_on_transient_error(max_retries: int = 3, delay: float = 1.0):
    """Retry function on transient errors."""
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            import time

            last_exception = None
            for attempt in range(max_retries + 1):
                try:
                    return func(*args, **kwargs)
                except (StorageError, NetworkError) as e:
                    last_exception = e
                    if attempt < max_retries:
                        # Exponential backoff
                        sleep_time = delay * (2 ** attempt)
                        time.sleep(sleep_time)
                        continue
                    else:
                        raise
                except MCPServerError:
                    # Don't retry on non-transient errors
                    raise

            # This shouldn't be reached, but just in case
            if last_exception:
                raise last_exception

        return wrapper
    return decorator
