"""
Convert MCP tools to our Tool format (matching constants.Tool).
"""
import asyncio
from typing import Any, Dict, List

from ..constants import Tool


def normalize_name(name: str) -> str:
    """
    Normalize a name to be compatible with API constraints.
    Replaces any non-alphanumeric chars (except _) with underscores.
    """
    return "".join(c if c.isalnum() or c == "_" else "_" for c in name)


def mcp_tool_name(server_name: str, tool_name: str) -> str:
    """
    Build a fully-qualified MCP tool name.
    Format: mcp__<server>__<tool>
    """
    return f"mcp__{normalize_name(server_name)}__{normalize_name(tool_name)}"


def mcp_tool_to_our_tool(
    server_name: str,
    mcp_tool: Any,
    mcp_client: Any,
) -> Tool:
    """
    Convert an MCP tool (mcp.types.Tool) to our Tool format (constants.Tool).

    Args:
        server_name: Name of the MCP server
        mcp_tool: An mcp.types.Tool object
        mcp_client: The MCP client instance for executing calls

    Returns:
        A Tool dataclass ready for registration in the agent.
    """
    tool_name = mcp_tool.name or ""
    our_name = mcp_tool_name(server_name, tool_name)

    description = mcp_tool.description or f"MCP tool from {server_name}"

    # inputSchema is a JSON schema dict (or pydantic model)
    input_schema: Dict[str, Any] = {}
    if mcp_tool.inputSchema:
        if hasattr(mcp_tool.inputSchema, "model_dump"):
            input_schema = mcp_tool.inputSchema.model_dump()
        elif isinstance(mcp_tool.inputSchema, dict):
            input_schema = mcp_tool.inputSchema

    # Extract just the JSON schema portion needed by OpenAI tool format
    parameters: Dict[str, Any] = {
        "type": "object",
        "properties": input_schema.get("properties", {}),
    }
    if "required" in input_schema:
        parameters["required"] = input_schema["required"]

    async def execute(**kwargs: Any) -> str:
        """Execute the MCP tool via the client."""
        try:
            result = await mcp_client.call_tool(tool_name, kwargs)
            return result if isinstance(result, str) else str(result)
        except Exception as e:
            return f"Error calling MCP tool {our_name}: {e}"

    return Tool(
        name=our_name,
        description=description,
        parameters=parameters,
        execute=execute,
    )


def get_mcp_tools_from_server(server_name: str, mcp_client: Any) -> List[Tool]:
    """
    Fetch all tools from an MCP server and convert them to our Tool format.

    Args:
        server_name: Name of the MCP server
        mcp_client: Connected MCP client instance

    Returns:
        List of Tool objects from this server.
    """
    tools: List[Tool] = []
    try:
        mcp_tools = asyncio.get_event_loop().run_until_complete(
            mcp_client.list_tools()
        )
        for mcp_tool in mcp_tools:
            tools.append(mcp_tool_to_our_tool(server_name, mcp_tool, mcp_client))
    except Exception as e:
        print(f"[mcp/tools] Failed to list tools from {server_name}: {e}")
    return tools
