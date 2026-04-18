import os
from ..constants import Tool
from .base import validate_input, truncate_result, format_error


def create_edit_tool() -> Tool:
    def execute(file_path: str, old_string: str, new_string: str) -> str:
        full_path = os.path.abspath(file_path)
        with open(full_path, 'r', encoding='utf-8') as f:
            content = f.read()

        if old_string not in content:
            return f"Error: old_string not found in file. Use read tool to check exact content."

        occurrences = content.count(old_string)
        if occurrences > 1:
            return f"Error: old_string appears {occurrences} times. Must be unique for safety."

        new_content = content.replace(old_string, new_string, 1)
        with open(full_path, 'w', encoding='utf-8') as f:
            f.write(new_content)

        return f"Successfully edited {file_path} ({len(new_string) - len(old_string)} more chars added)"

    def _validate(args):
        validate_input(_PARAM_SCHEMA, args)

    def _truncate(result):
        return truncate_result(result, tool=tool)

    def _format_error(exc):
        return format_error(exc)

    tool = Tool(
        name="edit",
        description=(
            "Precisely replace a substring within an existing file. "
            "The old_string must match the file content exactly (copy it verbatim from "
            "the read output, including whitespace and line breaks). "
            "If old_string appears more than once the edit is rejected for safety; "
            "use more surrounding context to make the match unique. "
            "Read the file first to confirm the exact text before editing."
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
            "description": "Absolute or relative path to the file to edit.",
        },
        "old_string": {
            "type": "string",
            "description": (
                "Exact substring to replace — must match the file content byte-for-byte. "
                "Copy directly from the read output. Do not include line numbers. "
                "Surrounding context helps disambiguate repeated patterns."
            ),
        },
        "new_string": {
            "type": "string",
            "description": (
                "Replacement text. To delete content, supply an empty string. "
                "To insert without deleting, set old_string to the surrounding text "
                "you want to keep on both sides of the insertion point."
            ),
        },
    },
    "required": ["file_path", "old_string", "new_string"],
}
