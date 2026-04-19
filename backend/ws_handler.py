"""
WebSocket handler for HiHarness.
Receives full state from frontend, runs agent, streams events back.
"""
import os
# MUST clear proxy vars first - causes 403 on WebSocket otherwise
os.environ['all_proxy'] = ''
os.environ['ALL_PROXY'] = ''
os.environ['http_proxy'] = ''
os.environ['HTTP_PROXY'] = ''
os.environ['https_proxy'] = ''
os.environ['HTTPS_PROXY'] = ''

import asyncio
import json
import logging
import time
import secrets
from typing import Dict, Optional, Any
from fastapi import WebSocket, WebSocketDisconnect
from fastapi import Query


logger = logging.getLogger('ws_handler')


class ConnectionManager:
    def __init__(self):
        self.active_connections: Dict[str, Any] = {}

    async def connect(self, websocket, requested_client_id: Optional[str] = None) -> str:
        await websocket.accept()
        client_id = requested_client_id if requested_client_id and len(requested_client_id) > 4 else secrets.token_hex(4)
        self.active_connections[client_id] = websocket
        await websocket.send_json({"type": "auth", "client_id": client_id})
        return client_id

    def disconnect(self, client_id: str):
        self.active_connections.pop(client_id, None)

    def get_connection(self, client_id: str):
        return self.active_connections.get(client_id)

    async def send(self, client_id: str, message: dict):
        ws = self.get_connection(client_id)
        if ws:
            try:
                await ws.send_json(message)
            except Exception:
                pass


def register_ws(app, ctx):
    manager = ctx.ws
    # NOTE: ctx.agent is captured at startup. For hot-reload to work,
    # always access via ctx.agent inside message handlers, not via closure.

    @app.websocket("/ws")
    async def websocket_endpoint(websocket: WebSocket, client_id: Optional[str] = Query(None)):
        try:
            cid = await manager.connect(websocket, requested_client_id=client_id)
            logger.info(f"Client {cid} connected")
            stop_events: Dict[str, asyncio.Event] = {}

            while True:
                data = await websocket.receive_text()
                msg = json.loads(data)
                msg_type = msg.get("type")
                logger.info(f"[WS] msg_type={msg_type}")

                if msg_type == "agent_chat":
                    state = msg.get("state", {})
                    task_id = msg.get("taskId", "")
                    prompt = msg.get("prompt", "").strip()
                    tasks_count = len(state.get("tasks", []))
                    print(f"[ws] agent_chat: taskId={task_id}, prompt={repr(prompt)}, state.tasks count={tasks_count}")

                    if not prompt:
                        await manager.send(cid, {"type": "error", "error": "Prompt is empty"})
                        continue

                    stop_events[task_id] = asyncio.Event()
                    asyncio.create_task(
                        _handle_agent_chat(cid, task_id, prompt, state, ctx, manager, stop_events)
                    )

                elif msg_type == "agent_stop":
                    task_id = msg.get("taskId", "")
                    if task_id in stop_events:
                        stop_events[task_id].set()

                elif msg_type == "ping":
                    await manager.send(cid, {"type": "pong"})

                else:
                    await manager.send(cid, {"type": "error", "error": f"Unknown msg type: {msg_type}"})

        except WebSocketDisconnect as e:
            logger.info(f"Client disconnected (code={e.code})")
        finally:
            try:
                await websocket.close(code=1001)
            except RuntimeError:
                # Socket already closed after WebSocketDisconnect — harmless
                pass
            manager.disconnect(cid)


async def _handle_agent_chat(
    client_id: str,
    task_id: str,
    prompt: str,
    state: Dict,
    ctx,
    manager: ConnectionManager,
    stop_events: Dict
):
    # Always resolve agent from ctx to pick up hot-reload changes
    agent = ctx.agent
    # Debug: save raw state sent from frontend for comparison with built context
    if getattr(agent, 'debug', False):
        import json, os
        from pathlib import Path
        debug_dir = Path(__file__).parent.parent
        store_path = debug_dir / "latest_store.json"
        store_path.write_text(json.dumps(state, ensure_ascii=False, indent=2))
        print(f"[debug] store sent by client written to {store_path} ({state.get('tasks', []).__len__()} tasks)")

    stop_event = stop_events.get(task_id)

    async def stream_callback(data: Dict):
        taskId = data.pop("taskId", task_id)
        t = data["type"]

        if t == "reasoning":
            await manager.send(client_id, {
                "type": "WS_LLM_CHUNK_THINK",
                "data": {"taskId": taskId, "text": data["content"]}
            })
        elif t == "content":
            await manager.send(client_id, {
                "type": "WS_LLM_CHUNK",
                "data": {"taskId": taskId, "text": data["content"]}
            })
        elif t == "tool_call_begin":
            await manager.send(client_id, {
                "type": "WS_LLM_TOOL_CALL",
                "data": {
                    "taskId": taskId,
                    "name": data["name"],
                    "tid": data.get("id"),
                    "arguments_text": "",
                    "status": "calling"
                }
            })
        elif t == "tool_call_arg":
            await manager.send(client_id, {
                "type": "WS_LLM_TOOL_ARG",
                "data": {
                    "taskId": taskId,
                    "name": data["name"],
                    "arg_chunk": data["arg_chunk"]
                }
            })
        elif t == "tool_execution_result":
            print(f"[ws] tool_execution_result: tid={data.get('tid')}, tool={data['tool_name']}")
            await manager.send(client_id, {
                "type": "WS_LLM_TOOL_EXEC",
                "data": {
                    "taskId": taskId,
                    "tid": data.get("tid"),
                    "name": data["tool_name"],
                    "result": data["result"],
                    "status": "done"
                }
            })
        elif t == "skill_activated":
            print(f"[ws] skill_activated: skillId={data.get('skillId')}")
            await manager.send(client_id, {
                "type": "WS_LLM_SKILL_ACTIVATED",
                "data": {
                    "skillId": data.get("skillId"),
                }
            })
        elif t == "context_size":
            await manager.send(client_id, {
                "type": "WS_CONTEXT_SIZE",
                "data": {
                    "taskId": data.get("taskId"),
                    "tokens": data.get("tokens"),
                    "limit": data.get("limit"),
                    "percent": data.get("percent"),
                }
            })
        elif t == "done":
            await manager.send(client_id, {
                "type": "WS_LLM_DONE",
                "data": {
                    "taskId": taskId,
                    "text": data["final_content"],
                    "activeSkillIds": data.get("activeSkillIds", []),
                    "time": time.time()
                }
            })
        elif t == "interrupted":
            await manager.send(client_id, {
                "type": "WS_LLM_INTERRUPTED",
                "data": {"taskId": taskId}
            })
        elif t == "error":
            await manager.send(client_id, {
                "type": "WS_ERROR",
                "data": {"taskId": taskId, "error": data["error"]}
            })

    await manager.send(client_id, {
        "type": "WS_LLM_START",
        "data": {"taskId": task_id, "time": time.time()}
    })
    await asyncio.sleep(0)

    result = await agent.run(
        state=state,
        user_input=prompt,
        task_id=task_id,
        callback=stream_callback,
        stop_event=stop_event
    )
    logger.info(f"[Agent] task {task_id} done, result length: {len(result)}")

    stop_events.pop(task_id, None)
