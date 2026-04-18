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

import yaml
import openai
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse

from backend.ws_handler import ConnectionManager, register_ws
from backend.agent_core import PiAgent
from backend.default import DEFAULT_EXTRA_SYSTEM_PROMPT, DEFAULT_SKILLS, DEFAULT_MCPS
from backend import prompt_builder
import concurrent.futures

_executor = concurrent.futures.ThreadPoolExecutor(max_workers=1)

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)


def create_app(debug: bool = False):
    app = FastAPI(title="HiHarness")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    config_path = ROOT_PATH / "config.yaml"
    print(f"[server] config path: {config_path}, exists: {config_path.exists()}")
    cd = yaml.safe_load(open(config_path)) if config_path.exists() else {}
    print(f"[server] loaded config keys: {list(cd.keys())}")

    llm_cfg = cd.get("llm", {})
    api_base = llm_cfg.get("api_base", "https://dashscope.aliyuncs.com/compatible-mode/v1")
    api_key_env = llm_cfg.get("api_key_env", "DASHSCOPE_API_KEY")
    model = llm_cfg.get("model", "qwen3.5-plus")
    print(f"[server] model={model}, api_base={api_base}")

    # Load API key: env var first, then fallback to ~/.zshrc
    api_key = os.environ.get(api_key_env)
    if not api_key:
        zshrc = Path.home() / ".zshrc"
        if zshrc.exists():
            for line in zshrc.read_text().splitlines():
                line = line.strip()
                if line.startswith("export ") and api_key_env in line and "=" in line:
                    api_key = line.split("=", 1)[1].strip().strip('"').strip("'")
                    break
        if not api_key:
            print(f"[server] WARNING: {api_key_env} not found in env or ~/.zshrc, using placeholder")
            api_key = "sk-dummy"

    print(f"[server] API key loaded: {api_key[:8]}...")

    client = openai.AsyncOpenAI(
        api_key=api_key,
        base_url=api_base,
    )

    workspace_dir = str(ROOT_PATH / "workspace")
    os.makedirs(workspace_dir, exist_ok=True)

    agent = PiAgent(
        model_client=client,
        model=model,
        workspace_dir=workspace_dir,
        debug=debug,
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

    # Load skill configs from yaml and merge into skill dicts
    skill_cfgs: dict = cd.get("skills", {})
    skills_with_config: list = []
    for skill in DEFAULT_SKILLS:
        skill_id = skill.get("id", "")
        cfg = skill_cfgs.get(skill_id, {})
        # Resolve env var values (e.g. apiKeyEnv → actual env var)
        resolved_cfg = {}
        for k, v in cfg.items():
            if isinstance(v, str) and v.endswith("Env"):
                resolved_cfg[k] = os.environ.get(v, "")
            else:
                resolved_cfg[k] = v
        skill_copy = dict(skill)
        if resolved_cfg:
            skill_copy["config"] = resolved_cfg
        skills_with_config.append(skill_copy)

    # ── Prompt builder setup ──────────────────────────────────────────────────
    prompt_builder.setup(
        workspace_dir=workspace_dir,
        model=model,
        tools={n: t for n, t in agent.tools.items()},
        skills=skills_with_config,
        mcp_servers=DEFAULT_MCPS,
    )

    ctx = Namespace(
        ROOT_PATH=ROOT_PATH,
        ws=ConnectionManager(),
        agent=agent,
        workspace_dir=workspace_dir,
        mcp_servers=mcp_servers,
    )

    register_ws(app, ctx)

    @app.get("/")
    async def index():
        return HTMLResponse("<h1>HiHarness</h1><p>Connect via WebSocket at <code>/ws</code></p>")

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
                    **{"content": s.get("content", "")}  # include content for frontend to send back
                }
                for s in DEFAULT_SKILLS
            ],
            "mcps": DEFAULT_MCPS,
        }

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

    return app


def main():
    parser = argparse.ArgumentParser(description="HiHarness Backend")
    parser.add_argument("--debug", action="store_true", help="Write latest_context.json before each LLM call")
    parser.add_argument("--port", type=int, default=8001)

    import uvicorn
    args = parser.parse_args()
    print(f"[server] debug={args.debug}, port={args.port}")
    app = create_app(debug=args.debug)
    uvicorn.run(app, host="0.0.0.0", port=args.port)


if __name__ == "__main__":
    main()
