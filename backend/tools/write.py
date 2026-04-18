import os
from ..constants import Tool
from .base import validate_input, truncate_result, format_error


def create_write_tool(workspace_dir: str) -> Tool:
    def execute(file_path: str, content: str) -> str:
        full_path = os.path.abspath(os.path.join(workspace_dir, file_path))
        os.makedirs(os.path.dirname(full_path) or '.', exist_ok=True)
        with open(full_path, 'w', encoding='utf-8') as f:
            f.write(content)
        return f"Successfully wrote {len(content)} characters to {file_path}"

    def _validate(args):
        validate_input(_PARAM_SCHEMA, args)

    def _truncate(result):
        return truncate_result(result, tool=tool)

    def _format_error(exc):
        return format_error(exc)

    tool = Tool(
        name="write",
        description=(
            "Create a new file or completely overwrite an existing file with the "
            "given content. Use this when creating new files or replacing entire files. "
            "For partial edits use the 'edit' tool. The file is created relative to the "
            "workspace root."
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
                "Destination path for the file. Created relative to the workspace root. "
                "Parent directories are created automatically."
            ),
        },
        "content": {
            "type": "string",
            "description": "Full file content to write. Will replace the entire existing file if it exists.",
        },
    },
    "required": ["file_path", "content"],
}
