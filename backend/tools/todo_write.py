"""
TodoWrite tool — write a todo item to a local .todos file.
"""
import json
import uuid
from pathlib import Path
from datetime import datetime

from backend.tools.base import format_error
from backend.constants import Tool


_TODO_FILE = ".hiharness_todos.json"


def _create_todo_write_tool() -> Tool:
    name = "todo_write"

    description = """Write or update a todo item in a local todo list.

Use this to track tasks and action items during a session.
Each todo has an id, content, status, and optional priority.
Stored in .hiharness_todos.json in the workspace root.

Parameters:
  - content: The todo text/description
  - status: "in_progress" or "completed" (default: "in_progress")
  - priority: "high", "medium", "low" (default: "medium")
"""

    parameters = {
        "type": "object",
        "properties": {
            "content": {
                "type": "string",
                "description": "The todo item description."
            },
            "status": {
                "type": "string",
                "enum": ["in_progress", "completed"],
                "description": "Todo status. Default: 'in_progress'."
            },
            "priority": {
                "type": "string",
                "enum": ["high", "medium", "low"],
                "description": "Priority level. Default: 'medium'."
            },
        },
        "required": ["content"]
    }

    def execute(
        content: str,
        status: str = "in_progress",
        priority: str = "medium",
        **kwargs
    ) -> str:
        try:
            todo_path = Path.cwd() / _TODO_FILE
            todos = []
            if todo_path.exists():
                try:
                    todos = json.loads(todo_path.read_text())
                except Exception:
                    todos = []

            item = {
                "id": str(uuid.uuid4())[:8],
                "content": content,
                "status": status,
                "priority": priority,
                "created": datetime.now().isoformat(),
            }
            todos.append(item)

            todo_path.write_text(json.dumps(todos, indent=2, ensure_ascii=False))
            return (f"Todo added: [{item['id']}] ({priority}) {content}\n"
                    f"Status: {status} — saved to {todo_path}")
        except Exception as e:
            return format_error(e)

    return Tool(
        name=name,
        description=description,
        parameters=parameters,
        input_schema_extra={},
        strict=True,
        max_result_size=50000,
        execute=execute,
    )


_todo_write_tool = _create_todo_write_tool()


def create_todo_write_tool() -> Tool:
    return _todo_write_tool
