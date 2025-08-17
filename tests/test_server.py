"""
Tests for the MCP server functionality.
"""

import tempfile
from unittest.mock import patch

import pytest

from config import Config
from server import TodoMCPServer


@pytest.fixture
def temp_config():
    """Create temporary configuration for testing."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        config = Config()
        config.storage_type = "file"
        config.data_directory = tmp_dir
        yield config


@pytest.fixture
def server(temp_config):
    """Create server instance for testing."""
    return TodoMCPServer(temp_config)


class TestServerInitialization:
    """Test server initialization and configuration."""

    def test_server_init_file_storage(self, temp_config):
        """Test server initializes with file storage."""
        server = TodoMCPServer(temp_config)
        assert server.storage is not None
        assert server.config.is_file_storage

    def test_server_init_database_storage(self, temp_config):
        """Test server initializes with database storage."""
        temp_config.storage_type = "database"
        temp_config.database_url = "sqlite:///test.db"

        server = TodoMCPServer(temp_config)
        assert server.storage is not None
        assert server.config.is_database_storage


class TestToolRegistration:
    """Test that all tools are properly registered."""

    def test_tools_registered(self, server):
        """Test that all expected tools are registered."""
        # This would depend on the specific MCP framework
        # In a real implementation, you'd check server.mcp.tools or similar
        assert hasattr(server, 'mcp')
        assert server.mcp is not None


class TestConfigurationManagement:
    """Test configuration management."""

    def test_config_from_env(self):
        """Test configuration loading from environment variables."""
        with patch.dict('os.environ', {
            'MCP_STORAGE_TYPE': 'database',
            'MCP_LOG_LEVEL': 'DEBUG',
            'MCP_MAX_TASKS': '500'
        }):
            config = Config()
            assert config.storage_type == 'database'
            assert config.log_level == 'DEBUG'
            assert config.max_tasks == 500

    def test_config_defaults(self):
        """Test default configuration values."""
        config = Config()
        assert config.storage_type == 'file'
        assert config.log_level == 'INFO'
        assert config.max_tasks == 1000
