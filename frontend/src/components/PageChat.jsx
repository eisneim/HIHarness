import React from 'react'
import { connect } from 'react-redux'
import ColLeft from './ColLeft.jsx'
import ColMiddle from './ColMiddle.jsx'
import ColRight from './ColRight.jsx'
import SettingsModal from './SettingsModal.jsx'
import { resetTasks, updateTools, updateSkills, updateBaseSystemPrompt, updateModel, updateContextSize } from '../actions/act.context.jsx'

class PageChat extends React.Component {
  constructor(props) {
    super(props)
    this.fileInputRef = React.createRef()
    this.state = { settingsOpen: false }
  }

  _fetchServerConfig = async () => {
    const wsHost = import.meta.env.DEV ? 'http://localhost:8001' : window.location.origin
    const resp = await fetch(`${wsHost}/api/config`)
    if (!resp.ok) throw new Error(`Failed to fetch /api/config: ${resp.status}`)
    return resp.json()
  }

  _handleLoadStateFile = (e) => {
    const file = e.target.files && e.target.files[0]
    if (!file) return
    const reader = new FileReader()
    reader.onload = (ev) => {
      try {
        const data = JSON.parse(ev.target.result)
        if (!data || !Array.isArray(data.tasks)) {
          alert('无效的状态文件：缺少 tasks 数组')
          return
        }
        const { dispatch } = this.props
        dispatch({ type: 'RESTORE_STATE', payload: { context: data } })
        localStorage.setItem('hiharness_state', JSON.stringify(data))
        window.hiharness._initWs()
        alert(`已加载 ${data.tasks.length} 个任务`)
      } catch (err) {
        alert('JSON 解析失败: ' + err.message)
      }
    }
    reader.readAsText(file)
    // reset so same file can be selected again
    e.target.value = ''
  }

  _handleExportStore = () => {
    const contextState = window.hiharness.store.getState().context
    const blob = new Blob([JSON.stringify(contextState, null, 2)], { type: 'application/json' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = 'store.json'
    document.body.appendChild(a)
    a.click()
    document.body.removeChild(a)
    URL.revokeObjectURL(url)
  }

  handleReset = async () => {
    const { dispatch } = this.props
    // 1. Clear localStorage
    localStorage.removeItem('hiharness_state')
    // 2. Fetch server config (tools & skills from backend, systemPrompt/mcps stay on frontend)
    let serverConfig
    try {
      serverConfig = await this._fetchServerConfig()
    } catch (e) {
      console.error('[Reset] fetch failed', e)
      return
    }
    // 3. Reset tasks + update all config from server
    dispatch(resetTasks())
    dispatch(updateBaseSystemPrompt(serverConfig.systemPrompt))
    dispatch(updateTools(serverConfig.tools))
    dispatch(updateSkills(serverConfig.skills))
    dispatch(updateModel(serverConfig.model || ''))
    dispatch(updateContextSize(serverConfig.context_size))
  }

  render() {
    return (
      <div className="page-chat">
        <div className="page-chat__header">
          <span className="page-chat__title">HiHarness</span>
          <div className="page-chat__header-actions">
            <span className={`page-chat__ws-status page-chat__ws-status--${this.props.root.ws.status}`}>
              {this.props.root.ws.status}
            </span>
            <button className="page-chat__reset-btn" onClick={() => this.fileInputRef.current.click()} title="加载状态：从 JSON 文件恢复">
              加载状态
            </button>
            <button className="page-chat__reset-btn" onClick={this._handleExportStore} title="导出当前 store 为 JSON 文件">
              导出 store.json
            </button>
            <button className="page-chat__reset-btn" onClick={this.handleReset} title="Reset: clear cache and fetch fresh config from server">
              Reset
            </button>
            <button
              className="page-chat__settings-btn"
              onClick={() => this.setState(s => ({ settingsOpen: !s.settingsOpen }))}
              title="设置"
            >
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                <circle cx="12" cy="12" r="3"/>
                <path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83-2.83l.06-.06A1.65 1.65 0 0 0 4.68 15a1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 2.83-2.83l.06.06A1.65 1.65 0 0 0 9 4.68a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 2.83l-.06.06A1.65 1.65 0 0 0 19.4 9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/>
              </svg>
            </button>
          </div>
        </div>
        <input
          type="file"
          ref={this.fileInputRef}
          accept="application/json,.json"
          style={{ display: 'none' }}
          onChange={this._handleLoadStateFile}
        />

        <div className="page-chat__body">
          <ColLeft />
          <ColMiddle />
          <ColRight />
        </div>

        <SettingsModal
          isOpen={this.state.settingsOpen}
          onClose={() => this.setState({ settingsOpen: false })}
          onSaved={() => {
            this.setState({ settingsOpen: false })
            this.handleReset()
          }}
        />
      </div>
    )
  }
}

export default connect(state => ({
  root: state.root,
  context: state.context,
}))(PageChat)
