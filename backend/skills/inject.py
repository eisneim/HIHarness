"""
Skill injection — converts enabled skills into user messages visible to the model.

Key insight (from Claude Code's processSlashCommand.tsx):
  Skill content goes into a user message marked as `isMeta: True`.
  This makes it visible to the model but hidden from the user in the UI.

  - `context: 'inline'`  → skill content is expanded into the current conversation
                            as a meta user message before the user's new input.
  - `context: 'fork'`    → skill runs in a sub-agent (not implemented here;
                            `agent_core.py` notes the intent for future use).
  - No `context` set     → defaults to inline expansion.

Only skills with `userInvocable=False` are auto-injected (always-on skills).
Skills with `userInvocable=True` are invoked explicitly via slash commands.

Usage:
  from skills.inject import inject_skill_into_messages, build_skill_user_message

  messages = inject_skill_into_messages(skills, messages)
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
    inject_user_invocable: bool = False,
) -> List[Dict[str, Any]]:
    """Inject enabled skills into the messages list as meta user messages.

    Skills are injected *before* the last user message so the model sees them
    as contextual guidance for the user's latest input.

    Behaviour per skill:
      - `userInvocable=True` (default): only injected if `inject_user_invocable=True`
        (i.e. when a user explicitly invoked the skill via slash command).
      - `userInvocable=False`: always injected if `enabled_only=True` and the skill
        has non-empty content.

    `context: 'fork'` skills are skipped here — `agent_core.py` handles sub-agent
    launching separately.

    Args:
        skills:  List of skill dicts (from DEFAULT_SKILLS or BUNDLED_SKILLS).
        messages: Current messages list (will not be mutated).
        enabled_only: Only inject skills where `skill['enabled'] is True`.
        inject_user_invocable: Also inject skills where `userInvocable=True`
            (set to True when a user explicitly triggered a slash command).

    Returns:
        A new messages list with skill meta messages inserted.
    """
    # Collect skills to inject
    to_inject: List[Dict[str, Any]] = []
    for skill in skills:
        if enabled_only and not skill.get('enabled', True):
            continue

        user_invocable = skill.get('userInvocable', True)

        # Skip fork skills — handled elsewhere (sub-agent path)
        if skill.get('context') == 'fork':
            continue

        # Only auto-inject non-user-invocable (always-on) skills,
        # unless the caller explicitly asked to inject user-invocable ones too.
        if user_invocable and not inject_user_invocable:
            continue

        # Skip skills with no content
        if not get_skill_content(skill).strip():
            continue

        to_inject.append(skill)

    if not to_inject:
        return list(messages)

    # Build meta messages for each skill (preserve injection order)
    skill_msgs = [
        build_skill_user_message(
            skill_content=get_skill_content(skill),
            skill_name=skill['name'],
            skill_id=skill.get('id'),
            skill_source=skill.get('source'),
        )
        for skill in to_inject
    ]

    # Insert before the last user message so the model gets skill context
    # before processing the user's current input.
    result = list(messages)

    # Find the index of the last user message
    last_user_idx = -1
    for i in range(len(result) - 1, -1, -1):
        if result[i].get('role') == 'user':
            last_user_idx = i
            break

    if last_user_idx >= 0:
        result[last_user_idx:last_user_idx] = skill_msgs
    else:
        # No user message found; append skill messages at the end
        result.extend(skill_msgs)

    return result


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
