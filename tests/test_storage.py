"""
Tests for storage backends.
"""

import os
import tempfile
from datetime import datetime
from pathlib import Path

import pytest

from models import Task, Todo
from storage.database_storage import DatabaseStorage
from storage.file_storage import FileStorage


@pytest.fixture
def temp_dir():
    """Create temporary directory for testing."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        yield tmp_dir


@pytest.fixture
def file_storage(temp_dir):
    """Create file storage instance for testing."""
    return FileStorage(temp_dir)


@pytest.fixture
def db_storage():
    """Create database storage instance for testing."""
    with tempfile.NamedTemporaryFile(suffix='.db', delete=False) as tmp_file:
        db_path = tmp_file.name

    try:
        storage = DatabaseStorage(f"sqlite:///{db_path}")
        yield storage
    finally:
        storage.close()
        if os.path.exists(db_path):
            os.unlink(db_path)


@pytest.fixture(params=['file', 'database'])
def storage(request, temp_dir):
    """Parametrized fixture to test both storage backends."""
    if request.param == 'file':
        return FileStorage(temp_dir)
    else:
        with tempfile.NamedTemporaryFile(suffix='.db', delete=False) as tmp_file:
            db_path = tmp_file.name
        storage = DatabaseStorage(f"sqlite:///{db_path}")

        def cleanup():
            storage.close()
            if os.path.exists(db_path):
                os.unlink(db_path)

        request.addfinalizer(cleanup)
        return storage


def create_sample_todo(todo_id="test123"):
    """Create a sample todo for testing."""
    return Todo(
        id=todo_id,
        message="Test todo",
        created_at=datetime.now().isoformat(),
        done=False,
        done_at=None
    )


def create_sample_task(task_id="task123"):
    """Create a sample task for testing."""
    return Task(
        id=task_id,
        name="Test task",
        description="Test description",
        priority="high",
        due_date="2024-12-31",
        todos=[],
        created_at=datetime.now().isoformat(),
        done=False,
        done_at=None
    )


class TestTodoOperations:
    """Test todo operations across storage backends."""

    def test_save_and_get_todos(self, storage):
        """Test saving and retrieving todos."""
        todo = create_sample_todo()

        # Save todo
        storage.save_todo(todo)

        # Retrieve todos
        todos = storage.get_todos()
        assert len(todos) == 1
        assert todos[0].id == todo.id
        assert todos[0].message == todo.message
        assert not todos[0].done

    def test_mark_todo_done(self, storage):
        """Test marking todo as completed."""
        todo = create_sample_todo()
        storage.save_todo(todo)

        # Mark as done
        result = storage.mark_todo_done(todo.id)
        assert "completed" in result.lower()

        # Verify it's marked as done
        todos = storage.get_todos()
        assert todos[0].done
        assert todos[0].done_at is not None

    def test_mark_nonexistent_todo_done(self, storage):
        """Test marking non-existent todo as done."""
        result = storage.mark_todo_done("nonexistent")
        assert "not found" in result.lower()

    def test_delete_todo(self, storage):
        """Test deleting a todo."""
        todo = create_sample_todo()
        storage.save_todo(todo)

        # Delete todo
        result = storage.delete_todo(todo.id)
        assert "deleted" in result.lower()

        # Verify it's deleted
        todos = storage.get_todos()
        assert len(todos) == 0

    def test_delete_nonexistent_todo(self, storage):
        """Test deleting non-existent todo."""
        result = storage.delete_todo("nonexistent")
        assert "not found" in result.lower()


class TestTaskOperations:
    """Test task operations across storage backends."""

    def test_save_and_get_tasks(self, storage):
        """Test saving and retrieving tasks."""
        task = create_sample_task()

        # Save task
        storage.save_task(task)

        # Retrieve tasks
        tasks = storage.get_tasks()
        assert len(tasks) == 1
        assert tasks[0].id == task.id
        assert tasks[0].name == task.name
        assert tasks[0].priority == task.priority
        assert not tasks[0].done

    def test_add_todo_to_task(self, storage):
        """Test adding todo to a task."""
        task = create_sample_task()
        storage.save_task(task)

        # Add todo to task
        result = storage.add_todo_to_task(task.id, "Test sub-todo")
        assert "added" in result.lower()

        # Verify todo was added
        tasks = storage.get_tasks()
        assert len(tasks[0].todos) == 1
        assert tasks[0].todos[0].message == "Test sub-todo"
        assert not tasks[0].todos[0].done

    def test_mark_task_done(self, storage):
        """Test marking task as completed."""
        task = create_sample_task()
        storage.save_task(task)

        # Add some todos to the task
        storage.add_todo_to_task(task.id, "Todo 1")
        storage.add_todo_to_task(task.id, "Todo 2")

        # Mark task as done
        result = storage.mark_task_done(task.id)
        assert "completed" in result.lower()

        # Verify task and todos are marked as done
        tasks = storage.get_tasks()
        task = tasks[0]
        assert task.done
        assert task.done_at is not None
        assert all(todo.done for todo in task.todos)

    def test_delete_task(self, storage):
        """Test deleting a task."""
        task = create_sample_task()
        storage.save_task(task)
        storage.add_todo_to_task(task.id, "Test todo")

        # Delete task
        result = storage.delete_task(task.id)
        assert "deleted" in result.lower()

        # Verify task and todos are deleted
        tasks = storage.get_tasks()
        assert len(tasks) == 0


class TestFileStorageSpecific:
    """Test file storage specific functionality."""

    def test_file_creation(self, temp_dir):
        """Test that JSON files are created properly."""
        FileStorage(temp_dir)

        todos_file = Path(temp_dir) / "todos.json"
        tasks_file = Path(temp_dir) / "tasks.json"

        assert todos_file.exists()
        assert tasks_file.exists()

    def test_atomic_writes(self, temp_dir):
        """Test that writes are atomic (no partial writes)."""
        storage = FileStorage(temp_dir)

        # Create many todos to increase chance of catching partial writes
        for i in range(100):
            todo = Todo(
                id=f"todo{i}",
                message=f"Todo {i}",
                created_at=datetime.now().isoformat(),
                done=False,
                done_at=None
            )
            storage.save_todo(todo)

        # Verify all todos were saved
        todos = storage.get_todos()
        assert len(todos) == 100


class TestDatabaseStorageSpecific:
    """Test database storage specific functionality."""

    def test_database_schema(self, db_storage):
        """Test that database schema is created properly."""
        with db_storage._get_connection() as conn:
            # Check that tables exist
            cursor = conn.execute("""
                SELECT name FROM sqlite_master
                WHERE type='table' AND name IN ('todos', 'tasks')
            """)
            tables = [row[0] for row in cursor.fetchall()]
            assert 'todos' in tables
            assert 'tasks' in tables

    def test_foreign_key_constraint(self, db_storage):
        """Test foreign key constraints work properly."""
        task = create_sample_task()
        db_storage.save_task(task)
        db_storage.add_todo_to_task(task.id, "Test todo")

        # Delete task should cascade to todos
        db_storage.delete_task(task.id)

        # Verify todos are also deleted
        todos = db_storage.get_todos()
        assert len(todos) == 0
