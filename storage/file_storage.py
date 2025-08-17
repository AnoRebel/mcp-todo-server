"""
File-based storage backend implementation.
"""

import json
import os
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

from appdirs import user_config_dir

from models import Task, Todo
from storage import StorageBackend


class FileStorage(StorageBackend):
    """File-based storage implementation."""

    TODO_LOCATION = os.getenv('TODO_LOCATION', user_config_dir("todos_mcp", "mcp"))

    def __init__(self, data_directory: None | str):
        data_directory = self.TODO_LOCATION
        self.data_dir = Path(data_directory)
        self.data_dir.mkdir(parents=True, exist_ok=True)

        self.todos_file = self.data_dir / "todos.json"
        self.tasks_file = self.data_dir / "tasks.json"

        # Initialize files if they don't exist
        self._ensure_files_exist()

    def _ensure_files_exist(self):
        """Ensure JSON files exist with empty arrays."""
        for file_path in [self.todos_file, self.tasks_file]:
            if not file_path.exists():
                with open(file_path, 'w') as f:
                    json.dump([], f, indent=2)

    def _read_json(self, file_path: Path) -> list[dict[str, Any]]:
        """Read JSON data from file."""
        try:
            with open(file_path) as f:
                return json.load(f)
        except (json.JSONDecodeError, FileNotFoundError):
            return []

    def _write_json(self, file_path: Path, data: list[dict[str, Any]]):
        """Write JSON data to file with atomic operation."""
        temp_file = file_path.with_suffix('.tmp')
        try:
            with open(temp_file, 'w') as f:
                json.dump(data, f, indent=2, default=str)
            temp_file.replace(file_path)  # Atomic operation
        except Exception as e:
            if temp_file.exists():
                temp_file.unlink()
            raise e

    def get_todos(self) -> list[Todo]:
        """Retrieve all todos from file."""
        data = self._read_json(self.todos_file)
        return [Todo.from_dict(item) for item in data]

    def get_tasks(self) -> list[Task]:
        """Retrieve all tasks from file."""
        data = self._read_json(self.tasks_file)
        return [Task.from_dict(item) for item in data]

    def save_todo(self, todo: Todo) -> None:
        """Save a single todo to file."""
        todos = self.get_todos()
        # Check if todo already exists (update) or add new
        existing_index = next((i for i, t in enumerate(todos) if t.id == todo.id), None)
        if existing_index is not None:
            todos[existing_index] = todo
        else:
            todos.append(todo)

        self._write_json(self.todos_file, [t.to_dict() for t in todos])

    def save_task(self, task: Task) -> None:
        """Save a single task to file."""
        tasks = self.get_tasks()
        # Check if task already exists (update) or add new
        existing_index = next((i for i, t in enumerate(tasks) if t.id == task.id), None)
        if existing_index is not None:
            tasks[existing_index] = task
        else:
            tasks.append(task)

        self._write_json(self.tasks_file, [t.to_dict() for t in tasks])

    def mark_todo_done(self, todo_id: str) -> str:
        """Mark a todo as completed."""
        todos = self.get_todos()

        for todo in todos:
            if todo.id == todo_id:
                if todo.done:
                    return f"Todo '{todo.message}' is already completed"

                todo.done = True
                todo.done_at = datetime.now().isoformat()
                self._write_json(self.todos_file, [t.to_dict() for t in todos])
                return f"Todo '{todo.message}' marked as completed"

        return f"Todo with ID {todo_id} not found"

    def mark_task_done(self, task_id: str) -> str:
        """Mark a task as completed."""
        tasks = self.get_tasks()

        for task in tasks:
            if task.id == task_id:
                if task.done:
                    return f"Task '{task.name}' is already completed"

                task.done = True
                task.done_at = datetime.now().isoformat()

                # Also mark all todos in the task as completed
                for todo in task.todos:
                    if not todo.done:
                        todo.done = True
                        todo.done_at = task.done_at

                self._write_json(self.tasks_file, [t.to_dict() for t in tasks])
                return f"Task '{task.name}' and all sub-todos marked as completed"

        return f"Task with ID {task_id} not found"

    def delete_todo(self, todo_id: str) -> str:
        """Delete a todo."""
        todos = self.get_todos()
        original_count = len(todos)
        todos = [t for t in todos if t.id != todo_id]

        if len(todos) == original_count:
            return f"Todo with ID {todo_id} not found"

        self._write_json(self.todos_file, [t.to_dict() for t in todos])
        return "Todo deleted successfully"

    def delete_task(self, task_id: str) -> str:
        """Delete a task."""
        tasks = self.get_tasks()
        original_count = len(tasks)
        deleted_task: Task | None = None

        for task in tasks:
            if task.id == task_id:
                deleted_task = task
                break

        tasks = [t for t in tasks if t.id != task_id]

        if len(tasks) == original_count:
            return f"Task with ID {task_id} not found"

        self._write_json(self.tasks_file, [t.to_dict() for t in tasks])
        return f"Task '{deleted_task.name}' deleted successfully"

    def add_todo_to_task(self, task_id: str, message: str) -> str:
        """Add a todo to a task."""
        tasks = self.get_tasks()

        for task in tasks:
            if task.id == task_id:
                new_todo = Todo(
                    id=uuid.uuid4().hex[:8],
                    message=message,
                    created_at=datetime.now().isoformat(),
                    done=False,
                    done_at=None
                )

                task.todos.append(new_todo)
                self._write_json(self.tasks_file, [t.to_dict() for t in tasks])
                return f"Todo '{message}' added to task '{task.name}'"

        return f"Task with ID {task_id} not found"

    def close(self) -> None:
        """Clean up resources (no-op for file storage)."""
        pass

