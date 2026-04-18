"""
Sleep tool — pause for a specified number of seconds.
"""
import time
from backend.constants import Tool


def _create_sleep_tool() -> Tool:
    name = "sleep"

    description = """Pause execution for a specified number of seconds.

Use this when you need to:
- Wait for a background process to complete
- Delay an action (e.g. retry after a delay)
- Simulate thinking time for demo purposes

Parameters:
  - seconds: Number of seconds to sleep (integer, max 300)
"""

    parameters = {
        "type": "object",
        "properties": {
            "seconds": {
                "type": "integer",
                "description": "Number of seconds to pause. Max: 300."
            },
        },
        "required": ["seconds"]
    }

    def execute(seconds: int, **kwargs) -> str:
        import time
        n = max(1, min(int(seconds), 300))
        time.sleep(n)
        return f"Slept for {n} second(s)."

    return Tool(
        name=name,
        description=description,
        parameters=parameters,
        input_schema_extra={},
        strict=True,
        max_result_size=1000,
        execute=execute,
    )


_sleep_tool = _create_sleep_tool()


def create_sleep_tool() -> Tool:
    return _sleep_tool
