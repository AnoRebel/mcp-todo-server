"""
Command-line interface for MCP ToDo Server management.
"""

import json
from datetime import datetime

import click

from config import Config
from models import Task, Todo
from storage.database_storage import DatabaseStorage
from storage.file_storage import FileStorage


@click.group()
@click.option('--config-file', type=click.Path(exists=True), help='Configuration file path')
@click.option('--storage-type', type=click.Choice(['file', 'database']), help='Storage backend type')
@click.option('--data-dir', type=click.Path(), help='Data directory for file storage')
@click.option('--database-url', type=str, help='Database URL for database storage')
@click.pass_context
def cli(ctx, config_file, storage_type, data_dir, database_url):
    """MCP ToDo Server CLI Management Tool."""
    ctx.ensure_object(dict)

    # Load configuration
    config = Config()
    if storage_type:
        config.storage_type = storage_type
    if data_dir:
        config.data_directory = data_dir
    if database_url:
        config.database_url = database_url

    # Initialize storage
    if config.is_database_storage:
        storage = DatabaseStorage(config.database_url)
    else:
        storage = FileStorage(config.data_directory)

    ctx.obj['config'] = config
    ctx.obj['storage'] = storage


@cli.command()
@click.option('--format', 'output_format', type=click.Choice(['table', 'json']), default='table')
@click.option('--status', type=click.Choice(['all', 'open', 'done']), default='all')
@click.pass_context
def list_todos(ctx, output_format, status):
    """List todos."""
    storage = ctx.obj['storage']
    todos = storage.get_todos()

    if status == 'open':
        todos = [t for t in todos if not t.done]
    elif status == 'done':
        todos = [t for t in todos if t.done]

    if output_format == 'json':
        click.echo(json.dumps([t.to_dict() for t in todos], indent=2))
    else:
        if not todos:
            click.echo("No todos found.")
            return

        click.echo(f"{'Status':<8} {'ID':<8} {'Message':<50} {'Created':<20}")
        click.echo("-" * 86)

        for todo in todos:
            status_icon = "✅ Done" if todo.done else "⏳ Open"
            created = todo.created_at[:19].replace('T', ' ')  # Format timestamp
            message = todo.message[:47] + "..." if len(todo.message) > 50 else todo.message
            click.echo(f"{status_icon:<8} {todo.id:<8} {message:<50} {created:<20}")


@cli.command()
@click.argument('message')
@click.pass_context
def add_todo(ctx, message):
    """Add a new todo."""
    storage = ctx.obj['storage']

    import uuid

    todo = Todo(
        id=uuid.uuid4().hex[:8],
        message=message,
        created_at=datetime.now().isoformat(),
        done=False,
        done_at=None
    )

    storage.save_todo(todo)
    click.echo(f"✅ Todo added: '{message}' (ID: {todo.id})")


@cli.command()
@click.argument('todo_id')
@click.pass_context
def complete_todo(ctx, todo_id):
    """Mark a todo as completed."""
    storage = ctx.obj['storage']
    result = storage.mark_todo_done(todo_id)
    click.echo(f"✅ {result}")


@cli.command()
@click.argument('todo_id')
@click.pass_context
def delete_todo(ctx, todo_id):
    """Delete a todo."""
    storage = ctx.obj['storage']
    result = storage.delete_todo(todo_id)
    click.echo(f"🗑️ {result}")


@cli.command()
@click.option('--format', 'output_format', type=click.Choice(['table', 'json']), default='table')
@click.pass_context
def stats(ctx, output_format):
    """Show productivity statistics."""
    storage = ctx.obj['storage']
    todos = storage.get_todos()
    tasks = storage.get_tasks()

    stats_data = {
        "todos": {
            "total": len(todos),
            "completed": sum(1 for t in todos if t.done),
            "open": sum(1 for t in todos if not t.done)
        },
        "tasks": {
            "total": len(tasks),
            "completed": sum(1 for t in tasks if t.done),
            "open": sum(1 for t in tasks if not t.done)
        }
    }

    if output_format == 'json':
        click.echo(json.dumps(stats_data, indent=2))
    else:
        click.echo("📊 Productivity Statistics")
        click.echo("=" * 30)
        click.echo(f"Todos: {stats_data['todos']['completed']}/{stats_data['todos']['total']} completed")
        click.echo(f"Tasks: {stats_data['tasks']['completed']}/{stats_data['tasks']['total']} completed")

        if stats_data['todos']['total'] > 0:
            todo_rate = (stats_data['todos']['completed'] / stats_data['todos']['total']) * 100
            click.echo(f"Todo completion rate: {todo_rate:.1f}%")

        if stats_data['tasks']['total'] > 0:
            task_rate = (stats_data['tasks']['completed'] / stats_data['tasks']['total']) * 100
            click.echo(f"Task completion rate: {task_rate:.1f}%")


@cli.command()
@click.option('--backup-file', type=click.Path(), help='Backup file path')
@click.pass_context
def backup(ctx, backup_file):
    """Backup all data to JSON file."""
    storage = ctx.obj['storage']

    if not backup_file:
        from datetime import datetime
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_file = f"mcp_todo_backup_{timestamp}.json"

    todos = storage.get_todos()
    tasks = storage.get_tasks()

    backup_data = {
        "version": "1.0",
        "timestamp": datetime.now().isoformat(),
        "todos": [t.to_dict() for t in todos],
        "tasks": [t.to_dict() for t in tasks]
    }

    with open(backup_file, 'w') as f:
        json.dump(backup_data, f, indent=2)

    click.echo(f"💾 Backup saved to: {backup_file}")


@cli.command()
@click.argument('backup_file', type=click.Path(exists=True))
@click.option('--merge', is_flag=True, help='Merge with existing data instead of replacing')
@click.pass_context
def restore(ctx, backup_file, merge):
    """Restore data from JSON backup file."""
    storage = ctx.obj['storage']

    with open(backup_file) as f:
        backup_data = json.load(f)

    if not merge:
        # Clear existing data first
        click.confirm("This will replace all existing data. Continue?", abort=True)

    # Restore todos
    for todo_data in backup_data.get('todos', []):
        todo = Todo.from_dict(todo_data)
        storage.save_todo(todo)

    # Restore tasks
    for task_data in backup_data.get('tasks', []):
        task = Task.from_dict(task_data)
        storage.save_task(task)

    action = "merged" if merge else "restored"
    click.echo(f"📥 Data {action} from: {backup_file}")


@cli.command()
@click.pass_context
def server(ctx):
    """Start the MCP server."""
    config = ctx.obj['config']

    # Import and run server
    from server import TodoMCPServer

    server_instance = TodoMCPServer(config)
    click.echo("🚀 Starting MCP ToDo Server...")
    click.echo(f"   Storage: {config.storage_type}")
    click.echo(f"   Data: {config.data_directory if config.is_file_storage else config.database_url}")

    try:
        server_instance.run()
    except KeyboardInterrupt:
        click.echo("\n👋 Server stopped by user")
    except Exception as e:
        click.echo(f"❌ Server error: {e}")
        raise click.Abort()


def main():
    """Main entry point for CLI."""
    cli()


if __name__ == '__main__':
    main()
