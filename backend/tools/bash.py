import os
import re
import subprocess
from typing import List, Optional
from ..constants import Tool
from .base import validate_input, truncate_result, format_error


def create_bash_tool(
    allowed_commands: Optional[List[str]] = None,
    cwd: Optional[str] = None,
) -> Tool:
    def execute(command: str, timeout: int = 30) -> str:
        dangerous_patterns = [
            r'rm\s+-rf\s+/',
            r'>\s*/etc/',
            r'curl.*\|.*sh',
            r'wget.*\|.*sh',
            r'sudo.*rm',
        ]
        for pattern in dangerous_patterns:
            if re.search(pattern, command, re.IGNORECASE):
                return f"Blocked: Command matches dangerous pattern: {pattern}"

        if allowed_commands:
            cmd_base = command.split()[0]
            if cmd_base not in allowed_commands:
                return f"Blocked: Command '{cmd_base}' not in allowed list"

        result = subprocess.run(
            command,
            shell=True,
            capture_output=True,
            text=True,
            timeout=timeout,
            cwd=cwd or os.getcwd()
        )

        output = result.stdout
        if result.stderr:
            output += f"\n[stderr]: {result.stderr}"
        if result.returncode != 0:
            output += f"\n[exit code]: {result.returncode}"

        return output

    def _validate(args):
        validate_input(_PARAM_SCHEMA, args)

    def _truncate(result):
        return truncate_result(result, tool=tool)

    def _format_error(exc):
        return format_error(exc)

    tool = Tool(
        name="bash",
        description=(
            "Execute a shell command in the workspace directory. "
            "Use for git operations, running scripts, installing packages, "
            "and any file-system operations that are cumbersome to express with "
            "the read/write/edit tools. Dangerous commands (rm -rf /, piping to sh) "
            "are blocked automatically. Set a higher timeout for long-running tasks."
        ),
        strict=False,          # command shape is unpredictable; don't enforce strict
        max_result_size=100_000,
        parameters=_PARAM_SCHEMA,
        execute=execute,
    )
    tool.validate_input = _validate      # type: ignore[assignment]
    tool.truncate_result = _truncate     # type: ignore[assignment]
    tool.format_error = _format_error     # type: ignore[assignment]
    return tool


_PARAM_SCHEMA = {
    "type": "object",
    "properties": {
        "command": {
            "type": "string",
            "description": (
                "Shell command to execute. Use '&&' to chain commands, "
                "'cd <dir> && <cmd>' to change directory first. "
                "Example: 'git status && git log --oneline -5'"
            ),
        },
        "timeout": {
            "type": "integer",
            "description": (
                "Maximum time in seconds before the command is killed. "
                "Increase for compilation, network requests, or data processing. "
                "Defaults to 30 seconds."
            ),
            "default": 30,
        },
    },
    "required": ["command"],
}
