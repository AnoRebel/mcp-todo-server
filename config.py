"""
Configuration management for the MCP server.
"""

import os
from dataclasses import dataclass
from pathlib import Path

from appdirs import user_config_dir


@dataclass
class Config:
    """Configuration class for MCP server."""

    # Storage configuration
    storage_type: str = "file"  # "file" or "database"
    data_directory: str | None = None
    database_url: str | None = None

    # Logging configuration
    log_level: str = "INFO"
    log_file: str | None = None

    # Server configuration
    server_name: str = "Production ToDo Server"
    server_version: str = "1.0.0"

    # Security configuration
    enable_auth: bool = False
    api_key: str | None = None

    # Performance configuration
    max_todos_per_task: int = 50
    max_tasks: int = 1000
    max_todos: int = 1000

    def __post_init__(self):
        """Initialize configuration from environment variables."""
        # Storage configuration
        self.storage_type = os.getenv("MCP_STORAGE_TYPE", self.storage_type)

        if not self.data_directory:
            default_dir = user_config_dir("todos_mcp", "mcp")
            self.data_directory = os.getenv("MCP_DATA_DIR", default_dir)

        if not self.database_url:
            db_location = user_config_dir("todos_mcp", "mcp")
            self.database_url = os.getenv("MCP_DATABASE_URL", "sqlite://" + db_location + "/todos.db")

        # Logging configuration
        self.log_level = os.getenv("MCP_LOG_LEVEL", self.log_level)
        self.log_file = os.getenv("MCP_LOG_FILE", self.log_file)

        # Security configuration
        self.enable_auth = os.getenv("MCP_ENABLE_AUTH", "false").lower() == "true"
        self.api_key = os.getenv("MCP_API_KEY", self.api_key)

        # Performance limits
        self.max_todos_per_task = int(os.getenv("MCP_MAX_TODOS_PER_TASK", self.max_todos_per_task))
        self.max_tasks = int(os.getenv("MCP_MAX_TASKS", self.max_tasks))
        self.max_todos = int(os.getenv("MCP_MAX_TODOS", self.max_todos))

        # Create data directory if using file storage
        if self.storage_type == "file":
            Path(self.data_directory).mkdir(parents=True, exist_ok=True)

    @property
    def is_database_storage(self) -> bool:
        """Check if using database storage."""
        return self.storage_type == "database"

    @property
    def is_file_storage(self) -> bool:
        """Check if using file storage."""
        return self.storage_type == "file"

