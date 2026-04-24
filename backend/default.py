"""
Default configuration for HiHarness.
Frontend is the source of truth for extra system prompt / mcps.
Backend is the source of truth for tools (Python native code) and skills (disk .md files).
This file provides defaults used at startup and on Reset.
"""
import logging
from backend.skills import DEFAULT_SKILLS

DEFAULT_EXTRA_SYSTEM_PROMPT = """向用户提问澄清问题时，请一个一个问，不要一次性抛出很多个问题。
当写入单个文件到workspace时，一定要加时间前缀（例如：2026-3-04_xxx.jpg）
当写入多个文件时，先创建一个文件夹到workspace然后再写入文件，文件夹名称应该是这样格式：2026-5-01_task-name

开始一个项目时，用户可能会给出很多指令和要求，不要直接就开始干活（写代码、写文档）而应该先反问用户，澄清模糊的需求或者是有矛盾的地方，得到用户确认后才开始编程或者写文档；
"""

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
