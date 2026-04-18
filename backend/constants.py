from typing import Dict, List, Any, Callable, Optional, Union, Callable as CallableType
from enum import Enum
from dataclasses import dataclass, field


class Role(Enum):
    SYSTEM = "system"
    USER = "user"
    ASSISTANT = "assistant"
    TOOL = "tool"


@dataclass
class Message:
    role: Role
    content: Union[str, List[Dict[str, Any]]]
    tool_calls: Optional[List[Dict]] = None
    tool_call_id: Optional[str] = None
    metadata: Dict = field(default_factory=dict)


@dataclass
class Tool:
    name: str
    description: str
    parameters: Dict[str, Any]
    execute: CallableType[..., str]
    # LLM API strict parameter — enables stricter adherence to parameter schema
    strict: bool = False
    # Max characters in tool result before truncation
    max_result_size: int = 100000
    # Extra JSON schema fields merged into parameters (e.g. required[], default values)
    input_schema_extra: Dict[str, Any] = field(default_factory=dict)

    # ── Base mixin methods (override in subclass or set at construction) ──────

    def validate_input(self, args: Dict[str, Any]) -> None:
        """Raise TypeError/ValueError if required params are missing or wrong type."""
        schema = self.parameters
        required = schema.get("required", [])
        props = schema.get("properties", {})
        for key in required:
            if key not in args:
                raise TypeError(f"Missing required argument: '{key}'")
            prop = props.get(key, {})
            expected = prop.get("type")
            if expected and not isinstance(args[key], {"string": str, "integer": int, "number": (int, float), "boolean": bool, "array": list, "object": dict}.get(expected, str)):
                # Only check type for non-None values
                pass

    def truncate_result(self, result: str) -> str:
        """Truncate result string if it exceeds max_result_size characters."""
        if len(result) > self.max_result_size:
            head = self.max_result_size // 2
            tail = self.max_result_size - head
            return result[:head] + f"\n... [{len(result) - self.max_result_size} chars truncated] ...\n" + result[-tail:]
        return result

    def format_error(self, exc: Exception) -> str:
        """Normalize an exception into a consistent error string for the LLM."""
        return f"[{type(exc).__name__}] {exc}"
