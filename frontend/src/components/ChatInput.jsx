import React from 'react'
import { connect } from 'react-redux'
import { createTask } from '../actions/act.context.jsx'
import { sendingSet } from '../actions/act.root.jsx'

class ChatInput extends React.Component {
  constructor(props) {
    super(props)
    this.state = { value: '' }
    this.handleChange = this.handleChange.bind(this)
    this.handleSend = this.handleSend.bind(this)
    this.handleKeyDown = this.handleKeyDown.bind(this)
  }

  componentDidMount() {
    const el = this.textareaRef
    if (!el) return
    el.addEventListener('dragover', e => { e.preventDefault(); e.stopPropagation() })
    el.addEventListener('drop', e => {
      e.preventDefault()
      e.stopPropagation()
      const files = Array.from(e.dataTransfer.files)
      // pywebview / Electron: f.path has the full path
      const paths = files.map(f => f.path).filter(Boolean)
      if (paths.length) {
        this._appendPaths(paths)
      } else {
        // Browser dev: no real path — append file names
        const names = files.map(f => f.name)
        if (names.length) this._appendPaths(names)
      }
    })
  }

  _appendPaths(paths) {
    if (!paths || !paths.length) return
    this.setState(s => ({
      value: s.value + (s.value ? '\n' : '') + paths.join('\n')
    }))
  }

  handlePywebviewDialog = () => {
    const wsHost = import.meta.env.DEV ? 'http://localhost:8001' : ''
    fetch(`${wsHost}/api/open_file_dialog`)
      .then(r => r.json())
      .then(data => {
        if (data.paths && data.paths.length) {
          this._appendPaths(data.paths)
        }
      })
      .catch(() => {})
  }

  handleChange(e) {
    this.setState({ value: e.target.value })
  }

  handleKeyDown(e) {
    if (e.key === 'Enter' && (e.metaKey || e.ctrlKey)) {
      e.preventDefault()
      this.handleSend()
    }
  }

  handleSend() {
    const text = this.state.value.trim()
    console.log('[ChatInput] handleSend:', text)
    if (!text || this.props.disabled) return

    // Create new task in state
    this.props.dispatch(createTask(text))

    // Get fresh state directly from store (props.context may be stale)
    const contextState = window.hiharness.store.getState().context
    const tasks = contextState.tasks
    const lastTask = tasks[tasks.length - 1]

    if (!lastTask) return

    if (window.hiharness && window.hiharness.ws) {
      console.log('[ChatInput] sending state.tasks count:', contextState.tasks.length, 'items:', contextState.tasks.map(t => ({ id: t.id, items: t.items.length })))
      window.hiharness.ws.send({
        type: 'agent_chat',
        taskId: lastTask.id,
        prompt: text,
        state: contextState
      })
      console.log('[ChatInput] ws.send done')
    }

    this.props.dispatch(sendingSet(true))
    this.setState({ value: '' })
  }

  handleStop() {
    const tasks = this.props.context.tasks
    const lastTask = tasks[tasks.length - 1]
    if (lastTask && window.hiharness && window.hiharness.ws) {
      window.hiharness.ws.send({
        type: 'agent_stop',
        taskId: lastTask.id
      })
    }
    this.props.dispatch(sendingSet(false))
  }

  render() {
    const { disabled } = this.props

    return (
      <div className="chat-input">
        <textarea
          ref={el => { this.textareaRef = el }}
          className="chat-input__textarea"
          value={this.state.value}
          onChange={this.handleChange}
          onKeyDown={this.handleKeyDown}
          placeholder="输入消息... (Cmd/Ctrl+Enter 发送)"
          rows={3}
          disabled={disabled}
        />
        <div className="chat-input__actions">
          <button className="chat-input__attach-btn" onClick={this.handlePywebviewDialog} title="附加文件">📎</button>
          {this.props.context.context_size && (
            <div className="chat-input__ctx-bar" title={`${this.props.context.context_tokens} / ${this.props.context.context_size} tokens`}>
              <div className="chat-input__ctx-bar__track">
                <div
                  className="chat-input__ctx-bar__fill"
                  style={{ width: `${Math.min(100, Math.round((this.props.context.context_tokens / this.props.context.context_size) * 100))}%` }}
                />
              </div>
              <span className="chat-input__ctx-bar__label">
                ctx {Math.min(100, Math.round((this.props.context.context_tokens / this.props.context.context_size) * 100))}%
              </span>
            </div>
          )}
          <span style={{ flex: 1 }} />
          <span className="chat-input__hint">Cmd+Enter 发送</span>
          {disabled ? (
            <button className="chat-input__btn chat-input__btn--stop" onClick={this.handleStop.bind(this)}>
              ⏹ 停止
            </button>
          ) : (
            <button className="chat-input__btn chat-input__btn--send" onClick={this.handleSend.bind(this)}>
              ▶ 发送
            </button>
          )}
        </div>
      </div>
    )
  }
}

export default connect(state => ({
  root: state.root,
  context: state.context,
}))(ChatInput)
