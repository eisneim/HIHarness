"""
PiAgent Core - Adapted for HiHarness
Receives context from frontend state, executes agent loop, streams events via callback.
"""
import json
import os
import asyncio
import inspect
from typing import Dict, List, Any, Callable, Optional, Awaitable
from types import SimpleNamespace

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
    inject_skill_into_messages,
    get_skill_allowed_tools,
    get_skill_model_override,
    extract_skill_names,
)
from backend import prompt_builder


class PiAgent:
    def __init__(
        self,
        model_client: Any,
        model: str = "qwen3.5-plus",
        max_iterations: int = 30,
        workspace_dir: Optional[str] = None,
    ):
        self.model_client = model_client
        self.model = model
        self.max_iterations = max_iterations
        self.Role = Role
        self.workspace_dir = workspace_dir or os.getcwd()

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
        }

    def register_mcp_tools(self, tools: Dict[str, Tool]) -> None:
        """Register MCP tools alongside built-in tools."""
        for name, tool in tools.items():
            if name not in self.tools:
                self.tools[name] = tool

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

    def build_messages_from_state(self, state: Dict) -> List[Dict]:
        """Convert frontend state to OpenAI messages format.

        After building the messages list from frontend state, auto-inject
        enabled skills with `userInvocable=False` as meta user messages.
        Skills with `allowedTools` or `model` overrides are noted in logs.
        """
        messages = []
        tasks = state.get("tasks", [])

        for task in tasks:
            task_enabled = task.get("enabled", True)
            for item in task.get("items", []):
                if not task_enabled or not item.get("enabled", True):
                    continue

                item_type = item.get("type")
                role = item.get("role")
                content = item.get("content", "")

                if item_type in ("user", "system") and role in ("user", None):
                    messages.append({"role": "user", "content": content})

                elif item_type in ("assistant", "system_assistant", "system"):
                    if item_type == "assistant" or (item_type == "system" and role == "assistant"):
                        tool_calls = item.get("tool_calls")
                        reasoning = item.get("reasoning")
                        msg = {"role": "assistant", "content": content or ""}
                        if reasoning:
                            msg["reasoning_content"] = reasoning
                        if tool_calls:
                            msg["tool_calls"] = tool_calls
                        messages.append(msg)

                elif item_type in ("tool_exec", "tool"):
                    messages.append({
                        "role": "tool",
                        "tool_call_id": item.get("tool_call_id", ""),
                        "content": content or ""
                    })

        system_prompt = state.get("systemPrompt", "").strip()

        # ── Build system prompt via prompt_builder ──────────────────────────────
        # Filter to only enabled tools from frontend state.
        # Frontend sends tools as [{id, enabled}] array; we match against our tool dict.
        frontend_tool_map = {t["id"]: t for t in state.get("tools", [])}
        enabled_tools = {
            name: tool
            for name, tool in self.tools.items()
            if frontend_tool_map.get(name, {}).get("enabled", True)
        }

        # ── Skill enabled state (frontend toggles + DEFAULT_SKILLS base) ─────────
        # Build merged list before passing to prompt builder.
        frontend_skill_map = {s["id"]: s for s in state.get("skills", [])}
        enabled_skills = []
        for skill in DEFAULT_SKILLS:
            skill_id = skill.get("id", "")
            fe_skill = frontend_skill_map.get(skill_id, {})
            enabled = fe_skill.get("enabled", skill.get("enabled", True))
            skill_copy = dict(skill)  # copy so we don't mutate DEFAULT_SKILLS
            skill_copy["enabled"] = enabled
            enabled_skills.append(skill_copy)

        prompt_sections = prompt_builder.build_system_prompt(
            user_system_prompt=system_prompt,
            include_static=True,
            include_dynamic=True,
            enabled_tools=enabled_tools,
            enabled_skills=enabled_skills,
        )
        if prompt_sections:
            system_content = "\n\n".join(prompt_sections)
            messages.insert(0, {"role": "system", "content": system_content})

        # ── Skill injection ──────────────────────────────────────────────────
        # Auto-inject always-on (userInvocable=False) skills into the message
        # list as meta user messages. User-invocable skills are injected
        # separately when a slash command is detected.
        messages = inject_skill_into_messages(enabled_skills, messages, enabled_only=True)

        # ── Skill metadata (logged for observability) ───────────────────────
        skill_tools = get_skill_allowed_tools(enabled_skills)
        if skill_tools:
            print(f"[skills] allowedTools from enabled skills: {skill_tools}")

        skill_model = get_skill_model_override(enabled_skills)
        if skill_model:
            print(f"[skills] model override from highest-priority skill: {skill_model}")
            # NOTE: model override is noted here; apply it in the run() loop
            # by checking `self.model` vs the override before each API call.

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

        messages = self.build_messages_from_state(state)
        messages.append({"role": "user", "content": user_input})

        try:
            while iteration < self.max_iterations:
                iteration += 1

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
                        reasoning_content=reasoning_content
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
                    reasoning = getattr(assistant_message, 'reasoning_content', '') or ""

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

                        if use_stream:
                            await callback({
                                "type": "tool_execution_result",
                                "taskId": task_id,
                                "tool_name": tool_call.function.name,
                                "result": result
                            })

                        messages.append({
                            "role": "tool",
                            "tool_call_id": tool_call.id,
                            "content": result
                        })

                    continue

                else:
                    final_response = assistant_message.content or ""
                    reasoning = getattr(assistant_message, 'reasoning_content', '') or ""
                    messages.append({"role": "assistant", "content": final_response, "reasoning_content": reasoning})

                    if use_stream:
                        await callback({"type": "done", "taskId": task_id, "final_content": final_response})
                    break

            return final_response

        except Exception as e:
            if callback:
                await callback({"type": "error", "taskId": task_id, "error": str(e)})
            raise
