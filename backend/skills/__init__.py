"""
Skill loader — scans backend/skills/ for .md files (flat or in subdirectories).
Claude Code compatible format: .md with YAML frontmatter.

Priority:
  1. skills/<dir>/SKILL.md  (subdirectory form)
  2. skills/<name>.md       (flat form, legacy)

Frontmatter fields (Claude Code PromptCommand compatible):
  - name, description, version, tags, author, priority
  - config.properties  → parsed as params list
  - params            → also parsed as params list
  - when_to_use       → whenToUse (str)
  - argument_hint      → argumentHint (str)
  - allowed_tools     → allowedTools (List[str])
  - model             → model (str, optional override)
  - disable_non_interactive → disableNonInteractive (bool)
  - hooks             → hooks (dict, for future use)
  - context           → context ('inline' | 'fork')
  - agent             → agent (str, for forked execution)
  - paths             → paths (List[str], glob patterns)
  - user_invocable    → userInvocable (bool, default True)
  - source            → source ('bundled' | 'project' | 'user' | 'plugin')
"""
import re
from pathlib import Path
from typing import List, Dict, Any, Optional

import yaml

SKILLS_DIR = Path(__file__).parent

# Directory where user-uploaded skills live (~/.config/hiharness/skills/)
USER_SKILLS_DIR = Path.home() / '.config' / 'hiharness' / 'skills'

# ── Frontmatter helpers ────────────────────────────────────────────────────────

def _normalize(text: str) -> str:
    return text.replace('\r\n', '\n').replace('\r', '\n')


def _parse_frontmatter(text: str) -> tuple[Dict[str, Any], str]:
    """Parse YAML frontmatter block. Returns (meta_dict, body_content)."""
    text = _normalize(text)
    if not text.startswith('---'):
        return {}, text

    end = text.find('\n---', 3)
    if end < 0:
        return {}, text

    frontmatter_text = text[3:end]
    body = text[end + 4:].lstrip('\n')

    try:
        # Use safe_load for security (no arbitrary Python objects)
        meta = yaml.safe_load(frontmatter_text) or {}
    except yaml.YAMLError as e:
        print(f"[skills] YAML parse error: {e}")
        meta = {}

    return (meta if isinstance(meta, dict) else {}), body


def _parse_params(meta: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Extract params from frontmatter — supports both top-level `params` and
    nested `config.properties` (used by grs-nano-banana format)."""
    params: List[Dict[str, Any]] = []

    # Form 1: flat `params:` list
    for p in meta.get('params', []) or []:
        if isinstance(p, dict):
            params.append({
                'name': str(p.get('name', '')),
                'type': str(p.get('type', 'string')),
                'description': str(p.get('description', '')),
                'required': bool(p.get('required', False)),
                'default': p.get('default'),
            })

    # Form 2: nested `config.properties:` dict (Claude Code skill format)
    config = meta.get('config', {})
    if isinstance(config, dict):
        props = config.get('properties', {})
        if isinstance(props, dict):
            for name, spec in props.items():
                if not isinstance(spec, dict):
                    continue
                params.append({
                    'name': str(name),
                    'type': str(spec.get('type', 'string')),
                    'description': str(spec.get('description', '')),
                    'required': bool(spec.get('required', False)),
                    'default': spec.get('default'),
                })

    return params


def _derive_source(skill_file: Path, base_dir: Path) -> str:
    """Derive the 'source' field from the skill file's location.

    Structure under base_dir:
      skills/<name>.md           → 'bundled'
      skills/<dir>/SKILL.md      → 'project'
      user_skills/<name>.md      → 'user'
      user_skills/<dir>/SKILL.md  → 'user'
    """
    try:
        rel = skill_file.relative_to(base_dir)
    except ValueError:
        return 'bundled'

    # Top-level .md file → bundled skill
    if len(rel.parts) == 1 and rel.suffix == '.md':
        return 'bundled'
    # Any skill under user dir → user skill
    return 'user'


# ── Single file loader ────────────────────────────────────────────────────────

def _load_skill_file(md_file: Path, skill_id: str, source: str = "bundled") -> Dict[str, Any] | None:
    try:
        text = md_file.read_text(encoding='utf-8')
    except Exception as e:
        print(f"[skills] failed to read {md_file}: {e}")
        return None

    meta, content = _parse_frontmatter(text)
    params = _parse_params(meta)

    # Parse context: 'inline' (default) | 'fork'
    raw_context = meta.get('context', 'inline')
    context: Optional[str] = None
    if raw_context in ('inline', 'fork'):
        context = raw_context

    return {
        'id': skill_id,
        'name': str(meta.get('name', '') or skill_id),
        'description': str(meta.get('description', '')),
        'version': str(meta.get('version', '') or ''),
        'tags': list(meta.get('tags', []) or []),
        'author': str(meta.get('author', '') or ''),
        'priority': int(meta.get('priority', 50) or 50),
        'params': params,
        'content': content,
        'enabled': True,
        # Claude Code frontmatter fields
        'whenToUse': str(meta.get('when_to_use', '')) or None,
        'argumentHint': str(meta.get('argument_hint', '')) or None,
        'allowedTools': list(meta.get('allowed_tools', []) or []),
        'model': str(meta.get('model', '')) or None,
        'disableNonInteractive': bool(meta.get('disable_non_interactive', False)),
        'hooks': dict(meta.get('hooks', {}) or {}),
        'context': context,
        'agent': str(meta.get('agent', '')) or None,
        'paths': list(meta.get('paths', []) or []),
        'userInvocable': bool(meta['user_invocable']) if meta.get('user_invocable') is not None else True,
        'source': source,
    }


# ── Main loader ───────────────────────────────────────────────────────────────

# Alias for backward compatibility
BUNDLED_SKILLS_DIR = SKILLS_DIR


def _load_skills_from_dir(skills_dir: Path, source: str) -> Dict[str, Dict[str, Any]]:
    """Scan a skill directory and return a map of skill_id → skill dict.
    source: 'bundled' | 'user'
    """
    result: Dict[str, Dict[str, Any]] = {}

    if not skills_dir.exists():
        return result

    # Subdirectory form: <dir>/SKILL.md
    for skill_dir in sorted(skills_dir.iterdir()):
        if not skill_dir.is_dir() or skill_dir.name.startswith('_') or skill_dir.name == '__pycache__':
            continue
        skill_md = skill_dir / 'SKILL.md'
        if not skill_md.exists():
            continue
        skill = _load_skill_file(skill_md, skill_dir.name, source=source)
        if skill:
            result[skill_dir.name] = skill

    # Flat form: <name>.md
    for md_file in sorted(skills_dir.glob("*.md")):
        skill_id = md_file.stem
        if skill_id in result:
            continue
        skill = _load_skill_file(md_file, skill_id, source=source)
        if skill:
            result[skill_id] = skill

    return result


def load_all_skills() -> List[Dict[str, Any]]:
    """Load all skills from both bundled and user directories.

    User skills (USER_SKILLS_DIR) override bundled skills with the same id.
    Results are sorted by priority desc, then name asc.
    """
    # Load bundled first, then overlay user skills (user wins on duplicate id)
    skills_map: Dict[str, Dict[str, Any]] = {}

    for sid, skill in _load_skills_from_dir(BUNDLED_SKILLS_DIR, 'bundled').items():
        skills_map[sid] = skill

    for sid, skill in _load_skills_from_dir(USER_SKILLS_DIR, 'user').items():
        # Override bundled skill with same id; otherwise add as new
        skills_map[sid] = skill

    skills = sorted(skills_map.values(), key=lambda s: (-s['priority'], s['name']))
    print(f"[skills] loaded {len(skills)} (bundled + user): {[s['name'] for s in skills]}")
    return skills


# Backward-compatible alias
load_skills = load_all_skills

# Load at module import time
DEFAULT_SKILLS = load_all_skills()
