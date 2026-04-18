"""
MCP client connections.
Uses the official MCP Python SDK when available; falls back to a simple
stdio implementation for basic stdio servers.
"""
import asyncio
import json
import os
import subprocess
import sys
from typing import Any, AsyncIterator, Dict, List, Optional

# Try to use the official MCP SDK
HAS_MCP_SDK = False
try:
    from mcp import ClientSession, types as mcp_types
    from mcp.client.stdio import StdioServerParameters, stdio_client
    HAS_MCP_SDK = True
except ImportError:
    HAS_MCP_SDK = False
    print("[mcp/client] MCP SDK not available, using simple stdio client")


# ---------------------------------------------------------------------------
# MCP SDK-based client (preferred)
# ---------------------------------------------------------------------------

class McpSdkClient:
    """Client wrapping the official MCP Python SDK ClientSession."""

    def __init__(self, config: Any):
        self.config = config
        self._session: Optional[ClientSession] = None
        self._read_stream: Any = None
        self._write_stream: Any = None

    async def connect(self) -> None:
        """Establish connection to the MCP server."""
        if self.config.type == "stdio":
            params = StdioServerParameters(
                command=self.config.command,
                args=self.config.args,
                env=self.config.env if self.config.env else None,
            )
            self._read_stream, self._write_stream = await stdio_client(params).__aenter__()
            self._session = ClientSession(self._read_stream, self._write_stream)
            await self._session.initialize()
        elif self.config.type in ("http", "ws"):
            # HTTP / WS support via MCP SDK - use the session-based approach
            # The MCP SDK >= 1.0 supports HTTP via httpx-based transports
            raise NotImplementedError(
                f"MCP SDK HTTP/WS transport not yet implemented for type={self.config.type}"
            )
        else:
            raise ValueError(f"Unsupported MCP server type: {self.config.type}")

    async def list_tools(self) -> List[Any]:
        """List available tools from the server."""
        if not self._session:
            raise RuntimeError("Not connected. Call connect() first.")
        result = await self._session.list_tools()
        return result.tools

    async def call_tool(self, name: str, arguments: Dict[str, Any]) -> Any:
        """Call a tool on the server."""
        if not self._session:
            raise RuntimeError("Not connected. Call connect() first.")
        result = await self._session.call_tool(name, arguments)
        # Convert result content to plain strings
        output_parts = []
        for item in result.content:
            if hasattr(item, "text"):
                output_parts.append(item.text)
            elif hasattr(item, "data"):
                output_parts.append(str(item.data))
            else:
                output_parts.append(str(item))
        return "\n".join(output_parts) if output_parts else ""

    async def close(self) -> None:
        """Close the connection."""
        if self._session:
            await self._session.close()
            self._session = None


# ---------------------------------------------------------------------------
# Simple stdio client (fallback when MCP SDK is not available)
# ---------------------------------------------------------------------------

class SimpleStdioClient:
    """
    A minimal JSON-RPC 2.0 stdio client for MCP servers.
    Used as a fallback when the official MCP SDK is not installed.
    Implements the subset of the MCP protocol needed for tool calling.
    """

    def __init__(self, command: str, args: List[str], env: Dict[str, str]):
        self.command = command
        self.args = args
        self.env = env
        self._proc: Optional[subprocess.Popen] = None
        self._request_id = 0
        self._pending: Dict[int, asyncio.Future] = {}
        self._read_task: Optional[asyncio.Task] = None

    async def connect(self) -> None:
        """Start the server process and initialize the reader loop."""
        # Merge env with current env
        full_env = {**os.environ, **self.env}

        self._proc = subprocess.Popen(
            [self.command] + self.args,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=full_env,
            text=True,
            bufsize=1,
        )

        self._loop = asyncio.get_event_loop()

        # Start background reader task
        self._read_task = asyncio.create_task(self._read_loop())

        # Send initialize request
        await self._send_request("initialize", {
            "protocolVersion": "2024-11-05",
            "capabilities": {},
            "clientInfo": {
                "name": "hiharness",
                "version": "0.1.0",
            },
        })
        # Drain the response
        resp = await self._wait_response()
        # Send initialized notification
        await self._send_notification("notifications/initialized", {})

    async def _send_request(self, method: str, params: Dict) -> asyncio.Future:
        """Send a JSON-RPC request and return a future for the response."""
        self._request_id += 1
        req_id = self._request_id
        future: asyncio.Future = self._loop.create_future()
        self._pending[req_id] = future

        payload = json.dumps({
            "jsonrpc": "2.0",
            "id": req_id,
            "method": method,
            "params": params,
        }) + "\n"

        self._proc.stdin.write(payload)
        self._proc.stdin.flush()

        return future

    async def _send_notification(self, method: str, params: Dict) -> None:
        """Send a JSON-RPC notification (no response expected)."""
        payload = json.dumps({
            "jsonrpc": "2.0",
            "method": method,
            "params": params,
        }) + "\n"
        self._proc.stdin.write(payload)
        self._proc.stdin.flush()

    async def _wait_response(self) -> Any:
        """Wait for the next response (request or notification)."""
        future = self._loop.create_future()

        async def resolver(fut: asyncio.Future):
            try:
                result = await fut
                future.set_result(result)
            except Exception as e:
                future.set_exception(e)

        # The _read_loop will resolve pending futures
        return await future

    async def _read_loop(self) -> None:
        """Background task that reads lines from stdout and resolves futures."""
        loop = asyncio.get_event_loop()
        try:
            while self._proc and self._proc.poll() is None:
                line = await loop.run_in_executor(None, self._proc.stdout.readline)
                if not line:
                    break
                line = line.strip()
                if not line:
                    continue
                try:
                    msg = json.loads(line)
                except json.JSONDecodeError:
                    continue

                req_id = msg.get("id")
                if req_id is not None and req_id in self._pending:
                    future = self._pending.pop(req_id)
                    if "result" in msg:
                        future.set_result(msg["result"])
                    elif "error" in msg:
                        future.set_exception(Exception(f"MCP error: {msg['error']}"))
        except asyncio.CancelledError:
            pass
        except Exception as e:
            print(f"[mcp/client] Read loop error: {e}")

    async def list_tools(self) -> List[Dict]:
        """Send tools/list and return the tools list."""
        result = await self._send_request("tools/list", {})
        # Result is a ListToolsResult object or dict with 'tools' key
        if hasattr(result, "tools"):
            return result.tools
        return result.get("tools", []) if isinstance(result, dict) else []

    async def call_tool(self, name: str, arguments: Dict[str, Any]) -> str:
        """Call a tool and return the text content."""
        result = await self._send_request("tools/call", {
            "name": name,
            "arguments": arguments,
        })
        # Extract text from content
        parts = []
        content = result if isinstance(result, dict) else {}
        for item in content.get("content", []):
            if isinstance(item, dict) and item.get("type") == "text":
                parts.append(item.get("text", ""))
            elif hasattr(item, "text"):
                parts.append(item.text)
        return "\n".join(parts)

    async def close(self) -> None:
        """Stop the server process."""
        if self._read_task:
            self._read_task.cancel()
            self._read_task = None
        if self._proc:
            self._proc.terminate()
            try:
                self._proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self._proc.kill()
            self._proc = None


# ---------------------------------------------------------------------------
# Public factory
# ---------------------------------------------------------------------------

def create_mcp_client(config: Any) -> Any:
    """
    Create an MCP client appropriate for the given server config.
    Prefers the official MCP SDK when available.
    """
    if HAS_MCP_SDK:
        return McpSdkClient(config)
    else:
        if config.type != "stdio":
            raise NotImplementedError(
                f"Simple client only supports stdio; got type={config.type}"
            )
        return SimpleStdioClient(
            command=config.command,
            args=config.args,
            env=config.env,
        )

import os  # needed by SimpleStdioClient
