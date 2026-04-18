"""
Glob tool — find files by name/wildcard pattern.
"""
from pathlib import Path
from typing import Any, Dict

from backend.tools.base import format_error, truncate_result
from backend.constants import Tool


def _create_glob_tool() -> Tool:
    name = "glob"

    description = """Find files by name pattern or wildcard (glob).

Use this when you need to:
- Find all files matching a naming pattern (*.py, *.ts, *.json)
- List all files in a directory with a certain extension
- Search for files by partial name

The search is recursive by default within the specified directory.
Results are limited to 100 files unless you specify a more specific pattern.

Parameters:
  - pattern: The glob pattern to match (e.g. "*.py", "src/**/*.ts", "**/test*.js")
  - path: The directory to search in. Defaults to the workspace root.
"""

    parameters = {
        "type": "object",
        "properties": {
            "pattern": {
                "type": "string",
                "description": "Glob pattern to match files (e.g. '*.py', 'src/**/*.ts', '**/test*.js')."
            },
            "path": {
                "type": "string",
                "description": "Directory to search in. Defaults to the workspace root."
            },
        },
        "required": ["pattern"]
    }

    def execute(pattern: str, path: str = None, **kwargs) -> str:
        try:
            import os
            from pathlib import Path

            base = Path(path) if path else Path.cwd()
            # Convert glob pattern to pathlib glob
            matches = list(base.glob(pattern))
            # Filter to files only
            files = [m for m in matches if m.is_file()]

            if not files:
                return "No files found."

            # Limit to 100 results
            if len(files) > 100:
                files = files[:100]
                truncated = True
            else:
                truncated = False

            lines = [str(f.relative_to(base)) for f in files]
            result = f"Found {len(files)} file(s):\n" + "\n".join(lines)
            if truncated:
                result += "\n(Results truncated to 100 files)"
            return result
        except Exception as e:
            return format_error(e)

    return Tool(
        name=name,
        description=description,
        parameters={
            "type": "object",
            "properties": {
                "pattern": {
                    "type": "string",
                    "description": "Glob pattern to match files (e.g. '*.py', 'src/**/*.ts', '**/test*.js')."
                },
                "path": {
                    "type": "string",
                    "description": "Directory to search in. Defaults to the workspace root."
                },
            },
            "required": ["pattern"]
        },
        input_schema_extra={},
        strict=True,
        max_result_size=100000,
        execute=execute,
    )


_glob_tool = _create_glob_tool()


def create_glob_tool() -> Tool:
    return _glob_tool
