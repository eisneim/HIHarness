/**
 * WebSocket client for HiHarness.
 * Connects to backend, sends messages, dispatches Redux events.
 */

class WS {
  constructor(url, store, clientId = null) {
    this.url = url
    this.store = store
    this.clientId = clientId
    this.ws = null
    this.reconnectDelay = 1000
    this.maxReconnectDelay = 30000
    this._connect()
  }

  _connect() {
    const fullUrl = this.clientId ? `${this.url}?client_id=${this.clientId}` : this.url
    try {
      this.ws = new WebSocket(fullUrl)
    } catch (e) {
      console.error('WS connect error:', e)
      return
    }

    this.ws.onopen = () => {
      console.log('WS connected')
      this.store.dispatch({ type: 'WS_CONNECTED' })
      this.reconnectDelay = 1000
    }

    this.ws.onclose = () => {
      console.log('WS disconnected')
      this.store.dispatch({ type: 'WS_DISCONNECTED' })
      this._scheduleReconnect()
    }

    this.ws.onerror = (e) => {
      console.error('WS error:', e)
      this.store.dispatch({ type: 'WS_ERROR', payload: 'Connection error' })
    }

    this.ws.onmessage = (event) => {
      try {
        const msg = JSON.parse(event.data)
        this._handleMessage(msg)
      } catch (e) {
        console.error('Failed to parse WS message:', e)
      }
    }
  }

  _scheduleReconnect() {
    setTimeout(() => {
      console.log(`WS reconnecting in ${this.reconnectDelay}ms...`)
      this._connect()
      this.reconnectDelay = Math.min(this.reconnectDelay * 2, this.maxReconnectDelay)
    }, this.reconnectDelay)
  }

  _handleMessage(msg) {
    const type = msg.type
    const data = msg.data || {}

    switch (type) {
      case 'auth':
        this.clientId = data.client_id
        localStorage.setItem('hiharness_client_id', data.client_id)
        this.store.dispatch({ type: 'WS_AUTH_SUCCESS', payload: { clientId: data.client_id } })
        break

      case 'WS_CONNECTED':
        this.store.dispatch({ type: 'WS_CONNECTED' })
        break

      case 'WS_DISCONNECTED':
        this.store.dispatch({ type: 'WS_DISCONNECTED' })
        break

      case 'WS_LLM_START':
        this.store.dispatch({
          type: 'AGENT_START',
          payload: { taskId: data.taskId }
        })
        break

      case 'WS_LLM_CHUNK_THINK':
        this.store.dispatch({
          type: 'AGENT_THINK_CHUNK',
          payload: { taskId: data.taskId, text: data.text }
        })
        break

      case 'WS_LLM_CHUNK':
        this.store.dispatch({
          type: 'AGENT_CHUNK',
          payload: { taskId: data.taskId, text: data.text }
        })
        break

      case 'WS_LLM_TOOL_CALL':
        this.store.dispatch({
          type: 'AGENT_TOOL_CALL',
          payload: {
            taskId: data.taskId,
            name: data.name,
            tid: data.tid,
            arguments: data.arguments || '',
            status: data.status
          }
        })
        break

      case 'WS_LLM_TOOL_ARG':
        this.store.dispatch({
          type: 'AGENT_TOOL_ARG',
          payload: {
            taskId: data.taskId,
            name: data.name,
            argChunk: data.arg_chunk
          }
        })
        break

      case 'WS_LLM_TOOL_EXEC':
        this.store.dispatch({
          type: 'AGENT_TOOL_EXEC',
          payload: {
            taskId: data.taskId,
            tid: data.tid,
            name: data.name,
            result: data.result,
            status: data.status
          }
        })
        break

      case 'WS_LLM_DONE': {
        const activeSkillIds = data.activeSkillIds || []
        this.store.dispatch({
          type: 'AGENT_DONE',
          payload: {
            taskId: data.taskId,
            text: data.text,
            activeSkillIds,
            time: data.time
          }
        })
        // Sync skill contentInjected: active → true, others → false
        activeSkillIds.forEach(skillId => {
          this.store.dispatch({ type: 'SET_SKILL_CONTENT_INJECTED', payload: { skillId, value: true } })
        })
        this.store.dispatch({
          type: 'SENDING_SET',
          payload: false
        })
        break
      }

      case 'WS_LLM_INTERRUPTED':
        this.store.dispatch({
          type: 'AGENT_INTERRUPTED',
          payload: { taskId: data.taskId }
        })
        this.store.dispatch({
          type: 'SENDING_SET',
          payload: false
        })
        break

      case 'WS_ERROR':
        this.store.dispatch({
          type: 'AGENT_ERROR',
          payload: { taskId: data.taskId, error: data.error }
        })
        this.store.dispatch({
          type: 'SENDING_SET',
          payload: false
        })
        break

      case 'error':
        console.error('Server error:', msg.error)
        break

      case 'WS_LLM_SKILL_ACTIVATED':
        this.store.dispatch({
          type: 'SET_SKILL_CONTENT_INJECTED',
          payload: { skillId: data.skillId, value: true }
        })
        break

      case 'WS_CONTEXT_SIZE':
        this.store.dispatch({
          type: 'SET_CONTEXT_SIZE',
          payload: { tokens: data.tokens, limit: data.limit }
        })
        break

      default:
        console.log('Unknown WS message type:', type, data)
    }
  }

  send(data) {
    if (this.ws && this.ws.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify(data))
    } else {
      console.warn('WS not connected, cannot send:', data)
    }
  }

  close() {
    if (this.ws) {
      this.ws.close()
    }
  }
}

export default WS
