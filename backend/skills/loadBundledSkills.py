"""
Bundled skill loader — loads Python-defined skills from skills/bundled/.

Each bundled skill is a Python module with:
  - name: str                  — skill identifier
  - description: str            — short description for the user
  - whenToUse: str | None       — when to use this skill
  - argumentHint: str | None    — e.g. "--arg value"
  - allowedTools: List[str]     — which tools this skill can use
  - model: str | None           — optional model override
  - disableNonInteractive: bool  — skip in non-interactive mode
  - userInvocable: bool         — can user type /skill-name directly
  - context: str | None         — 'inline' (default) or 'fork' (sub-agent)
  - agent: str | None           — agent type for forked execution
  - paths: List[str] | None     — glob patterns for conditional activation
  - hooks: dict                 — hook settings (for future use)

  - get_prompt(args: str, context: dict) -> str
      Returns the skill content as a string, optionally interpolated with args.

Usage:
  from skills.loadBundledSkills import load_bundled_skills
  bundled = load_bundled_skills()   # list of skill dicts
"""
from __future__ import annotations

import importlib
import importlib.util
import sys
from pathlib import Path
from typing import Any, Dict, List

BUNDLED_DIR = Path(__file__).parent / 'bundled'

# Module-level attributes that are skill metadata (not arbitrary user data)
_SKILL_ATTRS: set[str] = {
    'name',
    'description',
    'whenToUse',
    'argumentHint',
    'allowedTools',
    'model',
    'disableNonInteractive',
    'userInvocable',
    'context',
    'agent',
    'paths',
    'hooks',
}


def _load_module(name: str, file_path: Path) -> Any | None:
    """Import a Python module from a file path, returns the module or None on failure."""
    spec = importlib.util.spec_from_file_location(name, file_path)
    if spec is None or spec.loader is None:
        return None
    try:
        mod = importlib.util.module_from_spec(spec)
        sys.modules[name] = mod
        spec.loader.exec_module(mod)
        return mod
    except Exception as e:
        print(f"[bundled-skills] failed to import {name}: {e}")
        return None


def load_bundled_skills() -> List[Dict[str, Any]]:
    """Load all bundled Python skills from the bundled/ directory.

    Returns a list of skill dicts with the same shape as file-based skills
    (from skills/__init__.py), with an additional 'module' key pointing to the
    loaded Python module.
    """
    skills: List[Dict[str, Any]] = []

    if not BUNDLED_DIR.is_dir():
        print(f"[bundled-skills] directory not found: {BUNDLED_DIR}")
        return skills

    for py_file in sorted(BUNDLED_DIR.glob("*.py")):
        mod_name = py_file.stem
        if mod_name.startswith('_'):
            continue

        mod = _load_module(f'skills.bundled.{mod_name}', py_file)
        if mod is None:
            continue

        # Extract skill name (required)
        skill_name: str = getattr(mod, 'name', None) or mod_name

        # Build the skill dict from module-level attributes
        skill: Dict[str, Any] = {
            'id': skill_name,
            'name': skill_name,
            'description': getattr(mod, 'description', '') or '',
            'version': '',
            'tags': [],
            'author': '',
            'priority': 50,
            'params': [],
            'content': '',  # Bundled Python skills use get_prompt() instead
            'enabled': True,
            'source': 'bundled',
            # Extended fields
            'whenToUse': getattr(mod, 'whenToUse', None),
            'argumentHint': getattr(mod, 'argumentHint', None),
            'allowedTools': getattr(mod, 'allowedTools', []) or [],
            'model': getattr(mod, 'model', None),
            'disableNonInteractive': bool(getattr(mod, 'disableNonInteractive', False)),
            'hooks': getattr(mod, 'hooks', {}) or {},
            'context': getattr(mod, 'context', None),  # 'inline' | 'fork' | None
            'agent': getattr(mod, 'agent', None),
            'paths': getattr(mod, 'paths', None),
            'userInvocable': getattr(mod, 'userInvocable', True),
            # Internal: the actual module (for get_prompt calls)
            '_module': mod,
        }

        skills.append(skill)
        print(f"[bundled-skills] loaded: {skill_name}")

    # Sort by priority desc, then name asc
    skills.sort(key=lambda s: (-s['priority'], s['name']))
    return skills


# Load at module import time
BUNDLED_SKILLS: List[Dict[str, Any]] = load_bundled_skills()
