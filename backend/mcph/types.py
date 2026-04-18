"""
Type definitions for MCP module.
"""
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any


@dataclass
class McpServerConfig:
    """Configuration for a single MCP server."""

    name: str
    type: str  # "stdio", "http", "ws"
    command: Optional[str] = None
    args: List[str] = field(default_factory=list)
    env: Dict[str, str] = field(default_factory=dict)
    url: Optional[str] = None
    headers: Dict[str, str] = field(default_factory=dict)
    scope: str = "user"  # "user", "project"

    @classmethod
    def from_dict(cls, name: str, data: Dict[str, Any], scope: str = "user") -> "McpServerConfig":
        """Parse a server config from a dict (one server entry in .mcp.json)."""
        server_type = data.get("type", "stdio")  # type defaults to stdio for backwards compat
        return cls(
            name=name,
            type=server_type,
            command=data.get("command"),
            args=data.get("args", []),
            env=data.get("env", {}),
            url=data.get("url"),
            headers=data.get("headers", {}),
            scope=scope,
        )


@dataclass
class McpServer:
    """A connected MCP server instance."""

    name: str
    config: McpServerConfig
    client: Any  # MCP ClientSession or our SimpleStdioClient
    tools: List[Any] = field(default_factory=list)  # list of mcp.types.Tool

    async def list_tools(self) -> List[Any]:
        """List tools available from this server."""
        return await self.client.list_tools()

    async def call_tool(self, tool_name: str, arguments: Dict[str, Any]) -> Any:
        """Call a tool on this server."""
        return await self.client.call_tool(tool_name, arguments)

    async def close(self) -> None:
        """Close the server connection."""
        await self.client.close()
