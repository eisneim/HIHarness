import React from 'react'
import { connect } from 'react-redux'
import ColLeft from './ColLeft.jsx'
import ColMiddle from './ColMiddle.jsx'
import ColRight from './ColRight.jsx'
import { resetTasks, updateTools, updateSkills, updateBaseSystemPrompt } from '../actions/act.context.jsx'

class PageChat extends React.Component {
  _fetchServerConfig = async () => {
    const wsHost = import.meta.env.DEV ? 'http://localhost:8001' : window.location.origin
    const resp = await fetch(`${wsHost}/api/config`)
    if (!resp.ok) throw new Error(`Failed to fetch /api/config: ${resp.status}`)
    return resp.json()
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
            <button className="page-chat__reset-btn" onClick={this.handleReset} title="Reset: clear cache and fetch fresh config from server">
              Reset
            </button>
          </div>
        </div>

        <div className="page-chat__body">
          <ColLeft />
          <ColMiddle />
          <ColRight />
        </div>
      </div>
    )
  }
}

export default connect(state => ({
  root: state.root,
  context: state.context,
}))(PageChat)
