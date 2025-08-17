"""
Production-ready MCP ToDo Server following MCP best practices.
"""

import uuid
from datetime import datetime

from mcp.server.fastmcp import FastMCP

from config import Config
from models import Task, Todo
from storage.base import StorageBackend
from storage.database_storage import DatabaseStorage
from storage.file_storage import FileStorage
from utils import format_datetime, setup_logging, validate_priority

# Initialize logging
logger = setup_logging(__name__)

class TodoMCPServer:
    """Production-ready MCP ToDo Server."""

    def __init__(self, config: Config):
        self.config = config
        self.mcp = FastMCP(
            name="Production ToDo Server",
        )

        # Initialize storage backend
        self.storage = self._init_storage()

        # Register endpoints
        self._register_tools()
        self._register_prompts()
        self._register_resources()

        logger.info(f"MCP Server initialized with {type(self.storage).__name__}")

    def _init_storage(self) -> StorageBackend:
        """Initialize storage backend based on configuration."""
        if self.config.storage_type == "database":
            return DatabaseStorage(self.config.database_url)
        else:
            return FileStorage(self.config.data_directory)

    def _register_tools(self):
        """Register all MCP tools following best practices."""

        # STANDALONE TODO TOOLS
        @self.mcp.tool()
        def add_todo(message: str) -> str:
            """
            Add a new standalone todo item.

            Creates a simple todo with automatic ID generation and timestamp.
            Best for quick tasks and reminders.

            Args:
                message: Description of the todo task

            Returns:
                Confirmation message with todo ID
            """
            try:
                todo = Todo(
                    id=uuid.uuid4().hex[:8],
                    message=message.strip(),
                    created_at=datetime.now().isoformat(),
                    done=False,
                    done_at=None
                )

                self.storage.save_todo(todo)
                logger.info(f"Created todo {todo.id}: {message}")

                return f"✅ Todo created: '{message}' (ID: {todo.id})"

            except Exception as e:
                logger.error(f"Failed to create todo: {e}")
                return f"❌ Failed to create todo: {str(e)}"

        @self.mcp.tool()
        def list_todos(status: str = "all") -> str:
            """
            List todos with filtering options.

            Provides formatted view of todos with status indicators.
            Supports filtering by completion status.

            Args:
                status: Filter by status ("all", "open", "done")

            Returns:
                Formatted list of todos
            """
            try:
                todos = self.storage.get_todos()

                if status == "open":
                    todos = [t for t in todos if not t.done]
                elif status == "done":
                    todos = [t for t in todos if t.done]

                if not todos:
                    return f"No {status} todos found."

                result = f"**{status.title()} Todos ({len(todos)}):**\n"
                for todo in sorted(todos, key=lambda x: x.created_at, reverse=True):
                    status_icon = "✅" if todo.done else "⏳"
                    created = format_datetime(todo.created_at)
                    result += f"{status_icon} ({todo.id}) {todo.message} — {created}\n"

                return result.strip()

            except Exception as e:
                logger.error(f"Failed to list todos: {e}")
                return f"❌ Failed to list todos: {str(e)}"

        @self.mcp.tool()
        def complete_todo(todo_id: str) -> str:
            """
            Mark a todo as completed.

            Updates todo status and records completion timestamp.

            Args:
                todo_id: ID of the todo to complete

            Returns:
                Confirmation message
            """
            try:
                result = self.storage.mark_todo_done(todo_id)
                logger.info(f"Completed todo {todo_id}")
                return f"✅ {result}"

            except Exception as e:
                logger.error(f"Failed to complete todo {todo_id}: {e}")
                return f"❌ Failed to complete todo: {str(e)}"

        @self.mcp.tool()
        def delete_todo(todo_id: str) -> str:
            """
            Permanently delete a todo.

            Removes todo from storage. This action cannot be undone.

            Args:
                todo_id: ID of the todo to delete

            Returns:
                Confirmation message
            """
            try:
                result = self.storage.delete_todo(todo_id)
                logger.info(f"Deleted todo {todo_id}")
                return f"🗑️ {result}"

            except Exception as e:
                logger.error(f"Failed to delete todo {todo_id}: {e}")
                return f"❌ Failed to delete todo: {str(e)}"

        # TASK MANAGEMENT TOOLS
        @self.mcp.tool()
        def create_task(
            name: str,
            description: str = "",
            priority: str = "medium",
            due_date: str = ""
        ) -> str:
            """
            Create a structured task with metadata.

            Tasks can contain multiple todos and include priority, due dates,
            and descriptions for better organization.

            Args:
                name: Task name/title
                description: Optional detailed description
                priority: Priority level (low, medium, high, urgent)
                due_date: Optional due date (YYYY-MM-DD format)

            Returns:
                Confirmation message with task details
            """
            try:
                # Validate inputs
                if not name.strip():
                    return "❌ Task name cannot be empty"

                if not validate_priority(priority):
                    return "❌ Priority must be one of: low, medium, high, urgent"

                task = Task(
                    id=uuid.uuid4().hex[:8],
                    name=name.strip(),
                    description=description.strip(),
                    priority=priority.lower(),
                    due_date=due_date.strip(),
                    todos=[],
                    created_at=datetime.now().isoformat(),
                    done=False,
                    done_at=None
                )

                self.storage.save_task(task)
                logger.info(f"Created task {task.id}: {name}")

                priority_emoji = {"low": "🔵", "medium": "🟡", "high": "🟠", "urgent": "🔴"}
                emoji = priority_emoji.get(priority, "⚪")
                due_info = f" (Due: {due_date})" if due_date else ""

                return f"📋 Task created: '{name}' {emoji} {priority.upper()}{due_info} (ID: {task.id})"

            except Exception as e:
                logger.error(f"Failed to create task: {e}")
                return f"❌ Failed to create task: {str(e)}"

        @self.mcp.tool()
        def list_tasks(status: str = "all", priority: str = "all") -> str:
            """
            List tasks with filtering and sorting.

            Provides comprehensive view of tasks with todos and metadata.
            Supports filtering by status and priority.

            Args:
                status: Filter by status ("all", "open", "done")
                priority: Filter by priority ("all", "low", "medium", "high", "urgent")

            Returns:
                Formatted list of tasks with details
            """
            try:
                tasks = self.storage.get_tasks()

                # Apply filters
                if status == "open":
                    tasks = [t for t in tasks if not t.done]
                elif status == "done":
                    tasks = [t for t in tasks if t.done]

                if priority != "all":
                    tasks = [t for t in tasks if t.priority == priority]

                if not tasks:
                    filter_desc = f"{status} tasks" + (f" with {priority} priority" if priority != "all" else "")
                    return f"No {filter_desc} found."

                # Sort by priority and creation date
                priority_order = {"urgent": 4, "high": 3, "medium": 2, "low": 1}
                tasks.sort(key=lambda x: (priority_order.get(x.priority, 0), x.created_at), reverse=True)

                result = f"**Tasks ({len(tasks)}):**\n\n"
                priority_emoji = {"low": "🔵", "medium": "🟡", "high": "🟠", "urgent": "🔴"}

                for task in tasks:
                    status_icon = "✅" if task.done else "⏳"
                    emoji = priority_emoji.get(task.priority, "⚪")
                    due_info = f" | Due: {task.due_date}" if task.due_date else ""
                    created = format_datetime(task.created_at)

                    result += f"{status_icon} **{task.name}** {emoji} {task.priority.upper()}{due_info}\n"
                    result += f"   ID: {task.id} | Created: {created}\n"

                    if task.description:
                        result += f"   📝 {task.description}\n"

                    if task.todos:
                        done_count = sum(1 for t in task.todos if t.done)
                        result += f"   📊 Todos: {done_count}/{len(task.todos)} complete\n"
                        for todo in task.todos[:3]:  # Show first 3 todos
                            todo_icon = "✅" if todo.done else "⏳"
                            result += f"      {todo_icon} {todo.message}\n"
                        if len(task.todos) > 3:
                            result += f"      ... and {len(task.todos) - 3} more\n"

                    result += "\n"

                return result.strip()

            except Exception as e:
                logger.error(f"Failed to list tasks: {e}")
                return f"❌ Failed to list tasks: {str(e)}"

        @self.mcp.tool()
        def add_task_todo(task_id: str, message: str) -> str:
            """
            Add a todo to an existing task.

            Adds a sub-todo to help break down complex tasks into smaller steps.

            Args:
                task_id: ID of the task to add todo to
                message: Description of the todo

            Returns:
                Confirmation message
            """
            try:
                if not message.strip():
                    return "❌ Todo message cannot be empty"

                result = self.storage.add_todo_to_task(task_id, message.strip())
                logger.info(f"Added todo to task {task_id}: {message}")
                return f"➕ {result}"

            except Exception as e:
                logger.error(f"Failed to add todo to task {task_id}: {e}")
                return f"❌ Failed to add todo to task: {str(e)}"

        # BULK OPERATIONS (following "tool budget" best practice)
        @self.mcp.tool()
        def bulk_task_operation(
            operation: str,
            task_ids: list[str] | None = None,
            filters: dict[str, str] | None = None
        ) -> str:
            """
            Perform bulk operations on tasks.

            Efficient way to manage multiple tasks at once. Supports filtering
            to operate on tasks matching specific criteria.

            Args:
                operation: Operation to perform ("complete", "delete", "archive")
                task_ids: Specific task IDs to operate on
                filters: Filter criteria (status, priority, etc.)

            Returns:
                Summary of operation results
            """
            try:
                if operation not in ["complete", "delete", "archive"]:
                    return "❌ Invalid operation. Use: complete, delete, or archive"

                tasks = self.storage.get_tasks()
                target_tasks = []

                # Select target tasks
                if task_ids:
                    target_tasks = [t for t in tasks if t.id in task_ids]
                elif filters:
                    target_tasks = tasks
                    if filters.get("status") == "open":
                        target_tasks = [t for t in target_tasks if not t.done]
                    if filters.get("priority"):
                        target_tasks = [t for t in target_tasks if t.priority == filters["priority"]]
                else:
                    return "❌ Must provide either task_ids or filters"

                if not target_tasks:
                    return "No tasks match the criteria"

                # Perform operation
                results = []
                for task in target_tasks:
                    try:
                        if operation == "complete":
                            self.storage.mark_task_done(task.id)
                            results.append(f"✅ {task.name}")
                        elif operation == "delete":
                            self.storage.delete_task(task.id)
                            results.append(f"🗑️ {task.name}")
                        elif operation == "archive":
                            # Archive functionality (mark as done if not already)
                            if not task.done:
                                self.storage.mark_task_done(task.id)
                            results.append(f"📦 {task.name}")
                    except Exception as e:
                        results.append(f"❌ {task.name}: {str(e)}")

                summary = f"**Bulk {operation} completed:**\n" + "\n".join(results)
                logger.info(f"Bulk {operation} performed on {len(target_tasks)} tasks")

                return summary

            except Exception as e:
                logger.error(f"Bulk operation failed: {e}")
                return f"❌ Bulk operation failed: {str(e)}"

        # ANALYTICS TOOL
        @self.mcp.tool()
        def get_productivity_stats() -> str:
            """
            Generate productivity analytics and insights.

            Provides overview of task completion rates, priority distribution,
            and productivity trends.

            Returns:
                Formatted analytics report
            """
            try:
                todos = self.storage.get_todos()
                tasks = self.storage.get_tasks()

                # Calculate statistics
                total_todos = len(todos)
                completed_todos = sum(1 for t in todos if t.done)

                total_tasks = len(tasks)
                completed_tasks = sum(1 for t in tasks if t.done)

                # Priority distribution
                priority_dist = {}
                for task in tasks:
                    priority_dist[task.priority] = priority_dist.get(task.priority, 0) + 1

                # Generate report
                report = "📊 **Productivity Dashboard**\n\n"
                report += "**Standalone Todos:**\n"
                report += f"• Total: {total_todos}\n"
                report += f"• Completed: {completed_todos}\n"
                if total_todos > 0:
                    completion_rate = (completed_todos / total_todos) * 100
                    report += f"• Completion Rate: {completion_rate:.1f}%\n"

                report += "\n**Tasks:**\n"
                report += f"• Total: {total_tasks}\n"
                report += f"• Completed: {completed_tasks}\n"
                if total_tasks > 0:
                    task_completion_rate = (completed_tasks / total_tasks) * 100
                    report += f"• Completion Rate: {task_completion_rate:.1f}%\n"

                if priority_dist:
                    report += "\n**Priority Distribution:**\n"
                    for priority, count in sorted(priority_dist.items(),
                                                key=lambda x: {"urgent": 4, "high": 3, "medium": 2, "low": 1}.get(x[0], 0),
                                                reverse=True):
                        emoji = {"low": "🔵", "medium": "🟡", "high": "🟠", "urgent": "🔴"}.get(priority, "⚪")
                        report += f"• {emoji} {priority.title()}: {count}\n"

                # Task sub-todo statistics
                total_subtodos = sum(len(task.todos) for task in tasks)
                completed_subtodos = sum(sum(1 for todo in task.todos if todo.done) for task in tasks)

                if total_subtodos > 0:
                    subtodo_rate = (completed_subtodos / total_subtodos) * 100
                    report += "\n**Task Breakdown:**\n"
                    report += f"• Total Sub-todos: {total_subtodos}\n"
                    report += f"• Completed Sub-todos: {completed_subtodos}\n"
                    report += f"• Sub-todo Completion Rate: {subtodo_rate:.1f}%\n"

                logger.info("Generated productivity stats")
                return report

            except Exception as e:
                logger.error(f"Failed to generate stats: {e}")
                return f"❌ Failed to generate statistics: {str(e)}"

    def _register_prompts(self):
        """Register MCP prompts for complex workflows."""

        @self.mcp.prompt()
        def project_planning_prompt(
            project_name: str,
            description: str = "",
            deadline: str = ""
        ) -> str:
            """
            Generate a comprehensive project planning prompt.

            Creates a structured approach to break down a project into
            manageable tasks and todos with proper prioritization.

            Args:
                project_name: Name of the project
                description: Project description and requirements
                deadline: Project deadline

            Returns:
                Structured project planning prompt
            """
            prompt = f"""
            **Project Planning Assistant**

            Please help me plan the project: "{project_name}"

            {f"Description: {description}" if description else ""}
            {f"Deadline: {deadline}" if deadline else ""}

            Based on the project details, please:

            1. **Break down the project** into 3-7 major tasks/milestones
            2. **Set priorities** using the levels: urgent, high, medium, low
            3. **Estimate timelines** for each major task
            4. **Identify dependencies** between tasks
            5. **Create sub-todos** for each major task (3-10 actionable items)
            6. **Suggest a timeline** with key milestones

            Please create the tasks and todos using the available MCP tools:
            - Use `create_task` for major milestones/phases
            - Use `add_task_todo` to break tasks into actionable steps
            - Consider realistic timelines and dependencies
            - Prioritize critical path items as "urgent" or "high"

            Format your response as a project plan with clear next steps.
            """

            return prompt

        @self.mcp.prompt()
        def daily_review_prompt() -> str:
            """
            Generate a daily productivity review prompt.

            Reviews current tasks and todos to provide insights and
            recommendations for daily planning.

            Returns:
                Daily review and planning prompt
            """
            tasks = self.storage.get_tasks()
            todos = self.storage.get_todos()

            # Get current status
            open_tasks = [t for t in tasks if not t.done]
            open_todos = [t for t in todos if not t.done]
            urgent_tasks = [t for t in open_tasks if t.priority == "urgent"]
            overdue_tasks = [t for t in open_tasks if t.due_date and t.due_date < datetime.now().date().isoformat()]

            prompt = f"""
            **Daily Productivity Review**

            Current Status:
            - Open Tasks: {len(open_tasks)}
            - Open Todos: {len(open_todos)}
            - Urgent Tasks: {len(urgent_tasks)}
            - Overdue Items: {len(overdue_tasks)}

            Please help me:

            1. **Review urgent and overdue items** - what needs immediate attention?
            2. **Plan my day** - what are the top 3-5 priorities for today?
            3. **Identify blockers** - what might prevent me from completing key tasks?
            4. **Suggest focus time** - what tasks need deep work vs quick actions?
            5. **Recommend breaks** - how should I structure my work sessions?

            Use the task and todo management tools to:
            - Get detailed views of high-priority items
            - Update priorities if needed
            - Break down complex tasks into smaller steps
            - Mark completed items as done

            End with a clear daily action plan with specific next steps.
            """

            return prompt

        @self.mcp.prompt()
        def weekly_cleanup_prompt() -> str:
            """
            Generate a weekly maintenance and cleanup prompt.

            Reviews all tasks and todos for cleanup, archiving, and optimization.

            Returns:
                Weekly maintenance prompt
            """
            return """
            **Weekly Productivity Cleanup**

            Let's review and optimize your task management system:

            1. **Completed Items Review**
               - Find all completed tasks and todos from this week
               - Archive or delete items that are no longer needed
               - Extract any lessons learned or patterns

            2. **Stale Items Cleanup**
               - Identify tasks/todos that haven't been updated in 2+ weeks
               - Decide: delete, update, or re-prioritize these items
               - Clean up duplicate or unclear items

            3. **Priority Optimization**
               - Review current priorities - do they still make sense?
               - Identify any urgent items that should be high priority
               - Look for low-priority items that can be deferred or deleted

            4. **Planning for Next Week**
               - What are the key objectives for the coming week?
               - What tasks need to be created or updated?
               - Are there any deadlines or commitments to prepare for?

            Use the productivity stats and bulk operations tools to:
            - Get overview of current state
            - Perform bulk cleanup operations
            - Reorganize priorities efficiently

            Provide a summary of cleanup actions taken and next week's focus areas.
            """

    def _register_resources(self):
        """Register MCP resources for data access."""

        @self.mcp.resource("todo/{todo_id}")
        def get_todo_details(todo_id: str) -> str:
            """Get detailed information about a specific todo."""
            try:
                todos = self.storage.get_todos()
                todo = next((t for t in todos if t.id == todo_id), None)

                if not todo:
                    return f"Todo with ID {todo_id} not found."

                status = "✅ Completed" if todo.done else "⏳ Open"
                created = format_datetime(todo.created_at)
                completed = format_datetime(todo.done_at) if todo.done_at else "N/A"

                return f"""
                **Todo Details**

                **ID:** {todo.id}
                **Message:** {todo.message}
                **Status:** {status}
                **Created:** {created}
                **Completed:** {completed}
                """

            except Exception as e:
                logger.error(f"Failed to get todo {todo_id}: {e}")
                return f"Error retrieving todo: {str(e)}"

        @self.mcp.resource("task/{task_id}")
        def get_task_details(task_id: str) -> str:
            """Get detailed information about a specific task."""
            try:
                tasks = self.storage.get_tasks()
                task = next((t for t in tasks if t.id == task_id), None)

                if not task:
                    return f"Task with ID {task_id} not found."

                status = "✅ Completed" if task.done else "⏳ Open"
                created = format_datetime(task.created_at)
                completed = format_datetime(task.done_at) if task.done_at else "N/A"
                priority_emoji = {"low": "🔵", "medium": "🟡", "high": "🟠", "urgent": "🔴"}
                emoji = priority_emoji.get(task.priority, "⚪")

                result = f"""
                **Task Details**

                **ID:** {task.id}
                **Name:** {task.name}
                **Status:** {status}
                **Priority:** {emoji} {task.priority.upper()}
                **Due Date:** {task.due_date or "Not set"}
                **Created:** {created}
                **Completed:** {completed}
                """

                if task.description:
                    result += f"\n**Description:** {task.description}"

                if task.todos:
                    done_count = sum(1 for t in task.todos if t.done)
                    result += f"\n\n**Sub-todos ({done_count}/{len(task.todos)} complete):**\n"

                    for todo in task.todos:
                        todo_status = "✅" if todo.done else "⏳"
                        todo_created = format_datetime(todo.created_at)
                        result += f"{todo_status} ({todo.id}) {todo.message} — {todo_created}\n"

                return result

            except Exception as e:
                logger.error(f"Failed to get task {task_id}: {e}")
                return f"Error retrieving task: {str(e)}"

    def run(self):
        """Start the MCP server."""
        logger.info("Starting MCP Todo Server...")
        try:
            self.mcp.run()
        except KeyboardInterrupt:
            logger.info("Server shutdown requested")
        except Exception as e:
            logger.error(f"Server error: {e}")
            raise
        finally:
            self.storage.close()
            logger.info("MCP Todo Server stopped")


def main():
    """Main entry point."""
    config = Config()
    server = TodoMCPServer(config)
    server.run()


if __name__ == "__main__":
    main()
