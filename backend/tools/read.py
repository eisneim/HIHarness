import os
from ..constants import Tool
from .base import validate_input, truncate_result, format_error


def create_read_tool() -> Tool:
    def execute(file_path: str, offset: int = 0, limit: int = 2000) -> str:
        full_path = os.path.abspath(os.path.join(os.getcwd(), file_path))
        with open(full_path, 'r', encoding='utf-8') as f:
            lines = f.readlines()
        start = offset
        end = min(offset + limit, len(lines))
        selected_lines = lines[start:end]
        numbered = []
        for i, line in enumerate(selected_lines, start=start + 1):
            numbered.append(f"{i:4d}|{line}")
        return "".join(numbered)

    def _validate(args):
        validate_input(_PARAM_SCHEMA, args)

    def _truncate(result):
        return truncate_result(result, tool=tool)

    def _format_error(exc):
        return format_error(exc)

    tool = Tool(
        name="read",
        description=(
            "Read the contents of a file, returning line-by-line output with "
            "1-indexed line numbers. Use offset and limit to page through large files. "
            "Always read before editing so you know the exact content."
        ),
        strict=True,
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
        "file_path": {
            "type": "string",
            "description": (
                "Absolute or relative path to the file to read. Relative paths are "
                "resolved from the current working directory."
            ),
        },
        "offset": {
            "type": "integer",
            "description": "0-indexed line number to start reading from. Use this to skip header lines or page through large files.",
            "default": 0,
        },
        "limit": {
            "type": "integer",
            "description": "Maximum number of lines to return. Set a smaller limit to avoid huge outputs from log/binary files.",
            "default": 2000,
        },
    },
    "required": ["file_path"],
}
