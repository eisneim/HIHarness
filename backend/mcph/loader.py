"""
MCP server loader and lifecycle management.
"""
import asyncio
import logging
from typing import Dict, List

from .config import load_mcp_config
from .client import create_mcp_client, HAS_MCP_SDK
from .types import McpServer, McpServerConfig
from .tools import get_mcp_tools_from_server

logger = logging.getLogger("mcp.loader")


async def connect_server(config: McpServerConfig) -> McpServer:
    """
    Connect to a single MCP server and return a McpServer instance.
    Logs errors but does not raise — individual servers can fail independently.
    """
    logger.info(f"[mcp] Connecting server: {config.name} (type={config.type})")
    try:
        client = create_mcp_client(config)
        await client.connect()
        # Fetch tools
        mcp_tools = await client.list_tools()
        logger.info(f"[mcp] {config.name}: connected, {len(mcp_tools)} tools available")

        return McpServer(
            name=config.name,
            config=config,
            client=client,
            tools=mcp_tools,
        )
    except Exception as e:
        logger.error(f"[mcp] Failed to connect server {config.name}: {e}")
        raise


async def load_mcp_servers_async(configs: List[McpServerConfig]) -> Dict[str, McpServer]:
    """
    Connect to multiple MCP servers concurrently.
    Returns a dict mapping server name -> McpServer.
    Servers that fail to connect are logged and skipped.
    """
    servers: Dict[str, McpServer] = {}

    # Connect all servers concurrently
    async def try_connect(cfg: McpServerConfig) -> tuple:
        try:
            server = await connect_server(cfg)
            return (cfg.name, server)
        except Exception:
            return (cfg.name, None)

    results = await asyncio.gather(*[try_connect(cfg) for cfg in configs], return_exceptions=True)

    for result in results:
        if isinstance(result, Exception):
            logger.error(f"[mcp] Unexpected error during server connection: {result}")
            continue
        name, server = result
        if server is not None:
            servers[name] = server
        else:
            logger.warning(f"[mcp] Skipping failed server: {name}")

    return servers


async def discover_and_load_async() -> Dict[str, McpServer]:
    """
    Auto-discover MCP server configs from standard locations and connect all of them.

    Config locations (in order):
      1. ~/.claude/mcp.json  (user scope)
      2. project-dir/.mcp.json  (project scope)

    Returns:
        Dict[str, McpServer] — mapping server name to connected server instance.
    """
    if not HAS_MCP_SDK:
        logger.warning(
            "[mcp] Official MCP SDK not installed. "
            "Install with: pip install mcp  |  Falling back to simple stdio client."
        )

    configs = load_mcp_config()
    logger.info(f"[mcp] Discovered {len(configs)} MCP server config(s)")

    if not configs:
        return {}

    return await load_mcp_servers_async(configs)


# Synchronous wrapper for use at module import time
def discover_and_load() -> Dict[str, McpServer]:
    """
    Synchronous wrapper around discover_and_load_async().
    Runs the async discovery loop in the current event loop (or creates one).
    """
    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            # If we're already in an async context, we need to create a new loop in a thread
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor() as executor:
                future = executor.submit(
                    asyncio.run, discover_and_load_async()
                )
                return future.result()
        else:
            return asyncio.run(discover_and_load_async())
    except RuntimeError:
        # No event loop; create one
        return asyncio.run(discover_and_load_async())
