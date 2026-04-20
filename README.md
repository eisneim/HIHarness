# HiHarness

一个人类精细化控制 AI Agent 上下文的工具。区别于传统 Agent 对话工具，HiHarness 让开发者能够**看见**每一轮 Agent Loop 中发生了什么（tool calls、exec 结果、reasoning）而且能手动编辑exec结果，**控制**哪些上下文参与下一轮推理，**编辑** system prompt / tools / skills / MCP 配置并实时生效。

核心理念：**人工干预多一点，Agent 错误少一点。**

---

![gif](./hi-harness.gif)
![cover](./cover_img.jpg)

## 项目结构

```
hiharness/
├── backend/              # Python FastAPI 后端
│   ├── server.py         # 入口，启动 uvicorn
│   ├── agent_core.py     # PiAgent（LLM Loop + 工具执行）
│   ├── ws_handler.py     # WebSocket 处理
│   ├── prompt_builder.py # System Prompt 构造
│   ├── skills/           # 内置 skills（.md 文件）
│   └── public/           # → 软链接 → frontend/dist/（生产前端）
├── frontend/             # React + Redux 前端
│   ├── src/
│   │   ├── components/   # React 组件（ColLeft, ColMiddle, DetailView, ConfigList 等）
│   │   ├── reducers/     # Redux reducer
│   │   ├── actions/      # Redux action creators
│   │   └── styles/       # SCSS 样式
│   └── dist/             # Vite 构建产物（npm run build）
└── SPEC.md               # 设计规格文档
```

---

## 快速启动

### 开发模式（需要 Vite 前端热更新）

**终端 1 — 前端（Vite 热更新，端口 5173）**
```bash
cd frontend
npm run dev
```

**终端 2 — 后端（端口 8001）**
```bash
cd backend
python server.py --debug
# 或通过环境变量
HIHARNESS_DEBUG=1 python server.py
```

打开 http://localhost:5173

---

### 生产模式（无需 Vite，打包后独立运行）

```bash
# 1. 构建前端
cd frontend
npm run build

# 2. 启动后端（自动挂载 frontend/dist 为静态文件）
cd backend
python server.py
```

打开 http://localhost:8001（FastAPI 直接服务前端，无需 Vite）

---

## 依赖环境

### Python 环境

使用 **miniforge3** 环境 `_learn`（或其他 Conda/Python 3.10+ 环境均可）：

```bash
# 安装依赖（如缺失）
pip install fastapi uvicorn openai pyyaml
# 或
pip install -r requirements.txt
```

### 前端 Node 环境

```bash
cd frontend
npm install
```

### 必要的环境变量

在启动后端前设置 LLM API Key（根据 `config.yaml` 中配置的 provider）：

```bash
export MINIMAX_API_KEY="your-key-here"
# 或
export DASHSCOPE_API_KEY="your-key-here"
export STEP_API_KEY="your-key-here"
```

---

## 配置

主配置文件：`backend/config.yaml`

```yaml
workspace_dir: ./workspace   # Agent 工作目录（Agent 读写文件都在这里）

llm:
  model: MiniMax-M2.7
  api_base: https://api.minimaxi.com/v1
  api_key_env: MINIMAX_API_KEY   # 从环境变量读取
  context_size: 204800

agent:
  max_iterations: 30

skills:   # Skill 配置（apiKeyEnv 等）
  grs-nano-banana:
    apiBaseEnv: GRS_API_BASE
    apiKeyEnv: GRS_API_KEY
```

用户配置覆盖（启动后通过 Settings Modal 修改）保存在 `~/.config/hiharness/user_config.yaml`，会与 `config.yaml` 深度合并后生效。

---

## 调试

```bash
# 开启 debug 模式，每次 LLM 调用前写入 backend/latest_context.json
python server.py --debug
# 或
HIHARNESS_DEBUG=1 python server.py
```

---

## 开发备忘

- 前端 WebSocket 连接：`ws://localhost:8001/ws`
- Skills 目录：内置 `backend/skills/` + 用户 `~/.config/hiharness/skills/`
- 安装用户 Skill：Settings → 技能 Tab → 「安装技能」→ 选文件夹
- Skill 热更新：安装后立即生效，无需重启后端
- `prompt_builder._skills` 是运行时 skill 列表（启动时从 `load_all_skills()` 初始化）
- `build_messages_from_state` 里遍历的是 `prompt_builder._skills`（非 `DEFAULT_SKILLS`），确保新装 skill 实时进入 system prompt
