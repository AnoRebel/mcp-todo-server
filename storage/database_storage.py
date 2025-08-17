"""
Database-based storage backend implementation.
"""

import os
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime

from appdirs import user_config_dir

from models import Task, Todo
from storage import StorageBackend


class DatabaseStorage(StorageBackend):
    """Database-based storage implementation using SQLite."""

    TODO_LOCATION = os.getenv('TODO_LOCATION', user_config_dir("todos_mcp", "mcp") + "/todos_mcp.db")

    def __init__(self, database_url: None | str):
        # For SQLite, database_url would be like "sqlite:///path/to/db.sqlite"
        database_url = self.TODO_LOCATION
        if database_url.startswith("sqlite:///"):
            self.db_path = database_url[10:]  # Remove "sqlite:///"
        else:
            self.db_path = database_url

        self._init_database()

    def _init_database(self):
        """Initialize database schema."""
        with self._get_connection() as conn:
            # Create todos table
            conn.execute("""
                CREATE TABLE IF NOT EXISTS todos (
                    id TEXT PRIMARY KEY,
                    message TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    done BOOLEAN NOT NULL DEFAULT FALSE,
                    done_at TEXT,
                    task_id TEXT,
                    FOREIGN KEY (task_id) REFERENCES tasks (id) ON DELETE CASCADE
                )
            """)

            # Create tasks table
            conn.execute("""
                CREATE TABLE IF NOT EXISTS tasks (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    description TEXT,
                    priority TEXT NOT NULL DEFAULT 'medium',
                    due_date TEXT,
                    created_at TEXT NOT NULL,
                    done BOOLEAN NOT NULL DEFAULT FALSE,
                    done_at TEXT
                )
            """)

            # Create indexes for better performance
            conn.execute("CREATE INDEX IF NOT EXISTS idx_todos_task_id ON todos(task_id)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_todos_done ON todos(done)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_tasks_done ON tasks(done)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_tasks_priority ON tasks(priority)")

            conn.commit()

    @contextmanager
    def _get_connection(self):
        """Get database connection with proper error handling."""
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row  # Enable dict-like access
        try:
            yield conn
        finally:
            conn.close()

    def get_todos(self) -> list[Todo]:
        """Retrieve all standalone todos from database."""
        with self._get_connection() as conn:
            cursor = conn.execute("""
                SELECT id, message, created_at, done, done_at
                FROM todos
                WHERE task_id IS NULL
                ORDER BY created_at DESC
            """)

            todos = []
            for row in cursor.fetchall():
                todos.append(Todo(
                    id=row['id'],
                    message=row['message'],
                    created_at=row['created_at'],
                    done=bool(row['done']),
                    done_at=row['done_at']
                ))

            return todos

    def get_tasks(self) -> list[Task]:
        """Retrieve all tasks with their todos from database."""
        with self._get_connection() as conn:
            # Get all tasks
            cursor = conn.execute("""
                SELECT id, name, description, priority, due_date,
                       created_at, done, done_at
                FROM tasks
                ORDER BY created_at DESC
            """)

            tasks = []
            for row in cursor.fetchall():
                task = Task(
                    id=row['id'],
                    name=row['name'],
                    description=row['description'],
                    priority=row['priority'],
                    due_date=row['due_date'] or "",
                    created_at=row['created_at'],
                    done=bool(row['done']),
                    done_at=row['done_at'],
                    todos=[]
                )

                # Get todos for this task
                todo_cursor = conn.execute("""
                    SELECT id, message, created_at, done, done_at
                    FROM todos
                    WHERE task_id = ?
                    ORDER BY created_at ASC
                """, (task.id,))

                for todo_row in todo_cursor.fetchall():
                    task.todos.append(Todo(
                        id=todo_row['id'],
                        message=todo_row['message'],
                        created_at=todo_row['created_at'],
                        done=bool(todo_row['done']),
                        done_at=todo_row['done_at']
                    ))

                tasks.append(task)

            return tasks

    def save_todo(self, todo: Todo) -> None:
        """Save a standalone todo to database."""
        with self._get_connection() as conn:
            conn.execute("""
                INSERT OR REPLACE INTO todos
                (id, message, created_at, done, done_at, task_id)
                VALUES (?, ?, ?, ?, ?, NULL)
            """, (
                todo.id, todo.message, todo.created_at,
                todo.done, todo.done_at
            ))
            conn.commit()

    def save_task(self, task: Task) -> None:
        """Save a task and its todos to database."""
        with self._get_connection() as conn:
            # Save the task
            conn.execute("""
                INSERT OR REPLACE INTO tasks
                (id, name, description, priority, due_date, created_at, done, done_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                task.id, task.name, task.description, task.priority,
                task.due_date, task.created_at, task.done, task.done_at
            ))

            # Save todos belonging to this task
            for todo in task.todos:
                conn.execute("""
                    INSERT OR REPLACE INTO todos
                    (id, message, created_at, done, done_at, task_id)
                    VALUES (?, ?, ?, ?, ?, ?)
                """, (
                    todo.id, todo.message, todo.created_at,
                    todo.done, todo.done_at, task.id
                ))

            conn.commit()

    def mark_todo_done(self, todo_id: str) -> str:
        """Mark a todo as completed."""
        with self._get_connection() as conn:
            # Check if todo exists and get its current state
            cursor = conn.execute("""
                SELECT message, done FROM todos WHERE id = ?
            """, (todo_id,))

            row = cursor.fetchone()
            if not row:
                return f"Todo with ID {todo_id} not found"

            if row['done']:
                return f"Todo '{row['message']}' is already completed"

            # Mark as done
            now = datetime.now().isoformat()
            conn.execute("""
                UPDATE todos
                SET done = TRUE, done_at = ?
                WHERE id = ?
            """, (now, todo_id))

            conn.commit()
            return f"Todo '{row['message']}' marked as completed"

    def mark_task_done(self, task_id: str) -> str:
        """Mark a task and all its todos as completed."""
        with self._get_connection() as conn:
            # Check if task exists and get its current state
            cursor = conn.execute("""
                SELECT name, done FROM tasks WHERE id = ?
            """, (task_id,))

            row = cursor.fetchone()
            if not row:
                return f"Task with ID {task_id} not found"

            if row['done']:
                return f"Task '{row['name']}' is already completed"

            # Mark task and all its todos as done
            now = datetime.now().isoformat()

            conn.execute("""
                UPDATE tasks
                SET done = TRUE, done_at = ?
                WHERE id = ?
            """, (now, task_id))

            conn.execute("""
                UPDATE todos
                SET done = TRUE, done_at = ?
                WHERE task_id = ? AND done = FALSE
            """, (now, task_id))

            conn.commit()
            return f"Task '{row['name']}' and all sub-todos marked as completed"

    def delete_todo(self, todo_id: str) -> str:
        """Delete a todo from database."""
        with self._get_connection() as conn:
            cursor = conn.execute("SELECT message FROM todos WHERE id = ?", (todo_id,))
            row = cursor.fetchone()

            if not row:
                return f"Todo with ID {todo_id} not found"

            conn.execute("DELETE FROM todos WHERE id = ?", (todo_id,))
            conn.commit()

            return f"Todo '{row['message']}' deleted successfully"

    def delete_task(self, task_id: str) -> str:
        """Delete a task and all its todos from database."""
        with self._get_connection() as conn:
            cursor = conn.execute("SELECT name FROM tasks WHERE id = ?", (task_id,))
            row = cursor.fetchone()

            if not row:
                return f"Task with ID {task_id} not found"

            # Delete task (todos will be deleted by CASCADE)
            conn.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
            conn.commit()

            return f"Task '{row['name']}' deleted successfully"

    def add_todo_to_task(self, task_id: str, message: str) -> str:
        """Add a todo to an existing task."""
        with self._get_connection() as conn:
            # Check if task exists
            cursor = conn.execute("SELECT name FROM tasks WHERE id = ?", (task_id,))
            row = cursor.fetchone()

            if not row:
                return f"Task with ID {task_id} not found"

            # Create and save the new todo
            new_todo = Todo(
                id=uuid.uuid4().hex[:8],
                message=message,
                created_at=datetime.now().isoformat(),
                done=False,
                done_at=None
            )

            conn.execute("""
                INSERT INTO todos
                (id, message, created_at, done, done_at, task_id)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                new_todo.id, new_todo.message, new_todo.created_at,
                new_todo.done, new_todo.done_at, task_id
            ))

            conn.commit()
            return f"Todo '{message}' added to task '{row['name']}'"

    def close(self) -> None:
        """Clean up database resources."""
        # For SQLite, connections are closed automatically
        # This method is here for compatibility with the interface
        pass


# Additional database backends can be added here (PostgreSQL, MySQL, etc.)

class PostgreSQLStorage(StorageBackend):
    """PostgreSQL-based storage implementation (example)."""

    def __init__(self, database_url: str):
        """
        Initialize PostgreSQL connection.
        database_url format: postgresql://user:password@host:port/database
        """
        # This would require psycopg2 or asyncpg
        # Implementation would be similar to SQLite but with PostgreSQL-specific syntax
        raise NotImplementedError("PostgreSQL storage not yet implemented")

    # ... implement all abstract methods similar to DatabaseStorage

