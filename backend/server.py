"""
HiHarness Backend
Run: python server.py
"""
import os
# MUST clear proxy vars first - causes 403 on WebSocket otherwise
os.environ['all_proxy'] = ''
os.environ['ALL_PROXY'] = ''
os.environ['http_proxy'] = ''
os.environ['HTTP_PROXY'] = ''
os.environ['https_proxy'] = ''
os.environ['HTTPS_PROXY'] = ''

import sys
from pathlib import Path

ROOT_PATH = Path(__file__).resolve().parent
if str(ROOT_PATH.parent) not in sys.path:
    sys.path.insert(0, str(ROOT_PATH.parent))

import argparse
import asyncio
import logging
from argparse import Namespace
from urllib.parse import urlparse

import yaml
import openai
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

from backend.ws_handler import ConnectionManager, register_ws
from backend.agent_core import PiAgent
from backend.default import DEFAULT_EXTRA_SYSTEM_PROMPT, DEFAULT_SKILLS as _BUNDLED_DEFAULT_SKILLS, DEFAULT_MCPS
from backend.skills import load_all_skills
from backend import prompt_builder
import concurrent.futures

_executor = concurrent.futures.ThreadPoolExecutor(max_workers=1)

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)


# ── XDG user config path ──────────────────────────────────────────────────────
def _user_config_path():
    xdg = os.environ.get('XDG_CONFIG_HOME', Path.home() / '.config')
    return Path(xdg) / 'hiharness' / 'user_config.yaml'


def _load_config():
    """Load config.yaml, then overlay user_config.yaml if present."""
    default_cfg_path = ROOT_PATH / 'config.yaml'
    default_cfg = yaml.safe_load(open(default_cfg_path)) if default_cfg_path.exists() else {}

    user_cfg_path = _user_config_path()
    user_cfg = {}
    if user_cfg_path.exists():
        user_cfg = yaml.safe_load(open(user_cfg_path)) or {}
        print(f'[server] loaded user config from {user_cfg_path}')
    else:
        print(f'[server] no user config at {user_cfg_path}, using defaults')

    # Deep merge: user overrides default
    merged = dict(default_cfg)
    for section, values in user_cfg.items():
        if isinstance(values, dict) and section in merged and isinstance(merged[section], dict):
            merged[section] = {**merged[section], **values}
        else:
            merged[section] = values
    return merged


def _validate_config(cfg):
    """Validate user-submitted config, raise HTTPException on error."""
    llm = cfg.get('llm', {})
    ws = cfg.get('workspace_dir', '').strip()

    # api_base: valid URL
    api_base = llm.get('api_base', '').strip()
    if api_base:
        parsed = urlparse(api_base)
        if not parsed.scheme or not parsed.netloc:
            raise HTTPException(400, f'Invalid api_base URL: {api_base}')
    else:
        raise HTTPException(400, 'api_base is required')

    # api_key: only validate if provided (empty = keep current value)
    api_key = llm.get('api_key', '').strip()
    # Skip validation when api_key is empty — save handler preserves the old value

    # model: non-empty
    model = llm.get('model', '').strip()
    if not model:
        raise HTTPException(400, 'model is required')

    # context_size: positive integer
    cs = llm.get('context_size')
    if cs is not None:
        try:
            cs = int(cs)
            if cs <= 0:
                raise ValueError()
        except (TypeError, ValueError):
            raise HTTPException(400, f'context_size must be a positive integer, got: {llm.get("context_size")}')

    # workspace_dir: must exist
    if ws and not Path(ws).is_dir():
        raise HTTPException(400, f'workspace_dir does not exist or is not a directory: {ws}')


def create_app(debug: bool = None):
    if debug is None:
        debug = os.environ.get("HIHARNESS_DEBUG", "").lower() in ("1", "true", "yes")
    app = FastAPI(title="HiHarness")

    # StaticFiles will be mounted at the end of create_app (after WS), so WS routes take priority.

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # ── Config loading (default + user override) ─────────────────────────────────
    cd = _load_config()

    llm_cfg = cd.get('llm', {})
    api_base = llm_cfg.get('api_base', 'https://dashscope.aliyuncs.com/compatible-mode/v1')
    api_key_env = llm_cfg.get('api_key_env', 'DASHSCOPE_API_KEY')
    model = llm_cfg.get('model', 'qwen3.5-plus')
    context_size = llm_cfg.get('context_size', 204800)
    print(f'[server] model={model}, api_base={api_base}, context_size={context_size}')

    # Load API key: env var first, then fallback to ~/.zshrc
    api_key = os.environ.get(api_key_env)
    if not api_key:
        zshrc = Path.home() / '.zshrc'
        if zshrc.exists():
            for line in zshrc.read_text().splitlines():
                line = line.strip()
                if line.startswith('export ') and api_key_env in line and '=' in line:
                    api_key = line.split('=', 1)[1].strip().strip('"').strip("'")
                    break
        if not api_key:
            print(f'[server] WARNING: {api_key_env} not found in env or ~/.zshrc, using placeholder')
            api_key = 'sk-dummy'

    # Override with user-provided key if present in config
    if llm_cfg.get('api_key'):
        api_key = llm_cfg['api_key']

    print(f'[server] API key loaded: {api_key[:8]}...')

    client = openai.AsyncOpenAI(
        api_key=api_key,
        base_url=api_base,
    )

    workspace_dir = cd.get('workspace_dir', str(ROOT_PATH / 'workspace'))
    os.makedirs(workspace_dir, exist_ok=True)
    print(f'[server] workspace_dir={workspace_dir}')

    agent = PiAgent(
        model_client=client,
        model=model,
        workspace_dir=workspace_dir,
        debug=debug,
        context_size=context_size,
    )
    print(f"[server] agent debug={debug}, workspace={workspace_dir}")

    # ── MCP server initialization ─────────────────────────────────────────────
    mcp_servers = {}
    try:
        from backend.mcph import discover_and_load_async
        from backend.mcph.tools import mcp_tool_to_our_tool

        # Run async MCP discovery synchronously (no event loop yet)
        import asyncio
        try:
            mcp_servers = asyncio.run(discover_and_load_async())
        except RuntimeError:
            # No event loop; use sync wrapper
            from backend.mcph.loader import discover_and_load
            mcp_servers = discover_and_load()

        # Convert each server's tools to our Tool format and register
        for name, server in mcp_servers.items():
            our_tools = {}
            for mcp_tool in server.tools:
                tool = mcp_tool_to_our_tool(name, mcp_tool, server)
                our_tools[tool.name] = tool
            agent.register_mcp_tools(our_tools)
            print(f"[server] MCP server '{name}': {len(server.tools)} tools registered")

    except Exception as e:
        print(f"[server] MCP initialization failed (non-fatal): {e}")

    # ── Skill loader (bundled + user dir, hot-reloadable) ────────────────────
    def reload_skills(ws_dir: str = workspace_dir) -> list:
        """Load all skills from bundled + user dirs, merge config, update prompt_builder."""
        all_skills = load_all_skills()
        skill_cfgs = cd.get("skills", {})
        merged = []
        for skill in all_skills:
            sid = skill.get("id", "")
            cfg = skill_cfgs.get(sid, {})
            sc = dict(skill)
            if cfg:
                sc["config"] = dict(cfg)
            merged.append(sc)
        prompt_builder.setup(
            workspace_dir=ws_dir,
            model=model,
            tools={n: t for n, t in agent.tools.items()},
            skills=merged,
            mcp_servers=DEFAULT_MCPS,
        )
        return merged

    skills_with_config = reload_skills()

    ctx = Namespace(
        ROOT_PATH=ROOT_PATH,
        ws=ConnectionManager(),
        client=client,           # mutable: swapped on hot-reload
        agent=agent,             # mutable: swapped on hot-reload
        workspace_dir=workspace_dir,
        mcp_servers=mcp_servers,
        context_size=context_size,  # current max tokens limit
    )

    register_ws(app, ctx)


    @app.get("/api/health")
    async def health():
        return {"status": "ok"}

    @app.get("/api/tools")
    async def get_tools():
        return {
            "tools": [
                {
                    "id": name,
                    "name": name,
                    "description": tool.description,
                    "parameters": tool.parameters
                }
                for name, tool in agent.tools.items()
            ]
        }

    @app.get("/api/config")
    async def get_config():
        return {
            "systemPrompt": prompt_builder.get_full_system_prompt(),
            "extraSystemPrompt": DEFAULT_EXTRA_SYSTEM_PROMPT,
            "model": model,
            "context_size": context_size,
            "tools": [
                {
                    "id": name,
                    "name": name,
                    "description": tool.description,
                    "parameters": tool.parameters,
                    "enabled": True
                }
                for name, tool in agent.tools.items()
            ],
            "skills": [
                {
                    **{k: v for k, v in s.items() if k != 'content'},
                    **{"content": s.get("content", "")}
                }
                for s in prompt_builder._skills
            ],
            "mcps": DEFAULT_MCPS,
        }

    def _do_skill_install(source_path: Path) -> dict:
        """Core logic: validate source, copy to USER_SKILLS_DIR, hot-reload, return skills list."""
        import shutil
        from backend.skills import USER_SKILLS_DIR, load_all_skills

        source_path = source_path.resolve()
        if not source_path.exists():
            raise HTTPException(400, f"Source path does not exist: {source_path}")

        if source_path.is_dir():
            skill_id = source_path.name
            skill_md = source_path / "SKILL.md"
        elif source_path.is_file() and source_path.suffix == ".md":
            skill_id = source_path.stem
            skill_md = source_path
        else:
            raise HTTPException(400, "Source must be a directory containing SKILL.md or a .md file")

        if source_path.is_dir() and not skill_md.exists():
            raise HTTPException(400, f"Directory '{skill_id}' must contain a SKILL.md file")

        dest_dir = USER_SKILLS_DIR / skill_id
        USER_SKILLS_DIR.mkdir(parents=True, exist_ok=True)

        if dest_dir.exists():
            shutil.rmtree(dest_dir)

        if source_path.is_dir():
            shutil.copytree(source_path, dest_dir)
        else:
            dest_dir.mkdir(parents=True, exist_ok=True)
            shutil.copy2(skill_md, dest_dir / "SKILL.md")
            for sibling in source_path.parent.iterdir():
                if sibling.is_file() and sibling.name != skill_md.name:
                    shutil.copy2(sibling, dest_dir / sibling.name)

        print(f"[server] skill '{skill_id}' installed to {dest_dir}")

        # Hot-reload
        all_skills = load_all_skills()
        skill_cfgs = cd.get("skills", {})
        merged = []
        for skill in all_skills:
            sid = skill.get("id", "")
            cfg = skill_cfgs.get(sid, {})
            sc = dict(skill)
            if cfg:
                sc["config"] = dict(cfg)
            merged.append(sc)
        prompt_builder.setup(
            workspace_dir=workspace_dir,
            model=model,
            tools={n: t for n, t in agent.tools.items()},
            skills=merged,
            mcp_servers=DEFAULT_MCPS,
        )

        return {
            "status": "ok",
            "skill_id": skill_id,
            "skills": [
                {**{k: v for k, v in s.items() if k != 'content'}, **{"content": s.get("content", "")}}
                for s in prompt_builder._skills
            ]
        }

    @app.get("/api/skills/pick-and-install")
    async def pick_and_install_skill():
        """Open a native macOS folder-picker via osascript, install the selected skill, hot-reload, return new list.

        Returns: {"status": "ok", "skills": [...]}  or  {"status": "cancelled"}
        """
        import subprocess

        script = 'choose folder with prompt "选择 Skill 文件夹（包含 SKILL.md）"'
        try:
            result = subprocess.run(
                ['osascript', '-e', script],
                capture_output=True, text=True, timeout=30,
            )
        except subprocess.TimeoutExpired:
            return {"status": "cancelled"}

        out = result.stdout.strip()
        # 0 = success, -128 = user cancelled
        if not out or result.returncode != 0:
            return {"status": "cancelled"}

        # osascript returns HFS paths like "Macintosh HD:Users:teli:work:my-skill:"
        # Convert to POSIX: strip volume name, filter empty trailing segment, join with "/"
        # e.g. "Macintosh HD:Users:teli:work:" → "/Users/teli/work"
        if out.startswith('/'):
            chosen = out  # Already POSIX
        else:
            parts = out.split(':')  # ["Macintosh HD", "Users", "teli", "work", ""]
            chosen = '/' + '/'.join(p for p in parts[1:] if p)  # "/Users/teli/work"

        return _do_skill_install(Path(chosen))

    @app.post("/api/skills/install")
    async def install_skill(body: dict):
        """Copy a skill folder/file (given by absolute path) to USER_SKILLS_DIR and hot-reload.

        Accepts: {"source_path": "/absolute/path/to/skill-folder-or-file"}
        Returns: {"status": "ok", "skills": [...]}  — current full skills list for frontend sync
        """
        source_path_str = body.get("source_path", "")
        if not source_path_str:
            raise HTTPException(400, "source_path is required")
        return _do_skill_install(Path(source_path_str))

        """Return current effective config + whether each field has a user override."""
        user_path = _user_config_path()
        user_cfg = yaml.safe_load(open(user_path)) if user_path.exists() else {}
        uc = user_cfg.get('llm', {})
        return {
            "api_base": cd.get('llm', {}).get('api_base', ''),
            "api_key": uc.get('api_key', ''),          # empty = not overridden
            "model": cd.get('llm', {}).get('model', ''),
            "context_size": cd.get('llm', {}).get('context_size', 204800),
            "workspace_dir": user_cfg.get('workspace_dir', '') or cd.get('workspace_dir', workspace_dir),
            "has_user_override": user_path.exists(),
        }

    @app.get("/api/user_config")
    async def get_user_config():
        """Return current user config (api_key always masked)."""
        user_path = _user_config_path()
        user_cfg = yaml.safe_load(open(user_path)) if user_path.exists() else {}
        uc = user_cfg.get('llm', {})
        return {
            "api_base": uc.get('api_base', ''),
            "api_key": '',  # never expose the real key
            "model": uc.get('model', ''),
            "context_size": uc.get('context_size', ''),
            "workspace_dir": user_cfg.get('workspace_dir', ''),
        }

    @app.post("/api/user_config")
    async def save_user_config(body: dict):
        """Save user config + hot-reload LLM client and agent."""
        _validate_config(body)

        # Read existing user config so empty fields (e.g. api_key) don't overwrite old values
        existing = yaml.safe_load(open(user_path)) if user_path.exists() else {}
        # Deep merge: body overwrites existing, but empty api_key preserves the old value
        existing_llm = existing.get('llm', {})
        new_llm = body.get('llm', {})
        if not new_llm.get('api_key', '').strip():
            # User left api_key blank → keep the existing one
            new_llm['api_key'] = existing_llm.get('api_key', '')
        existing = {**existing, **body, 'llm': {**existing_llm, **new_llm}}
        user_path.write_text(yaml.dump(existing, allow_unicode=True, sort_keys=False))
        print(f'[server] user config saved to {user_path}')

        # Hot-reload using merged config (existing) so api_key is correct
        llm_new = existing.get('llm', {})
        new_api_base = llm_new.get('api_base')
        new_api_key = llm_new.get('api_key')
        new_model = llm_new.get('model', model)
        new_workspace = existing.get('workspace_dir', workspace_dir)

        new_client = openai.AsyncOpenAI(api_key=new_api_key, base_url=new_api_base)
        new_context_size = llm_new.get('context_size', 204800)
        new_agent = PiAgent(model_client=new_client, model=new_model, workspace_dir=new_workspace, debug=debug, context_size=new_context_size)
        # Copy all registered tools from the old agent
        new_agent.tools.update(agent.tools)
        # Re-register MCP tools
        for name, server in mcp_servers.items():
            our_tools = {}
            for mcp_tool in server.tools:
                from backend.mcph.tools import mcp_tool_to_our_tool
                tool = mcp_tool_to_our_tool(name, mcp_tool, server)
                our_tools[tool.name] = tool
            new_agent.register_mcp_tools(our_tools)

        ctx.client = new_client
        ctx.agent = new_agent
        ctx.workspace_dir = new_workspace
        ctx.context_size = llm_new.get('context_size', 204800)

        # Reload skills (bundled + user dirs) and update prompt builder
        # Pass the new workspace so build_system_prompt uses the user's configured path
        skills_with_config = reload_skills(new_workspace)

        return {"status": "ok", "workspace_dir": new_workspace, "model": new_model, "context_size": llm_new.get('context_size', 204800)}

    def _open_file_dialog_sync():
        """Uses osascript. Prompts: files only / folders only / cancel. Returns POSIX paths."""
        try:
            import subprocess
            script = '''
set output to ""
set selectionType to button returned of (display dialog "选择文件还是文件夹？" buttons {"文件", "文件夹", "取消"} default button 1)
if selectionType is "文件" then
    try
        set chosenFiles to choose file with multiple selections allowed
        repeat with f in chosenFiles
            set p to POSIX path of f
            set output to output & p & linefeed
        end repeat
    end try
else if selectionType is "文件夹" then
    try
        set chosenDir to choose folder
        set p to POSIX path of chosenDir
        set output to output & p & linefeed
    end try
end if
output
'''
            result = subprocess.run(
                ['osascript', '-e', script],
                capture_output=True, text=True, timeout=60
            )
            if result.returncode == 0 and result.stdout.strip():
                return [p.strip() for p in result.stdout.strip().split('\n') if p.strip()]
            return []
        except Exception as e:
            print(f"[server] file dialog error: {e}")
            return []

    @app.get("/api/open_file_dialog")
    async def open_file_dialog():
        loop = asyncio.get_running_loop()
        paths = await loop.run_in_executor(_executor, _open_file_dialog_sync)
        return {"paths": paths}

    # StaticFiles must be registered AFTER all API routes and WS so they take priority.
    # It serves index.html as SPA fallback for unmatched routes.
    public_dir = ROOT_PATH / "public"
    if public_dir.exists() and public_dir.is_dir():
        app.mount("/", StaticFiles(directory=str(public_dir), html=True), name="static")

    return app


def main():
    import uvicorn, sys
    # CLI flags override env var
    debug = "--debug" in sys.argv or os.environ.get("HIHARNESS_DEBUG", "").lower() in ("1", "true", "yes")
    port = int(os.environ.get("HIHARNESS_PORT", "8001"))
    print(f"[server] debug={debug}, port={port}")
    app = create_app(debug=debug)
    uvicorn.run(app, host="0.0.0.0", port=port)


if __name__ == "__main__":
    main()
