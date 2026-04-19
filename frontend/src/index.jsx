import "./styles/index.scss"
import React from 'react'
import { render } from 'react-dom'
import { Provider } from 'react-redux'
import { createStore, applyMiddleware } from 'redux'
import appReducer from './reducers/index.jsx'
import WS from './websocket.jsx'
import App from './App.jsx'

const defaultState = {
  root: {
    ws: {
      status: 'disconnected',
      clientId: null,
    },
    loading: {
      sending: false,
    }
  },
  context: {
    systemPrompt: "You are a helpful coding assistant.",  // user's extra/additional prompt (editable)
    baseSystemPrompt: "",                                 // server-built base prompt (read-only, from /api/config)
    model: "",                                            // LLM model name
    context_size: null,                                   // max tokens limit from server config
    context_tokens: 0,                                    // estimated tokens in current context
    tools: [
      {
        id: "read",
        name: "read",
        description: "Read file contents with optional offset and line limit.",
        parameters: {
          type: "object",
          properties: {
            file_path: { type: "string", description: "Path to file" },
            offset: { type: "integer", default: 0 },
            limit: { type: "integer", default: 2000 }
          },
          required: ["file_path"]
        },
        enabled: true
      },
      {
        id: "write",
        name: "write",
        description: "Create new file or overwrite existing file with content.",
        parameters: {
          type: "object",
          properties: {
            file_path: { type: "string" },
            content: { type: "string" }
          },
          required: ["file_path", "content"]
        },
        enabled: true
      },
      {
        id: "edit",
        name: "edit",
        description: "Precise string replacement in existing files.",
        parameters: {
          type: "object",
          properties: {
            file_path: { type: "string" },
            old_string: { type: "string" },
            new_string: { type: "string" }
          },
          required: ["file_path", "old_string", "new_string"]
        },
        enabled: true
      },
      {
        id: "bash",
        name: "bash",
        description: "Execute shell commands in the workspace directory.",
        parameters: {
          type: "object",
          properties: {
            command: { type: "string" },
            timeout: { type: "integer", default: 30 }
          },
          required: ["command"]
        },
        enabled: true
      }
    ],
    skills: [],
    mcps: [],
    tasks: [],
    selectedItemId: null,
    selectedTab: "system",
    selectedConfigId: null,
    expandedTaskIds: [],
  }
}

function makeStore(spdpd, defaultState) {
  // Middleware: auto-persist state to localStorage
  const persistMiddleware = store => next => action => {
    if (action.meta && action.meta.ignoreLog) return next(action)
    let result = next(action)
    // TEMP: localStorage persistence disabled during development
    // try {
    //   const state = store.getState()
    //   localStorage.setItem('hiharness_state', JSON.stringify(state))
    // } catch (e) {
    //   console.warn('Persist failed', e)
    // }
    return result
  }

  const store = createStore(
    appReducer(spdpd),
    defaultState,
    applyMiddleware(persistMiddleware)
  )
  return store
}

class HiHarness {
  constructor($rootElm) {
    this.$rootElm = $rootElm
    this.store = makeStore(this, defaultState)
    this.ws = null
  }

  _initWs() {
    const savedClientId = localStorage.getItem('hiharness_client_id')
    // In dev (Vite), WS backend is on port 8001; in production use same host
    const wsHost = import.meta.env.DEV ? 'localhost:8001' : window.location.host
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
    this.ws = new WS(`${protocol}//${wsHost}/ws`, this.store, savedClientId)
  }

  _fetchServerConfig() {
    const wsHost = import.meta.env.DEV ? 'http://localhost:8001' : window.location.origin
    return fetch(`${wsHost}/api/config`)
      .then(r => r.json())
      .catch(e => { console.warn('[init] fetch server config failed:', e); return null })
  }

  _restoreState() {
    const saved = localStorage.getItem('hiharness_state')
    if (saved) {
      try {
        const parsed = JSON.parse(saved)
        this.store.dispatch({ type: 'RESTORE_STATE', payload: parsed })
      } catch (e) {
        console.warn('Restore failed', e)
      }
    }
    // Always sync server-side data (tools/skills) after restore.
    // Also initialize systemPrompt to server's default extra prompt if localStorage is empty.
    this._initFromServer()
  }

  _initFromServer() {
    // Fetch tools & skills from server and merge into state.
    // Only update the server-owned fields so we don't clobber
    // user edits to systemPrompt, checkbox state, etc.
    this._fetchServerConfig().then(cfg => {
      if (!cfg) return
      this.store.dispatch({ type: 'UPDATE_TOOLS', payload: { tools: cfg.tools } })
      this.store.dispatch({ type: 'UPDATE_SKILLS', payload: { skills: cfg.skills } })
      this.store.dispatch({ type: 'UPDATE_MODEL', payload: { model: cfg.model || '' } })
      this.store.dispatch({ type: 'UPDATE_CONTEXT_SIZE', payload: { context_size: cfg.context_size } })
      // Sync server's complete built base prompt (read-only)
      this.store.dispatch({ type: 'UPDATE_BASE_SYSTEM_PROMPT', payload: { text: cfg.systemPrompt } })
      // Sync server's default extra prompt only if user hasn't customized it yet
      // (old hardcoded default = "You are a helpful coding assistant.")
      const current = this.store.getState().context.systemPrompt || ''
      const isDefault = !current || current === 'You are a helpful coding assistant.'
      if (isDefault && cfg.extraSystemPrompt !== undefined) {
        this.store.dispatch({ type: 'UPDATE_SYSTEM_PROMPT', payload: { text: cfg.extraSystemPrompt } })
      }
    })
  }

  render() {
    this._initWs()
    this._restoreState()

    render(
      <Provider store={this.store}>
        <App />
      </Provider>,
      this.$rootElm
    )
  }
}

const app = new HiHarness(document.getElementById('app'))
window.hiharness = app
app.render()
