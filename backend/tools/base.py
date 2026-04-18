"""
tools/base.py — Shared base helpers for all tools.

Provides standalone utility functions that the Tool dataclass methods
delegate to. Keeping them here means they can also be used by tool
factories that need pre-execution validation or post-result processing.
"""
from typing import Any, Dict


# Map JSON Schema type strings to their Python equivalents
_PYTHON_TYPE_MAP = {
    "string": str,
    "integer": int,
    "number": (int, float),
    "boolean": bool,
    "array": list,
    "object": dict,
}


def validate_input(schema: Dict[str, Any], args: Dict[str, Any]) -> None:
    """
    Validate that all required parameters are present and have the right type.

    Raises TypeError or ValueError with a descriptive message on failure.
    """
    required = schema.get("required", [])
    props = schema.get("properties", {})

    for key in required:
        if key not in args:
            raise TypeError(f"Missing required argument: '{key}'")

    # Type checking for non-None values
    for key, value in args.items():
        if value is None:
            continue
        prop = props.get(key, {})
        expected_type = prop.get("type")
        if expected_type:
            py_types = _PYTHON_TYPE_MAP.get(expected_type)
            if py_types and not isinstance(value, py_types):
                raise TypeError(
                    f"Argument '{key}' must be of type '{expected_type}', "
                    f"got '{type(value).__name__}'"
                )


def truncate_result(result: str, max_chars: int = -1, tool: Any = None) -> str:
    """
    Truncate a result string if it exceeds max_chars.

    Always shows head + tail so the context around the cut point is visible.

    Args:
        result: The string to potentially truncate.
        max_chars: Maximum allowed characters. Defaults to -1 (use tool limit).
        tool: Optional Tool instance; its max_result_size is used when max_chars < 0.
    """
    if max_chars < 0:
        max_chars = tool.max_result_size if tool else 100_000
    if len(result) <= max_chars:
        return result
    head = max_chars // 2
    tail = max_chars - head
    clipped = len(result) - max_chars
    return (
        result[:head]
        + f"\n... [{clipped} chars truncated] ...\n"
        + result[-tail:]
    )


def format_error(exc: Exception) -> str:
    """
    Normalise any exception into a single-line error string suitable for
    returning to the LLM so it can understand what went wrong.
    """
    return f"[{type(exc).__name__}] {exc}"
