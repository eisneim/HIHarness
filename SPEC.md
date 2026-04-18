# HiHarness - Agent Context Manager

## 1. Concept & Vision

一个人类精细化控制 AI Agent 上下文的工具。区别于传统 Agent 对话工具（自动管理所有历史），HiHarness 让开发者能够：
- **看见** 每一轮 Agent Loop 中发生了什么（tool calls、exec 结果、reasoning）
- **控制** 哪些上下文参与下一轮推理（取消勾选 = 从 context 中剔除）
- **编辑** system prompt、tool definitions、skill/MCP 配置，实时生效

核心理念：**人工干预多一点，Agent 错误少一点，总体时间省一半。**

---

## 2. Design Language

- **Aesthetic**: 深色开发工具风格，信息密度高但不杂乱（参考 VS Code / Cursor / Claude Code）
- **Color Palette**:
  - Background: `#1e1e1e` (主背景)
  - Surface: `#252526` (面板)
  - Border: `#3c3c3c`
  - Text Primary: `#d4d4d4`
  - Text Secondary: `#808080`
  - Accent: `#4ec9b0` (选中高亮，teal)
  - Tool Call: `#569cd6` (蓝色，工具)
  - User Message: `#6a9955` (绿色，用户)
  - Assistant: `#dcdcaa` (黄色，助手)
  - Error: `#f14c4c`
- **Typography**: `JetBrains Mono` / `Consolas` (等宽，代码友好)
- **Layout**: 三栏固定宽度，左右侧栏可折叠，中间列自适应
  - Col 1 (消息流): ~30%
  - Col 2 (控制台): ~35%
  - Col 3 (详情): ~35%
- **Spacing**: 紧凑但清晰，行高 1.5，padding 8px-12px

---

## 3. Layout & Structure

```
┌─────────────────┬──────────────────────────┬────────────────────────┐
│  Col 1          │  Col 2                  │  Col 3                 │
│  消息流          │  控制台                  │  详情                   │
│                 │  ┌──────────────────┐   │                        │
│  [Task 1]       │  │ [Tab: 系统]       │   │  (选中任意 item 后     │
│    ├ user msg   │  │     [工具]         │   │   显示完整内容和        │
│    ├ tool_call  │  │     [技能]         │   │   可编辑状态)          │
│    ├ tool_exec  │  │     [MCP]          │   │                        │
│    ├ text       │  └──────────────────┘   │                        │
│                 │  ┌──────────────────┐   │                        │
│  [Task 2]       │  │ Task 1 ▼          │   │                        │
│    ├ user msg   │  │   ☑ user msg     │   │                        │
│    ├ tool_call  │  │   ☑ tool_call    │   │                        │
│    ├ tool_exec  │  │   ☐ tool_exec ✗  │   │                        │
│    ├ text       │  │   ☑ text         │   │                        │
│                 │  │ Task 2 ▼          │   │                        │
│  [输入框]        │  │   ☑ ...          │   │                        │
│                 │  └──────────────────┘   │                        │
└─────────────────┴──────────────────────────┴────────────────────────┘
```

- Col 1: 只读消息流，点击选中某 item → Col 3 显示详情
- Col 2 上半: Tab 切换区域（系统提示词 / 工具 / 技能 / MCP），点击 → Col 3 显示详情并可编辑
- Col 2 下半: Task 折叠列表，支持整 Task 勾选 / 单 Item 勾选
- Col 3: 选中内容详情（JSON 格式化 / 代码高亮 / textarea 编辑）
- 底部: 固定输入框 + 发送按钮

---

## 4. Features & Interactions

### 4.1 Task & Item 管理

- **Task 折叠/展开**: 点击 Task 标题行展开/折叠子 items
- **整 Task 勾选**: Task 行左侧 checkbox，勾选/取消影响所有子 items
- **单 Item 勾选**: 独立控制每个 item 是否参与 context
- **Item 类型图标**: 直观区分 user / assistant / tool_call / tool_exec / system
- **工具执行状态**: 成功（绿） / 失败（红） / 执行中（旋转动画）

### 4.2 Tab 区域（Col 2 上半）

- **系统提示词 Tab**: Textarea 编辑，点击保存到前端 state
- **工具 Tab**: 列表展示所有可用 tool definitions，可点击查看详情
- **技能 Tab**: 列表展示所有 skill definitions
- **MCP Tab**: 列表展示所有 MCP definitions
- **Tab 切换**: 左侧内容更新，右侧 Col 3 显示选中项详情

### 4.3 Col 3 详情面板

- **选中 item**: 显示完整 content（JSON 格式化 / 代码高亮）
- **Tab 选中内容**: 同上，可编辑，修改后保存到前端 state
- **无选中**: 显示空状态提示

### 4.4 输入与执行

- **发送消息**: 输入框 + 发送按钮，发送时：
  1. 将当前 full state（tasks + configs）通过 WS 发送
  2. 前端立即在 Col 2 追加新 Task（新 taskId = `task_${timestamp}`）
  3. 后端 build context → Agent loop → WS 推送事件
  4. 前端按事件类型更新 state
- **Agent 运行时**: 输入框禁用，显示 loading 状态
- **中断**: 按钮停止 Agent 运行

### 4.5 数据持久化

- **localStorage**: 每次 state 变化后自动保存
- **启动恢复**: 页面加载时从 localStorage 恢复

---

## 5. Component Inventory

### 5.1 PageChat（主容器）
- 三栏 flex 布局，管理选中状态
- 监听 WS 事件，更新 Redux state

### 5.2 ColLeft（消息流）
- Task 分组展示，点击选中 item
- Task 折叠/展开逻辑

### 5.3 ColMiddle（控制台）
- **TabBar**: 系统 / 工具 / 技能 / MCP
- **ConfigList**: 各 Tab 对应的配置项列表
- **TaskPanel**: Task 折叠列表，Checkbox 控制

### 5.4 ColRight（详情面板）
- **DetailView**: 根据选中类型渲染（Textarea / JSON / Code）
- **EmptyState**: 无选中时的提示

### 5.5 ChatInput（底部输入框）
- Textarea 自动增高
- 发送按钮 / 中断按钮

---

## 6. Technical Approach

### 6.1 技术栈

- **Frontend**: React (class component) + Redux + Vite
- **Backend**: FastAPI + WebSocket
- **持久化**: localStorage (前端)

### 6.2 目录结构

```
hiharness/
├── backend/
│   ├── main.py              # FastAPI app 入口
│   ├── config.yaml          # 配置文件
│   ├── agent_core.py        # PiAgent（从 reference 适配）
│   ├── constants.py         # Role, Message, Tool 数据模型
│   ├── session.py          # SessionStorage
│   ├── ws_handler.py       # WebSocket 处理
│   └── tools/              # 工具实现目录
│       ├── __init__.py
│       ├── read.py
│       ├── write.py
│       ├── edit.py
│       ├── bash.py
│       └── grep.py          # 后续增加
│
├── frontend/
│   ├── src/
│   │   ├── index.js        # SPA 入口
│   │   ├── App.js
│   │   ├── defaultState.js
│   │   ├── reduxStore.js
│   │   ├── websocket.js
│   │   ├── actions/        # Redux actions
│   │   │   ├── index.js
│   │   │   ├── act.chat.js
│   │   │   └── act.context.js
│   │   ├── reducers/       # Redux reducers
│   │   │   ├── index.js
│   │   │   ├── rd.root.js
│   │   │   ├── rd.chat.js
│   │   │   └── rd.context.js
│   │   ├── components/      # React components
│   │   │   ├── PageChat.js
│   │   │   ├── ColLeft.js
│   │   │   ├── ColMiddle.js
│   │   │   ├── ColRight.js
│   │   │   ├── ChatInput.js
│   │   │   ├── TabBar.js
│   │   │   ├── TaskPanel.js
│   │   │   ├── ConfigList.js
│   │   │   └── DetailView.js
│   │   └── styles/
│   │       └── index.scss
│   ├── public/
│   └── package.json
│
└── SPEC.md
```

### 6.3 Redux State Structure

```js
{
  root: {
    ws: {
      status: "connected" | "disconnected" | "connecting",
      clientId: string | null
    },
    loading: { sending: false }
  },
  context: {
    // 顶层配置（Col 2 上半部分）
    systemPrompt: string,
    tools: [ { id, name, description, parameters, enabled } ],
    skills: [ { id, name, content, enabled } ],
    mcps: [ { id, name, config, enabled } ],

    // 对话内容（Col 2 下半 + Col 1）
    tasks: [
      {
        id: string,           // "task_${timestamp}"
        title: string,        // 自动生成或用户命名
        createdAt: number,
        completed: boolean,
        enabled: boolean,     // 整 Task 的勾选状态
        items: [
          {
            id: string,       // uuid
            type: "user" | "assistant" | "tool_call" | "tool_exec" | "system",
            enabled: boolean,  // 单 item 勾选状态
            role: string,
            content: string | object,
            toolName: string | null,      // tool_call / tool_exec
            toolArgs: string | null,       // tool_call 参数
            toolResult: string | null,    // tool_exec 结果
            status: "pending" | "success" | "error" | null,
            reasoning: string | null,     // 推理内容
          }
        ]
      }
    ],

    // UI 状态
    selectedItemId: string | null,   // 选中展示详情的 item
    selectedTab: "system" | "tools" | "skills" | "mcps",
    selectedConfigId: string | null,  // Col 2 上半选中的配置项
    expandedTaskIds: string[],        // 展开的 Task IDs
  }
}
```

### 6.4 WebSocket 协议

**前端 → 后端（发送消息）**
```json
{
  "type": "agent_chat",
  "taskId": "task_123456",
  "state": { /* full context state */ }
}
```

**后端 → 前端（事件推送）**
```json
{ "type": "WS_LLM_CHUNK",       "data": { "taskId": "...", "text": "..." } }
{ "type": "WS_LLM_CHUNK_THINK", "data": { "taskId": "...", "text": "..." } }
{ "type": "WS_LLM_TOOL_CALL",   "data": { "taskId": "...", "name": "...", "arguments": "...", "tid": "..." } }
{ "type": "WS_LLM_TOOL_EXEC",   "data": { "taskId": "...", "name": "...", "result": "..." } }
{ "type": "WS_LLM_DONE",        "data": { "taskId": "...", "text": "..." } }
{ "type": "WS_ERROR",           "data": { "error": "..." } }
```

### 6.5 后端 Context Build 逻辑

```
1. 接收前端 WS 消息（含 full state）
2. 遍历 state.tasks，按 createdAt 顺序：
   a. 跳过 completed=false 的 task（还没执行完的旧 task）
   b. 遍历 task.items：
      - 只处理 enabled=true 的 items
3. 按 Role 组装 OpenAI 格式 messages：
   - system: systemPrompt
   - user: user items
   - assistant: assistant items（含 tool_calls）
   - tool: tool_exec items（含 tool_call_id）
4. 注入 tools/tools/skills/mcp 到 Agent
5. 执行 Agent loop
```

### 6.6 后端 API 端点

| 方法 | 路径 | 描述 |
|------|------|------|
| WS | `/ws` | 主通信通道 |
| GET | `/api/tools` | 获取所有 tool definitions |
| GET | `/api/config` | 获取当前系统配置（tools/skills/mcps） |
| POST | `/api/reset` | 重置 context state |

---

## 7. Implementation Phases

### Phase 1: 基础框架
- [ ] 后端: FastAPI + WebSocket 基础结构
- [ ] 前端: Vite + React + Redux 基础结构
- [ ] 三栏布局骨架
- [ ] WS 连接与状态同步

### Phase 2: 核心功能
- [ ] PiAgent 接入 + 流式输出
- [ ] Task / Item 渲染（Col 1 + Col 2 下半）
- [ ] Checkbox 勾选控制（前端 state）
- [ ] 详情面板（Col 3）

### Phase 3: 配置管理
- [ ] Tab 区域 + 配置项展示
- [ ] 配置编辑（Col 3）
- [ ] Context build 逻辑（后端）

### Phase 4: 完善
- [ ] localStorage 持久化
- [ ] Tool 执行状态可视化
- [ ] 错误处理与 UI 反馈
