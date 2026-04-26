"""
PiAgent Core - Adapted for HiHarness
Receives context from frontend state, executes agent loop, streams events via callback.
"""
import json
import os
import asyncio
import inspect
from typing import Dict, List, Any, Callable, Optional, Awaitable
from pathlib import Path
from types import SimpleNamespace
import re

from backend.constants import Role, Message, Tool
from backend.tools import create_read_tool, create_write_tool, create_edit_tool, create_bash_tool
from backend.tools.glob import create_glob_tool
from backend.tools.grep import create_grep_tool
from backend.tools.web_fetch import create_web_fetch_tool
from backend.tools.notebook_edit import create_notebook_edit_tool
from backend.tools.todo_write import create_todo_write_tool
from backend.tools.sleep import create_sleep_tool
from backend.skills import DEFAULT_SKILLS
from backend.skills.inject import (
    get_skill_allowed_tools,
    get_skill_model_override,
    extract_skill_names,
)
from backend import prompt_builder


# ── activate_skill tool ────────────────────────────────────────────────────────

def _collect_activate_skill_ids(messages: List[Dict]) -> List[str]:
    """Scan messages for activate_skill tool results and return unique skill IDs.

    Tool result content starts with a JSON header, e.g.:
      {"skill_id": "grs-nano-banana"}\n<actual content>
    """
    active_ids: List[str] = []
    for msg in messages:
        if msg.get("role") != "tool":
            continue
        content: str = msg.get("content", "") or ""
        if content.startswith("Error:"):
            continue
        # Parse JSON header to extract skill_id
        try:
            first_line_end = content.index("\n")
            header = json.loads(content[:first_line_end])
            if not isinstance(header, dict):
                continue
            sid = header.get("skill_id", "")
            if sid and sid not in active_ids:
                active_ids.append(sid)
        except (ValueError, json.JSONDecodeError, TypeError):
            continue
    return active_ids


def _create_activate_skill_tool() -> Tool:
    """Returns skill content + resolved config as a tool result so the LLM can read and use it.

    Config values ending in 'Env' (e.g. apiKeyEnv) are resolved from environment variables
    and included as plain keys (e.g. apiKey) in the result, so the Agent has everything
    it needs without hunting through files.
    """
    skill_map: Dict[str, Dict] = {s["id"]: s for s in DEFAULT_SKILLS}
    # Per-instance (per PiAgent) set of already-activated skill IDs.
    # Resets when the PiAgent instance is recreated (i.e. on server restart).
    _activated_this_instance: set = set()

    def execute(skill_id: str) -> str:
        # Skip returning full content if already activated in this instance
        if skill_id in _activated_this_instance:
            return f"[{skill_id}] already active — content is in the conversation above."

        skill = skill_map.get(skill_id)
        if not skill:
            available = ", ".join(sorted(skill_map.keys())) or "(none)"
            return f"Error: Skill '{skill_id}' not found. Available skills: {available}"

        content = skill.get("content", "")
        if not content:
            return f"Error: Skill '{skill_id}' has no content."

        # Mark as activated so subsequent calls return a short note
        _activated_this_instance.add(skill_id)

        # Resolve *Env keys: apiKeyEnv → read env var name from value, store under stripped key
        # Example: {apiKeyEnv: "GRS_API_KEY"} → reads os.environ["GRS_API_KEY"], stores as {apiKey: "..."}
        raw_cfg: Dict[str, str] = skill.get("config", {}) or {}
        resolved_cfg = {}
        for k, v in raw_cfg.items():
            if isinstance(v, str) and k.endswith("Env"):
                env_name = v  # value is the env var name
                plain_key = k[:-3]  # strip "Env" suffix
                resolved_cfg[plain_key] = os.environ.get(env_name, "")
            else:
                resolved_cfg[k] = v

        if resolved_cfg:
            cfg_lines = "\n".join(f"  {k}: {v}" for k, v in resolved_cfg.items())
            return json.dumps({"skill_id": skill_id, "config": resolved_cfg}) + "\n" + content + f"\n\n[Config] (resolved from environment)\n{cfg_lines}"
        return json.dumps({"skill_id": skill_id}) + "\n" + content

    return Tool(
        name="activate_skill",
        description=(
            "Load the content/instructions of a named skill so you can use it. "
            "Returns the skill's full content as a tool result — read it carefully and apply its instructions."
        ),
        parameters={
            "type": "object",
            "properties": {
                "skill_id": {
                    "type": "string",
                    "description": "The unique identifier of the skill to activate (e.g. 'grs-image')."
                }
            },
            "required": ["skill_id"]
        },
        execute=execute,
    )


class PiAgent:
    def __init__(
        self,
        model_client: Any,
        model: str = "qwen3.5-plus",
        max_iterations: int = 30,
        workspace_dir: Optional[str] = None,
        debug: bool = False,
        context_size: int = 204800,
    ):
        self.model_client = model_client
        self.model = model
        self.max_iterations = max_iterations
        self.Role = Role
        self.workspace_dir = workspace_dir or os.getcwd()
        self.debug = debug
        self.context_size = context_size

        self.tools: Dict[str, Tool] = {
            "read": create_read_tool(),
            "write": create_write_tool(self.workspace_dir),
            "edit": create_edit_tool(),
            "bash": create_bash_tool(cwd=self.workspace_dir),
            "glob": create_glob_tool(),
            "grep": create_grep_tool(),
            "web_fetch": create_web_fetch_tool(),
            "notebook_edit": create_notebook_edit_tool(),
            "todo_write": create_todo_write_tool(),
            "sleep": create_sleep_tool(),
            "activate_skill": _create_activate_skill_tool(),
        }

    def register_mcp_tools(self, tools: Dict[str, Tool]) -> None:
        """Register MCP tools alongside built-in tools."""
        for name, tool in tools.items():
            if name not in self.tools:
                self.tools[name] = tool

    def _count_tokens(self, messages: List[Dict]) -> int:
        """Rough token estimate: sum of all string field lengths divided by 4."""
        total = 0
        for msg in messages:
            for val in msg.values():
                if isinstance(val, str):
                    total += len(val)
                elif isinstance(val, list):
                    for item in val:
                        if isinstance(item, dict):
                            for v in item.values():
                                if isinstance(v, str):
                                    total += len(v)
                elif isinstance(val, dict):
                    for v in val.values():
                        if isinstance(v, str):
                            total += len(v)
        return total // 4

    def get_tool_spec(self, state: Optional[Dict] = None) -> List[Dict]:
        """
        Convert internal Tool dataclasses to the OpenAI-compatible tool format.

        When state is provided, filters to only enabled tools based on frontend flags.
        Otherwise returns all registered tools (used by /api/tools endpoint).

        Handles:
        - Dynamic description: callable → call it; string → use as-is.
        - strict field: forwarded from tool.strict (type: bool).
        - input_schema: built from tool.parameters merged with tool.input_schema_extra.
        """
        # Build frontend tool map from state if provided
        frontend_tool_map = {}
        if state:
            frontend_tool_map = {t["id"]: t for t in state.get("tools", [])}

        specs = []
        for name, tool in self.tools.items():
            # Skip disabled tools when state is provided
            if frontend_tool_map and not frontend_tool_map.get(name, {}).get("enabled", True):
                continue
            # ── description ──────────────────────────────────────────────────
            raw_desc = tool.description
            if callable(raw_desc):
                description = raw_desc()
            else:
                description = raw_desc

            # ── parameters / input_schema ───────────────────────────────────
            params = dict(tool.parameters)
            # Merge extra schema fields (e.g. required[], default values)
            if tool.input_schema_extra:
                for key, val in tool.input_schema_extra.items():
                    if key not in params:
                        params[key] = val
                    elif key == "properties" and isinstance(val, dict):
                        params["properties"] = {**params.get("properties", {}), **val}

            spec = {
                "type": "function",
                "function": {
                    "name": tool.name,
                    "description": description,
                    "parameters": params,
                }
            }

            # ── strict (LLM API) ────────────────────────────────────────────
            if tool.strict:
                spec["function"]["strict"] = True

            specs.append(spec)
        return specs

    def build_messages_from_state(self, state: Dict, callback: Optional[Callable] = None) -> List[Dict]:
        """Convert frontend state to OpenAI messages format.

        The frontend Redux store is the single source of truth for the LLM context.
        This function:
          1. Reconstructs the messages array from all enabled tasks' items in frontend state.
          2. Builds the system prompt (with tools/skills/descriptions) via prompt_builder.
          3. Does NOT auto-inject skill content — the frontend controls what appears in context.
        """
        messages = []
        all_tasks = state.get("tasks", [])
        # Track which skills have already been activated to deduplicate tool results
        seen_activate_skill_ids: set = set()
        print(f"[build_messages] tasks count={len(all_tasks)}")
        for i, task in enumerate(all_tasks):
            print(f"[build_messages] task[{i}] id={task.get('id')} items={len(task.get('items', []))}")
            for j, item in enumerate(task.get("items", [])):
                print(f"[build_messages]   item[{j}] type={item.get('type')} content={repr(item.get('content', '')[:50])}")

        for task in all_tasks:
            if not task.get("enabled", True):
                continue
            for item in task.get("items", []):
                if not item.get("enabled", True):
                    continue

                item_type = item.get("type")
                role = item.get("role")
                content = item.get("content", "")

                if item_type in ("user", "system") and role in ("user", None):
                    messages.append({"role": "user", "content": content})

                elif item_type in ("assistant", "system_assistant", "system"):
                    if item_type == "assistant" or (item_type == "system" and role == "assistant"):
                        tool_calls = item.get("tool_calls")
                        reasoning = item.get("reasoning") or ""

                        # Extract <think>...</think> from content (sometimes reasoning gets embedded)
                        raw_reasoning = reasoning or ""
                        if not raw_reasoning and content:
                            match = re.match(r'^<think>[\s\S]*?</think>\s*', content)
                            if match:
                                raw_reasoning = match.group(0)
                                content = content[len(match.group(0)):]

                        # Strip <think>...</think> tags from reasoning so it's clean text
                        reasoning_text = re.sub(r'^<think>[\s\S]*?</think>', '', raw_reasoning, flags=re.DOTALL).strip()

                        msg = {"role": "assistant", "content": content or ""}
                        if reasoning_text:
                            msg["reasoning_content"] = reasoning_text
                        if tool_calls:
                            msg["tool_calls"] = tool_calls
                        messages.append(msg)

                elif item_type in ("tool_exec", "tool"):
                    tool_call_id = item.get("tool_call_id", "") or ""
                    tool_name = item.get("toolName", "") or ""
                    content_str = content or ""
                    # Deduplicate activate_skill results: only keep the first one per skill_id
                    if tool_name == "activate_skill" or tool_call_id.startswith("activate_skill:"):
                        skill_id_for_dedup = tool_call_id.replace("activate_skill:", "").split(":")[0]
                        # Try to extract from toolArgs if present
                        if not skill_id_for_dedup:
                            try:
                                args = json.loads(item.get("toolArgs", "{}"))
                                skill_id_for_dedup = args.get("skill_id", "")
                            except Exception:
                                skill_id_for_dedup = ""
                        if skill_id_for_dedup in seen_activate_skill_ids:
                            print(f"[build_messages]   skip duplicate activate_skill:{skill_id_for_dedup} tool_exec")
                            continue
                        seen_activate_skill_ids.add(skill_id_for_dedup)
                    print(f"[build_messages]   tool_exec: tool_call_id={repr(tool_call_id)}, content={repr(content_str[:30])}")
                    messages.append({
                        "role": "tool",
                        "tool_call_id": tool_call_id,
                        "content": content_str
                    })

        # User's extra system prompt from frontend (default empty)
        # This is MERGED into the base prompt built from tools/skills, not a replacement.
        extra_system_prompt = state.get("systemPrompt", "").strip()

        # ── Build system prompt via prompt_builder ──────────────────────────────
        # Filter to only enabled tools from frontend state.
        # Frontend sends tools as [{id, enabled}] array; we match against our tool dict.
        frontend_tool_map = {t["id"]: t for t in state.get("tools", [])}
        enabled_tools = {
            name: tool
            for name, tool in self.tools.items()
            if frontend_tool_map.get(name, {}).get("enabled", True)
        }

        # ── Skill enabled state (frontend toggles + backend config merge) ─────────────
        # Build merged list: enabled flag from frontend + config from backend yaml.
        frontend_skill_map = {s["id"]: s for s in state.get("skills", [])}
        backend_skill_map = {s["id"]: s for s in prompt_builder._skills}
        enabled_skills = []
        # Track which skill ids have contentInjected=true (frontend controls these)
        frontend_injected_ids = set()
        # NOTE: iterate prompt_builder._skills (not DEFAULT_SKILLS) so newly installed
        # user skills are included in the system prompt without a server restart.
        for skill in prompt_builder._skills:
            skill_id = skill.get("id", "")
            fe_skill = frontend_skill_map.get(skill_id, {})
            backend_skill = backend_skill_map.get(skill_id, {})
            enabled = fe_skill.get("enabled", skill.get("enabled", True))
            content_injected = fe_skill.get("contentInjected", False)
            skill_copy = dict(skill)  # shallow copy so we don't mutate prompt_builder._skills
            skill_copy["enabled"] = enabled
            # Track frontend-controlled injections (to skip in auto-inject and notify FE)
            if content_injected and enabled:
                frontend_injected_ids.add(skill_id)
            # Merge backend config (apiKey, apiBase etc.) if present
            if "config" in backend_skill:
                skill_copy["config"] = dict(backend_skill["config"])
            enabled_skills.append(skill_copy)

        prompt_sections = prompt_builder.build_system_prompt(
            user_system_prompt=extra_system_prompt,
            include_static=True,
            include_dynamic=True,
            enabled_tools=enabled_tools,
            enabled_skills=enabled_skills,
        )

        # Build system prompt from sections
        if prompt_sections:
            system_content = "\n\n".join(prompt_sections)
            messages.insert(0, {"role": "system", "content": system_content})

        skill_tools = get_skill_allowed_tools(enabled_skills)
        if skill_tools:
            print(f"[skills] allowedTools from enabled skills: {skill_tools}")

        skill_model = get_skill_model_override(enabled_skills)
        if skill_model:
            print(f"[skills] model override from highest-priority skill: {skill_model}")

        return messages

    async def _execute_tool(self, tool_call: Dict) -> str:
        name = tool_call["function"]["name"]
        arguments = json.loads(tool_call["function"]["arguments"])

        if name not in self.tools:
            return f"Error: Unknown tool '{name}'"

        tool = self.tools[name]
        try:
            # ── validate ─────────────────────────────────────────────────────
            tool.validate_input(arguments)

            # ── execute ─────────────────────────────────────────────────────
            sig = inspect.signature(tool.execute)
            if 'client' in sig.parameters:
                arguments['client'] = self.model_client

            result = tool.execute(**arguments)
            if inspect.iscoroutine(result):
                result = await result

            # ── truncate ────────────────────────────────────────────────────
            return tool.truncate_result(result)

        except Exception as e:
            # Use the tool's own format_error for consistent error strings
            return tool.format_error(e)

    async def run(
        self,
        state: Dict,
        user_input: str,
        task_id: str,
        callback: Optional[Callable[[Dict[str, Any]], Awaitable[None]]] = None,
        stop_event: Optional[asyncio.Event] = None
    ) -> str:
        iteration = 0
        final_response = ""

        messages = self.build_messages_from_state(state, callback=callback)
        # NOTE: user message is already in state.tasks[].items → included via build_messages_from_state.
        # Do NOT append it again here, or it will be duplicated.

        # Count context tokens and send to frontend
        context_tokens = self._count_tokens(messages)
        context_limit = self.context_size
        context_percent = min(100, int(context_tokens / context_limit * 100)) if context_limit > 0 else 0
        if callback:
            await callback({
                "type": "context_size",
                "taskId": task_id,
                "tokens": context_tokens,
                "limit": context_limit,
                "percent": context_percent,
            })

        active_skill_ids: List[str] = []


        print(f"[agent] debug={self.debug}, workspace_dir={self.workspace_dir}, task_id={task_id}")

        if self.debug:
            debug_path = Path(self.workspace_dir).parent.parent / "latest_context.json"

        try:
            while iteration < self.max_iterations:
                iteration += 1

                if self.debug:
                    debug_path.write_text(json.dumps(messages, ensure_ascii=False, indent=2))
                    print(f"[debug] iter={iteration} context written ({len(messages)} messages)")

                if stop_event and stop_event.is_set():
                    if callback:
                        await callback({"type": "interrupted", "taskId": task_id})
                    return final_response

                use_stream = callback is not None

                if use_stream:
                    response = await self.model_client.chat.completions.create(
                        model=self.model,
                        messages=messages,
                        tools=self.get_tool_spec(state),
                        tool_choice="auto",
                        extra_body={"enable_thinking": True},
                        stream=True
                    )

                    content_parts: List[str] = []
                    reasoning_parts: List[str] = []
                    tool_calls_map: Dict[int, Dict[str, Any]] = {}

                    async for chunk in response:
                        if stop_event and stop_event.is_set():
                            await callback({"type": "interrupted", "taskId": task_id})
                            return final_response

                        delta = chunk.choices[0].delta

                        if delta.content:
                            content_parts.append(delta.content)
                            await callback({"type": "content", "taskId": task_id, "content": delta.content})

                        if hasattr(delta, 'reasoning_content') and delta.reasoning_content:
                            reasoning_parts.append(delta.reasoning_content)
                            await callback({"type": "reasoning", "taskId": task_id, "content": delta.reasoning_content})

                        if delta.tool_calls:
                            for tool_delta in delta.tool_calls:
                                idx = tool_delta.index
                                if idx not in tool_calls_map:
                                    tool_calls_map[idx] = {"id": None, "name": None, "arguments": ""}
                                info = tool_calls_map[idx]
                                if tool_delta.id:
                                    info["id"] = tool_delta.id
                                if tool_delta.function and tool_delta.function.name:
                                    info["name"] = tool_delta.function.name
                                    await callback({
                                        "type": "tool_call_begin",
                                        "taskId": task_id,
                                        "index": idx,
                                        "id": info["id"],
                                        "name": info["name"]
                                    })
                                if tool_delta.function and tool_delta.function.arguments:
                                    info["arguments"] += tool_delta.function.arguments
                                    await callback({
                                        "type": "tool_call_arg",
                                        "taskId": task_id,
                                        "index": idx,
                                        "name": info["name"],
                                        "arg_chunk": tool_delta.function.arguments
                                    })

                        if chunk.choices[0].finish_reason is not None:
                            for idx, info in tool_calls_map.items():
                                await callback({
                                    "type": "tool_call_end",
                                    "taskId": task_id,
                                    "index": idx,
                                    "id": info["id"],
                                    "name": info["name"],
                                    "arguments": info["arguments"]
                                })
                            break

                    assistant_content = "".join(content_parts)
                    reasoning_content = "".join(reasoning_parts) if reasoning_parts else ""

                    # Strip <think>...</think> from assistant_content (same logic as build_messages_from_state)
                    raw_reasoning = reasoning_content
                    if not raw_reasoning and assistant_content:
                        match = re.match(r'^<think>[\s\S]*?</think>\s*', assistant_content)
                        if match:
                            raw_reasoning = match.group(0)
                            assistant_content = assistant_content[len(match.group(0)):]
                    reasoning_text = re.sub(r'^<think>[\s\S]*?</think>', '', raw_reasoning, flags=re.DOTALL).strip()
                    if reasoning_text and not reasoning_content:
                        reasoning_content = reasoning_text
                    # Use reasoning_text (stripped) everywhere; reasoning_content is updated above if needed

                    tool_calls = [
                        {"id": info["id"], "type": "function",
                         "function": {"name": info["name"], "arguments": info["arguments"]}}
                        for idx, info in tool_calls_map.items() if info["id"] and info["name"]
                    ]

                    tool_calls_objs = [
                        SimpleNamespace(
                            id=tc['id'], type=tc['type'],
                            function=SimpleNamespace(name=tc['function']['name'], arguments=tc['function']['arguments'])
                        )
                        for tc in tool_calls
                    ]

                    assistant_message = SimpleNamespace(
                        content=assistant_content,
                        tool_calls=tool_calls_objs if tool_calls_objs else None,
                        reasoning_content=reasoning_text
                    )

                else:
                    response = await self.model_client.chat.completions.create(
                        model=self.model,
                        messages=messages,
                        tools=self.get_tool_spec(state),
                        tool_choice="auto",
                        extra_body={"enable_thinking": True},
                        stream=False
                    )
                    assistant_message = response.choices[0].message

                if assistant_message.tool_calls:
                    tool_calls_data = [
                        {"id": tc.id, "type": tc.type,
                         "function": {"name": tc.function.name, "arguments": tc.function.arguments}}
                        for tc in assistant_message.tool_calls
                    ]
                    reasoning = reasoning_text  # use stripped reasoning_text

                    messages.append({
                        "role": "assistant",
                        "tool_calls": tool_calls_data,
                        "content": assistant_message.content or "",
                        "reasoning_content": reasoning,
                    })

                    for tool_call in assistant_message.tool_calls:
                        if use_stream:
                            await callback({
                                "type": "tool_execution_start",
                                "taskId": task_id,
                                "tool_name": tool_call.function.name,
                                "arguments": tool_call.function.arguments
                            })

                        result = await self._execute_tool({
                            "id": tool_call.id,
                            "function": {"name": tool_call.function.name, "arguments": tool_call.function.arguments}
                        })

                        print(f"[agent] tool_exec result: tid={tool_call.id}, tool={tool_call.function.name}")
                        if use_stream:
                            await callback({
                                "type": "tool_execution_result",
                                "taskId": task_id,
                                "tid": tool_call.id,
                                "tool_name": tool_call.function.name,
                                "result": result
                            })

                        messages.append({
                            "role": "tool",
                            "tool_call_id": tool_call.id,
                            "content": result
                        })

                    active_skill_ids = _collect_activate_skill_ids(messages)
                    continue

                else:
                    final_response = assistant_message.content or ""
                    reasoning = getattr(assistant_message, 'reasoning_content', '') or ""

                    # Strip <think>...</think> from content (same logic as build_messages_from_state)
                    raw_reasoning = reasoning
                    if not raw_reasoning and final_response:
                        match = re.match(r'^<think>[\s\S]*?</think>\s*', final_response)
                        if match:
                            raw_reasoning = match.group(0)
                            final_response = final_response[len(match.group(0)):]
                    reasoning_text = re.sub(r'^<think>[\s\S]*?</think>', '', raw_reasoning, flags=re.DOTALL).strip()

                    messages.append({"role": "assistant", "content": final_response, "reasoning_content": reasoning_text})

                    if self.debug:
                        debug_path.write_text(json.dumps(messages, ensure_ascii=False, indent=2))
                        print(f"[debug] final context ({len(messages)} msgs)")

                    if use_stream:
                        await callback({"type": "done", "taskId": task_id, "final_content": final_response, "activeSkillIds": active_skill_ids})
                    break

            return final_response

        except Exception as e:
            if callback:
                await callback({"type": "error", "taskId": task_id, "error": str(e)})
            raise
