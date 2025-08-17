"""
Task model for the MCP ToDo server.
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from models.todo import Todo


@dataclass
class Task:
    """Task model with todos."""
    id: str
    name: str
    description: str | None
    priority: str
    due_date: str
    todos: list[Todo]
    created_at: str
    done: bool
    done_at: str | None

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "priority": self.priority,
            "due_date": self.due_date,
            "todos": [todo.to_dict() for todo in self.todos],
            "created_at": self.created_at,
            "done": self.done,
            "done_at": self.done_at
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Task":
        """Create from dictionary."""
        todos = []
        if data.get("todos"):
            todos = [Todo.from_dict(todo_data) for todo_data in data["todos"]]

        return cls(
            id=data["id"],
            name=data["name"],
            description=data.get("description"),
            priority=data.get("priority", "medium"),
            due_date=data.get("due_date", ""),
            todos=todos,
            created_at=data["created_at"],
            done=data["done"],
            done_at=data.get("done_at")
        )

    @property
    def completion_rate(self) -> float:
        """Calculate completion rate of todos."""
        if not self.todos:
            return 0.0
        return sum(1 for todo in self.todos if todo.done) / len(self.todos)

    @property
    def is_overdue(self) -> bool:
        """Check if task is overdue."""
        if not self.due_date or self.done:
            return False

        try:
            due = datetime.fromisoformat(self.due_date.replace('Z', '+00:00'))
            return datetime.now() > due
        except (ValueError, TypeError):
            return False

