"""
Default configuration for HiHarness.
Frontend is the source of truth for systemPrompt / mcps.
Backend is the source of truth for tools (Python native code) and skills (disk .md files).
This file provides defaults used at startup and on Reset.
"""
import logging
from backend.skills import DEFAULT_SKILLS

DEFAULT_SYSTEM_PROMPT = """You are a helpful coding assistant, built for HiHarness.
You help users with software engineering tasks: reading code, writing files,
editing existing code, running shell commands, searching files, and more.

You can use tools to act on the user's behalf. All tool results are shown
to you immediately. Think step by step before acting."""

logger = logging.getLogger("default")

# Dynamically load MCP servers from config files
try:
    from backend.mcph import discover_and_load
    _mcp_servers = discover_and_load()
    logger.info(f"[default] Loaded {len(_mcp_servers)} MCP server(s)")
    DEFAULT_MCPS = [
        {
            "name": name,
            "config": {
                "type": srv.config.type,
                "command": srv.config.command,
                "args": srv.config.args,
                "env": srv.config.env,
                "url": srv.config.url,
                "headers": srv.config.headers,
            },
            "tool_count": len(srv.tools),
        }
        for name, srv in _mcp_servers.items()
    ]
except Exception as e:
    logger.warning(f"[default] Failed to load MCP servers: {e}")
    DEFAULT_MCPS = []
