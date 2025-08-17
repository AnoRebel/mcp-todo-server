"""
Todo model for the MCP ToDo server.
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Any


@dataclass
class Todo:
    """Todo item model."""
    id: str
    message: str
    created_at: str
    done: bool
    done_at: str | None

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            "id": self.id,
            "message": self.message,
            "created_at": self.created_at,
            "done": self.done,
            "done_at": self.done_at
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Todo":
        """Create from dictionary."""
        return cls(
            id=data["id"],
            message=data["message"],
            created_at=data["created_at"],
            done=data["done"],
            done_at=data.get("done_at")
        )


