"""
Skill injection helpers.

Skill content injection is controlled exclusively by the frontend's `contentInjected`
toggle. When `contentInjected=True`, build_messages_from_state injects the skill
content into the system prompt.

This module provides build_skill_user_message for constructing meta user messages
if needed in the future (e.g. slash command path).
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

# ── Message construction ───────────────────────────────────────────────────────

#: Key used to mark a message as skill-injected (model-visible, UI-hidden)
META_KEY = 'isMeta'


def build_skill_user_message(
    skill_content: str,
    skill_name: str,
    *,
    skill_id: Optional[str] = None,
    skill_source: Optional[str] = None,
) -> Dict[str, Any]:
    """Build a meta user message containing skill content.

    Args:
        skill_content: The expanded skill content/prompt text.
        skill_name: Human-readable skill name (used in the content header).
        skill_id: Optional skill identifier for tracing.
        skill_source: Optional source tag ('bundled' | 'project' | 'user' | 'plugin').

    Returns:
        A dict suitable for appending to the messages list passed to the LLM.
        The dict has `role: 'user'`, the skill content as `content`,
        and `isMeta: True` to hide it from the UI.
    """
    header = f"<!-- skill: {skill_name} -->"
    content = f"{header}\n\n{skill_content.strip()}"
    msg: Dict[str, Any] = {
        'role': 'user',
        'content': content,
        META_KEY: True,
    }
    if skill_id:
        msg['skillId'] = skill_id
    if skill_source:
        msg['skillSource'] = skill_source
    return msg


# ── Skill content retrieval ─────────────────────────────────────────────────────

def get_skill_content(skill: Dict[str, Any], args: str = '') -> str:
    """Extract skill content as a string, with config variable substitution.

    Supports `{config.field}` substitution from skill['config'] dict.
    Bundled Python skills use `_module.get_prompt()`.
    """
    # Bundled Python skill — use get_prompt()
    mod = skill.get('_module')
    if mod is not None:
        get_prompt = getattr(mod, 'get_prompt', None)
        if callable(get_prompt):
            return get_prompt(args, {})  # context dict is empty here; extend as needed

    # File-based skill — substitute {config.*} variables
    content = skill.get('content', '')
    cfg = skill.get('config') or {}

    def replacer(m):
        key = m.group(1)
        return str(cfg.get(key, m.group(0)))

    import re
    content = re.sub(r'\{config\.([^}]+)\}', replacer, content)
    return content


# ── Core injection logic ───────────────────────────────────────────────────────

def inject_skill_into_messages(
    skills: List[Dict[str, Any]],
    messages: List[Dict[str, Any]],
    *,
    enabled_only: bool = True,
) -> List[Dict[str, Any]]:
    """DEPRECATED: Skill content injection is handled exclusively via the system prompt
    in build_messages_from_state (contentInjected=True -> content in system prompt).
    This function is a no-op pass-through.
    """
    return list(messages)

# ── Helpers for agent_core ────────────────────────────────────────────────────

def get_skill_allowed_tools(skills: List[Dict[str, Any]]) -> List[str]:
    """Collect all allowedTools across enabled skills.

    This is the union of all `allowedTools` fields from enabled skills.
    Used by agent_core to pass tool restrictions to the model client.
    """
    seen: set[str] = set()
    tools: list[str] = []
    for skill in skills:
        if not skill.get('enabled', True):
            continue
        for tool in skill.get('allowedTools', []) or []:
            if tool and tool not in seen:
                seen.add(tool)
                tools.append(tool)
    return tools


def get_skill_model_override(skills: List[Dict[str, Any]]) -> str | None:
    """Return the model override from the highest-priority enabled skill
    that specifies one, or None if no skill overrides the model."""
    # Skills are already sorted by priority desc in DEFAULT_SKILLS
    for skill in skills:
        if not skill.get('enabled', True):
            continue
        model = skill.get('model')
        if model:
            return str(model)
    return None


def extract_skill_names(skills: List[Dict[str, Any]]) -> List[str]:
    """Return a list of skill names (for logging/debugging)."""
    return [s.get('name', s.get('id', 'unknown')) for s in skills]
