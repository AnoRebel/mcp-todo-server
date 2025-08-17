"""
Tests for data models.
"""


from models import Task, Todo


class TestTodoModel:
    """Test Todo model functionality."""

    def test_todo_creation(self):
        """Test creating a todo."""
        todo = Todo(
            id="test123",
            message="Test todo",
            created_at="2024-01-01T12:00:00",
            done=False,
            done_at=None
        )

        assert todo.id == "test123"
        assert todo.message == "Test todo"
        assert not todo.done
        assert todo.done_at is None

    def test_todo_serialization(self):
        """Test todo to_dict and from_dict."""
        todo = Todo(
            id="test123",
            message="Test todo",
            created_at="2024-01-01T12:00:00",
            done=True,
            done_at="2024-01-01T13:00:00"
        )

        # Test to_dict
        data = todo.to_dict()
        expected_keys = {"id", "message", "created_at", "done", "done_at"}
        assert set(data.keys()) == expected_keys

        # Test from_dict
        reconstructed = Todo.from_dict(data)
        assert reconstructed.id == todo.id
        assert reconstructed.message == todo.message
        assert reconstructed.done == todo.done
        assert reconstructed.done_at == todo.done_at


class TestTaskModel:
    """Test Task model functionality."""

    def test_task_creation(self):
        """Test creating a task."""
        task = Task(
            id="task123",
            name="Test task",
            description="Test description",
            priority="high",
            due_date="2024-12-31",
            todos=[],
            created_at="2024-01-01T12:00:00",
            done=False,
            done_at=None
        )

        assert task.id == "task123"
        assert task.name == "Test task"
        assert task.priority == "high"
        assert task.due_date == "2024-12-31"
        assert len(task.todos) == 0

    def test_completion_rate(self):
        """Test task completion rate calculation."""
        todo1 = Todo("1", "Todo 1", "2024-01-01T12:00:00", True, "2024-01-01T13:00:00")
        todo2 = Todo("2", "Todo 2", "2024-01-01T12:00:00", False, None)
        todo3 = Todo("3", "Todo 3", "2024-01-01T12:00:00", True, "2024-01-01T14:00:00")

        task = Task(
            id="task123",
            name="Test task",
            description="",
            priority="medium",
            due_date="",
            todos=[todo1, todo2, todo3],
            created_at="2024-01-01T12:00:00",
            done=False,
            done_at=None
        )

        assert task.completion_rate == 2/3  # 2 out of 3 todos completed

    def test_task_serialization(self):
        """Test task serialization with todos."""
        todo = Todo("1", "Todo 1", "2024-01-01T12:00:00", False, None)
        task = Task(
            id="task123",
            name="Test task",
            description="Test description",
            priority="high",
            due_date="2024-12-31",
            todos=[todo],
            created_at="2024-01-01T12:00:00",
            done=False,
            done_at=None
        )

        # Test to_dict
        data = task.to_dict()
        assert data["todos"][0]["id"] == "1"

        # Test from_dict
        reconstructed = Task.from_dict(data)
        assert len(reconstructed.todos) == 1
        assert reconstructed.todos[0].id == "1"
