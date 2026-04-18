"""
System Prompt Builder for HiHarness.

Claude Code pattern (src/constants/prompts.ts):
  - Static sections: identity, tool guidelines, output style (cacheable)
  - Dynamic sections: enabled tools, skills, MCP instructions (per-request)

Boundary: __SYSTEM_PROMPT_DYNAMIC_BOUNDARY__

Module-level state is set once at startup via setup().
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Dict, List, Optional, Any

# ── Module-level state (set once at startup) ──────────────────────────────────

_config: Dict[str, Any] = {
    "workspace_dir": str(Path.cwd()),
    "model": "qwen3.5-plus",
}

_tools: Dict[str, Any] = {}     # name -> Tool dataclass
_skills: List[Dict] = []        # DEFAULT_SKILLS
_mcp_servers: List[Dict] = []  # from DEFAULT_MCPS


def setup(
    workspace_dir: str,
    model: str,
    tools: Dict[str, Any],
    skills: List[Dict],
    mcp_servers: List[Dict],
) -> None:
    """Call once at server startup to inject live state."""
    _config["workspace_dir"] = workspace_dir
    _config["model"] = model
    _tools.clear()
    _tools.update(tools)
    _skills.clear()
    _skills.extend(skills)
    _mcp_servers.clear()
    _mcp_servers.extend(mcp_servers)


# ── Boundary marker ───────────────────────────────────────────────────────────

DYNAMIC_BOUNDARY = "__SYSTEM_PROMPT_DYNAMIC_BOUNDARY__"


# ── Static sections ───────────────────────────────────────────────────────────

def _identity() -> str:
    return """You are a helpful coding assistant, built for HiHarness.
You help users with software engineering tasks: reading code, writing files,
editing existing code, running shell commands, and more.

You can use tools to act on the user's behalf. All tool results are shown
to you immediately. Think step by step before acting."""


def _output_style() -> str:
    return """Output text to communicate with the user. Use clear, concise language.
Code should be in fenced blocks with the appropriate language tag.
Prioritize correctness and clarity over cleverness."""


def _tool_guidelines(tools: Dict[str, Any]) -> str:
    """Static tool usage guidelines — does not list specific tools (those come dynamically)."""
    tool_names = list(tools.keys())
    if not tool_names:
        return ""

    lines = [
        "# Tool Usage Guidelines",
        "",
        "You have access to these tools: " + ", ".join(tool_names) + ".",
        "",
        "- Use **read** before writing or editing: read the existing content first.",
        "- Prefer **edit** for targeted changes; use **write** only for new files or full overwrites.",
        "- Use **bash** only for shell operations (git, npm, compilation) or when no dedicated tool fits.",
        "- Dangerous bash commands (rm -rf /, piping to sh) are blocked automatically.",
        "- If a tool returns an error, diagnose the cause before retrying.",
        "- Do not use sed/awk/cat via bash when the read/edit/write tools are available.",
        "",
    ]
    return "\n".join(lines)


def _static_section(tools: Dict[str, Any]) -> str:
    parts = [_identity(), "", _output_style(), "", _tool_guidelines(tools)]
    return "\n".join(parts)


# ── Dynamic sections ──────────────────────────────────────────────────────────

def _enabled_tools_section(tools: Dict[str, Any]) -> str:
    """List each enabled tool with its description and parameters.

    Args:
        tools: Dict mapping tool name -> Tool dataclass (may include 'enabled' flag).
    """
    enabled = [(n, t) for n, t in tools.items() if getattr(t, "enabled", True)]

    if not enabled:
        return ""

    lines = ["# Available Tools", ""]
    for name, tool in enabled:
        raw_desc = tool.description
        desc = raw_desc() if callable(raw_desc) else raw_desc
        lines.append(f"## {name}")
        lines.append(desc)

        params = getattr(tool, "parameters", {})
        if params:
            props = params.get("properties", {})
            req = params.get("required", [])
            if props:
                lines.append("Parameters:")
                for pname, pspec in props.items():
                    ptype = pspec.get("type", "any")
                    pdesc = pspec.get("description", "")
                    req_mark = " (required)" if pname in req else ""
                    lines.append(f"  - {pname}: {ptype}{req_mark}")
                    if pdesc:
                        lines.append(f"    {pdesc}")
        lines.append("")

    return "\n".join(lines)


def _skills_section(skills: List[Dict]) -> str:
    """List available skills (always-on and user-invocable) by name only.

    Skill CONTENT is NOT included here — skills are loaded dynamically on demand
    (user-invocable via slash command, always-on when explicitly referenced).
    This keeps the base system prompt lean; the model can request skill details
    when needed.
    """
    if not skills:
        return ""

    always_on = [s for s in skills if not s.get("userInvocable", True) and s.get("enabled", True)]
    invocable = [s for s in skills if s.get("userInvocable", True) and s.get("enabled", True)]

    lines = ["# Skills", ""]

    if always_on:
        lines.append("Always-active skills (available on demand):")
        for s in always_on:
            name = s.get("name", s.get("id", "?"))
            when = s.get("whenToUse", s.get("description", ""))
            lines.append(f"- **{name}**: {when}")
        lines.append("")

    if invocable:
        lines.append("User-invocable skills (type the skill name to activate):")
        for s in invocable:
            name = s.get("name", s.get("id", "?"))
            when = s.get("whenToUse", s.get("description", ""))
            lines.append(f"- **{name}**: {when}")
        lines.append("")

    return "\n".join(lines)


def _mcp_section() -> str:
    """List connected MCP servers and their tools."""
    if not _mcp_servers:
        return ""

    lines = ["# MCP Servers", ""]
    for srv in _mcp_servers:
        name = srv.get("name", "?")
        cfg = srv.get("config", {})
        srv_type = cfg.get("type", "unknown")
        tool_count = srv.get("tool_count", "?")
        lines.append(f"- **{name}** ({srv_type}): {tool_count} tools available")

    lines.append("")
    return "\n".join(lines)


def _workspace_section() -> str:
    """Dynamic workspace info."""
    ws = _config.get("workspace_dir", "")
    if not ws:
        return ""
    return f"# Workspace\nWorking directory: `{ws}`\n"


def _dynamic_section(tools: Dict[str, Any], skills: List[Dict]) -> str:
    """All per-request, non-cacheable content."""
    parts = [
        _workspace_section(),
        _enabled_tools_section(tools),
        _skills_section(skills),
        _mcp_section(),
    ]
    return "\n".join(p for p in parts if p.strip())


# ── Main API ─────────────────────────────────────────────────────────────────

def get_full_system_prompt(user_system_prompt: str = "") -> str:
    """Build and return the complete system prompt as a single string.

    Uses the module-level _tools, _skills, _mcp_servers set at startup.
    This is what the backend actually sends to the LLM.
    """
    sections = build_system_prompt(
        user_system_prompt=user_system_prompt,
        include_static=True,
        include_dynamic=True,
    )
    return "\n\n".join(sections)


def build_system_prompt(
    user_system_prompt: str = "",
    include_static: bool = True,
    include_dynamic: bool = True,
    enabled_tools: Optional[Dict[str, Any]] = None,
    enabled_skills: Optional[List[Dict]] = None,
) -> List[str]:
    """
    Build the system prompt as a list of sections.

    Args:
        user_system_prompt: Frontend-provided system prompt (e.g. from Redux state).
                           If non-empty, used as the base instead of default identity.
        include_static: Include static sections (identity, tool guidelines).
        include_dynamic: Include dynamic sections (tools, skills, MCP, workspace).
        enabled_tools: Dict of name -> Tool dataclass, filtered to only enabled tools.
                       When None, uses the module-level _tools set at startup.
        enabled_skills: List of skill dicts with current enabled flags from frontend.
                        When None, uses the module-level _skills set at startup.
    Returns:
        List of prompt sections, with DYNAMIC_BOUNDARY separating static from dynamic.
    """
    # Use provided tools dict, or fall back to module-level tools set at startup
    tools = enabled_tools if enabled_tools is not None else _tools
    # Use provided skills list, or fall back to module-level skills set at startup
    skills = enabled_skills if enabled_skills is not None else _skills

    sections: List[str] = []

    # Static (cacheable)
    if include_static:
        static = _static_section(tools)
        if static:
            sections.append(static)

    # User system prompt — inject after static
    if user_system_prompt.strip():
        sections.append(user_system_prompt.strip())

    # Boundary
    sections.append(DYNAMIC_BOUNDARY)

    # Dynamic (uncacheable)
    if include_dynamic:
        dynamic = _dynamic_section(tools, skills)
        if dynamic:
            sections.append(dynamic)

    return sections
