"""
MCP configuration loading from .mcp.json files.
Supports: ~/.claude/mcp.json (user) and project-dir/.mcp.json (project)
"""
import json
import os
import re
from pathlib import Path
from typing import Dict, List, Optional

from .types import McpServerConfig


def expand_env_var(value: str) -> str:
    """
    Expand environment variables in a string value.
    Handles ${VAR} and ${VAR:-default} syntax.
    Returns the expanded string (unchanged if var is missing).
    """
    def replacer(match: re.Match) -> str:
        var_content = match.group(1)
        # Split on :- to support default values
        parts = var_content.split(":-", 1)
        var_name = parts[0]
        default_value = parts[1] if len(parts) > 1 else None

        env_value = os.environ.get(var_name)
        if env_value is not None:
            return env_value
        if default_value is not None:
            return default_value
        # Return original if not found (missing var)
        return match.group(0)

    return re.sub(r'\$\{([^}]+)\}', replacer, value)


def expand_env_vars_in_dict(d: Dict[str, str]) -> Dict[str, str]:
    """Expand environment variables in all string values of a dict."""
    return {k: expand_env_var(v) if isinstance(v, str) else v for k, v in d.items()}


def load_mcp_json_file(path: Path) -> Optional[Dict]:
    """Load and parse a .mcp.json file, returning None if it doesn't exist."""
    if not path.exists():
        return None
    try:
        with open(path, "r") as f:
            return json.load(f)
    except (json.JSONDecodeError, IOError) as e:
        print(f"[mcp/config] Warning: failed to load {path}: {e}")
        return None


def get_user_mcp_path() -> Path:
    """Get the user-level MCP config path (~/.claude/mcp.json)."""
    home = Path.home()
    return home / ".claude" / "mcp.json"


def get_project_mcp_path() -> Optional[Path]:
    """Get the project-level MCP config path (project/.mcp.json)."""
    # Use the backend directory's parent as the project root
    project_root = Path(__file__).resolve().parent.parent.parent
    return project_root / ".mcp.json"


def load_mcp_config() -> List[McpServerConfig]:
    """
    Load MCP server configurations from all known config files.
    Files are processed in order of priority (later ones override earlier ones
    for the same server name):
      1. User config: ~/.claude/mcp.json
      2. Project config: project-dir/.mcp.json

    Returns a list of McpServerConfig objects.
    """
    configs: Dict[str, McpServerConfig] = {}

    # 1. User config
    user_path = get_user_mcp_path()
    user_data = load_mcp_json_file(user_path)
    if user_data:
        mcp_servers = user_data.get("mcpServers", {})
        for name, server_data in mcp_servers.items():
            cfg = McpServerConfig.from_dict(name, server_data, scope="user")
            # Expand env vars
            if cfg.command:
                cfg.command = expand_env_var(cfg.command)
            cfg.args = [expand_env_var(a) for a in cfg.args]
            cfg.env = expand_env_vars_in_dict(cfg.env)
            if cfg.url:
                cfg.url = expand_env_var(cfg.url)
            if cfg.headers:
                cfg.headers = expand_env_vars_in_dict(cfg.headers)
            configs[name] = cfg

    # 2. Project config (overrides user for same name)
    project_path = get_project_mcp_path()
    project_data = load_mcp_json_file(project_path)
    if project_data:
        mcp_servers = project_data.get("mcpServers", {})
        for name, server_data in mcp_servers.items():
            cfg = McpServerConfig.from_dict(name, server_data, scope="project")
            # Expand env vars
            if cfg.command:
                cfg.command = expand_env_var(cfg.command)
            cfg.args = [expand_env_var(a) for a in cfg.args]
            cfg.env = expand_env_vars_in_dict(cfg.env)
            if cfg.url:
                cfg.url = expand_env_var(cfg.url)
            if cfg.headers:
                cfg.headers = expand_env_vars_in_dict(cfg.headers)
            configs[name] = cfg

    return list(configs.values())
