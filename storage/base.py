# storage/base.py
"""
Abstract base class for storage backends.
"""

from abc import ABC, abstractmethod

from models import Task, Todo


class StorageBackend(ABC):
    """Abstract base class for storage backends."""

    @abstractmethod
    def get_todos(self) -> list[Todo]:
        """Retrieve all todos."""
        pass

    @abstractmethod
    def get_tasks(self) -> list[Task]:
        """Retrieve all tasks."""
        pass

    @abstractmethod
    def save_todo(self, todo: Todo) -> None:
        """Save a single todo."""
        pass

    @abstractmethod
    def save_task(self, task: Task) -> None:
        """Save a single task."""
        pass

    @abstractmethod
    def mark_todo_done(self, todo_id: str) -> str:
        """Mark a todo as completed."""
        pass

    @abstractmethod
    def mark_task_done(self, task_id: str) -> str:
        """Mark a task as completed."""
        pass

    @abstractmethod
    def delete_todo(self, todo_id: str) -> str:
        """Delete a todo."""
        pass

    @abstractmethod
    def delete_task(self, task_id: str) -> str:
        """Delete a task."""
        pass

    @abstractmethod
    def add_todo_to_task(self, task_id: str, message: str) -> str:
        """Add a todo to a task."""
        pass

    @abstractmethod
    def close(self) -> None:
        """Clean up resources."""
        pass
