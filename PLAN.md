# HiHarness - 实施计划

## 阶段 1: 基础框架 ✅ 完成
- [x] 后端: FastAPI + WebSocket 基础结构 (`server.py`, `ws_handler.py`)
- [x] 前端: Vite + React + Redux 基础结构 (`index.jsx`, `websocket.jsx`, `vite.config.js`)
- [x] 三栏布局骨架 (`PageChat.jsx`)
- [x] WS 连接与状态同步 (修复 `Query(None)` 403 + `WebSocketDisconnect` 报错)
- [x] localStorage 持久化 + 服务器配置同步 (`_initFromServer`)

## 阶段 2: 核心功能 ✅ 完成
- [x] PiAgent 接入 (`agent_core.py` + `tools/read.py`, `write.py`, `edit.py`, `bash.py`)
- [x] Col 2 / Col 3 分离：ConfigList(列表) + DetailView(详情) + 共享详情面板
- [x] Tool 启用/禁用 toggle（DetailView 顶部）
- [x] Task/Item checkbox 勾选控制（reducer `rd.context.jsx`）
- [x] Tab 区域切换（系统/工具/技能/MCP）

## 阶段 3: 配置管理 ✅ 完成
- [x] `backend/default.py` 存储默认值
- [x] `GET /api/config` 返回 tools / skills / mcps / systemPrompt
- [x] 前端 Reset 按钮：清 localStorage + fetch 服务器配置 + 重置 state
- [x] Skills 目录支持子目录形式 (`skills/<name>/SKILL.md`) + yaml frontmatter 解析
- [x] Skills params 解析 (`config.properties` / 顶级 `params`)

## 阶段 4: Claude Code 参考实现 ✅ 完成

> 参考源码：`/Users/teli/www/agentic/claudeCode/claude-code-haha/src/`

### 4.1 Tool 定义模式 ✅ 完成
- [x] `backend/constants.py` — Tool dataclass 加 `strict` / `max_result_size` / `input_schema_extra`
- [x] `backend/tools/base.py` — `validate_input()` / `truncate_result()` / `format_error()` 共享函数
- [x] `backend/tools/read.py` / `write.py` / `edit.py` / `bash.py` — 加 `required` / `default` / 丰富 description / `strict=True`（除 bash）
- [x] `backend/agent_core.py` — `get_tool_spec()` 支持 `strict` + `input_schema_extra`；`_execute_tool()` 调用 validate/truncate/format_error

### 4.2 Skill 加载机制 ✅ 完成
- [x] `backend/skills/__init__.py` — 完整 Claude Code frontmatter 解析 (whenToUse, allowedTools, model, disableNonInteractive, hooks, context, agent, paths, userInvocable, source)
- [x] `backend/skills/loadBundledSkills.py` — Python 模块形式 bundled skills
- [x] `backend/skills/inject.py` — `inject_skill_into_messages()` / `get_skill_allowed_tools()` / `get_skill_model_override()`
- [x] `backend/agent_core.py` — `build_messages_from_state()` 自动注入 `userInvocable=False` skills
- [x] `backend/skills/grs-nano-banana/SKILL.md` — 加完整 frontmatter (whenToUse, allowedTools, userInvocable, context)

### 4.3 MCP 加载机制 ✅ 完成
- [x] `backend/mcph/` — MCP SDK v1.26.0 + SimpleStdioClient fallback
- [x] `backend/mcph/types.py` — `McpServerConfig` / `McpServer` dataclasses
- [x] `backend/mcph/config.py` — `.mcp.json` 加载，支持 `${VAR}` / `${VAR:-default}` 环境变量
- [x] `backend/mcph/client.py` — `McpSdkClient` (stdio/http) + `SimpleStdioClient` fallback
- [x] `backend/mcph/tools.py` — `mcp__server__tool` 名称格式，JSON Schema → Tool dataclass
- [x] `backend/mcph/loader.py` — `discover_and_load_async()` 并发连接所有 server
- [x] `backend/default.py` — 启动时加载 MCP servers，`DEFAULT_MCPS` 动态生成
- [x] `backend/server.py` — 启动时连接 MCP servers 并注册到 agent

### 4.4 System Prompt 构建 ✅ 完成
- [x] `backend/prompt_builder.py` — `build_system_prompt()` 静态/动态分离
  - 静态：identity + tool usage guidelines + output style（可缓存）
  - 动态：workspace info + enabled tools（带 description/params）+ skills 列表 + MCP servers
  - `__SYSTEM_PROMPT_DYNAMIC_BOUNDARY__` 分隔两部分
- [x] `backend/server.py` — 启动时 `prompt_builder.setup(live_state)`
- [x] `backend/agent_core.py` — `build_messages_from_state()` 使用 `prompt_builder.build_system_prompt()`

**System Prompt 结构：**
```
[Identity]
You are a helpful coding assistant, built for HiHarness...

[Tool Guidelines]
You have access to: read, write, edit, bash...
- Use read before writing or editing...

[User system prompt] (from frontend Redux state)

__SYSTEM_PROMPT_DYNAMIC_BOUNDARY__

[Workspace]
Working directory: `/path/to/workspace`

[Available Tools]
## read / write / edit / bash
Read the contents of a file, returning line-by-line output...
Parameters:
  - file_path: string (required)...

[Skills]
Always-active skills: ...
User-invocable skills: ...

[MCP Servers]
- github (stdio): 12 tools available
```

**数据关系：**
```
default.py
├── DEFAULT_SYSTEM_PROMPT  ← 硬编码基础 identity（前端初始值）
├── DEFAULT_SKILLS         ← 引用 backend.skills（动态加载）
└── DEFAULT_MCPS            ← 引用 backend.mcph（动态加载）
    │
    ↓ server.py startup
prompt_builder.setup(live_state)
    │
    ↓ agent_core.py: build_messages_from_state()
build_system_prompt(user_system_prompt)
    │
    ↓ messages=[{role:system, content:<full prompt>}, ...]
```

---

## 阶段 5: System Prompt 重构 ✅ 完成
- [x] `backend/prompt_builder.py` — `build_system_prompt()` 静态/动态分离
  - 静态：identity + tool guidelines + output style（可缓存）
  - 动态：workspace info + enabled tools + skills + MCP（每次推理刷新）
  - `__SYSTEM_PROMPT_DYNAMIC_BOUNDARY__` 分隔两部分
  - `enabled_tools` 参数：按前端 state 过滤，只传启用的工具
- [x] `backend/server.py` — 启动时 `prompt_builder.setup(live_state)`
- [x] `backend/agent_core.py` — `build_messages_from_state()` 使用 `prompt_builder`，同时过滤 `get_tool_spec(state)` 只返回启用的 tools

- [ ] 流式输出端到端测试（真实 LLM）
- [ ] 错误处理 UI
- [ ] Skill enable/disable toggle（前端 + backend build_messages 影响）

---

## 待迁移工具（优先级从高到低）

| 工具 | 用途 | 备注 |
|------|------|------|
| `web_search` | 搜索网络 | 需要 Tavily/Brave 等 API |
| `task_create` | 创建任务 | 飞书/Trello 等 |
| `task_get` | 读取任务 |  |
| `task_list` | 列出任务 |  |
| `task_stop` | 停止任务 |  |
| `task_update` | 更新任务 |  |
| `send_message` | 发消息 | Slack/飞书/邮件 |
| `lsp` | 代码跳转/补全 | Language Server Protocol |
| `notebook_read` | 读 notebook | 配合 notebook_edit |
| `enter_plan_mode` | 进入 Plan Mode |  |
| `exit_plan_mode` | 退出 Plan Mode |  |
| `ask_question` | 询问用户 | 交互式确认 |
| `brief` | 生成任务简报 |  |
| `enter_worktree` | 创建 git worktree |  |
| `exit_worktree` | 删除 git worktree |  |
| `read_mcp_resource` | 读 MCP 资源 |  |
| `list_mcp_resources` | 列 MCP 资源 |  |
| `mcp_auth` | MCP 认证 |  |
| `agent` | 调用 sub-agent |  |
| `remote_trigger` | 远程触发 |  |
| `schedule_cron` | 定时任务 |  |
| `powershell` | PowerShell 执行 | Windows |
| `repl` | REPL 交互 | Python/Node REPL |
| `team_create` | 创建团队 |  |
| `team_delete` | 删除团队 |  |
| `config` | 读取/写配置 |  |
| `skill` | 触发 skill |  |
| `tool_search` | 搜索工具 |  |
| `synthetic_output` | 合成输出 | 内部调试 |

---

## 阶段 6: 完善 🔄 进行中

- [x] Tool 执行状态 loading 动画（`calling` 状态 spinner + task header 运行中圆点）
- [x] 错误处理 UI（task header 红色 error badge + item 红色边框高亮）
- [x] 前端 skill 详情页 — 展示 whenToUse / description / allowedTools / userInvocable / params
- [ ] 流式输出端到端测试（真实 LLM）

---

## 当前优先级

### P1: 端到端 LLM 测试
1. 启动后端 + 前端，验证流式输出、tool call、skill injection 全部走通

### P2: 收尾
2. 错误处理 UI（error banner 等）
