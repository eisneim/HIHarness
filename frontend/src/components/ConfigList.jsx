import React from 'react'
import { connect } from 'react-redux'
import { updateSystemPrompt, selectConfig, toggleToolEnabled, toggleSkillEnabled, toggleSkillContentInjected } from '../actions/act.context.jsx'

const TYPE_ICONS = {
  tool_call: '🔧',
  tool_exec: '⚡',
  user: '👤',
  assistant: '🤖',
  error: '❌',
}

class ConfigList extends React.Component {
  // ---- System ----
  handleSystemChange(e) {
    this.props.dispatch(updateSystemPrompt(e.target.value))
  }

  // ---- Tool ----
  handleToolClick(toolId) {
    this.props.dispatch(selectConfig(toolId))
  }

  // ---- Skill Install ----
  handleSkillInstall() {
    const wsHost = import.meta.env.DEV ? 'http://localhost:8001' : ''
    fetch(`${wsHost}/api/skills/pick-and-install`)
      .then(r => r.json())
      .then(data => {
        if (data.status === 'ok' && data.skills) {
          window.hiharness.store.dispatch({ type: 'SET_SKILLS', payload: data.skills })
        } else if (data.status === 'cancelled') {
          // User cancelled the dialog — nothing to do
        } else {
          console.error('[ConfigList] skill install failed:', data)
        }
      })
      .catch(err => console.error('[ConfigList] skill install error:', err))
  }

  // ---- Skill ----
  handleSkillClick(skillId) {
    this.props.dispatch(selectConfig(skillId))
  }

  handleSkillToggle(e, skillId) {
    e.stopPropagation()
    this.props.dispatch(toggleSkillEnabled(skillId))
  }

  handleSkillContentToggle(e, skillId) {
    e.stopPropagation()
    this.props.dispatch(toggleSkillContentInjected(skillId))
  }

  // ---- MCP ----
  handleMcpClick(mcpId) {
    this.props.dispatch(selectConfig(mcpId))
  }

  // ---- Renderers ----
  renderSystem() {
    return (
      <div className="config-list__textarea-wrap">
        <textarea
          className="detail-view__textarea detail-view__textarea--system"
          value={this.props.systemPrompt}
          onChange={this.handleSystemChange.bind(this)}
          placeholder="输入附加系统指令..."
          rows={16}
        />
        <div className="config-list__hint">修改后自动合并到基础系统指令，保存到本地</div>
      </div>
    )
  }

  renderTools() {
    const { tools, selectedConfigId } = this.props
    return (
      <div className="config-list__items">
        {tools.length === 0 && (
          <div className="config-list__empty">暂无工具</div>
        )}
        {tools.map(tool => (
          <div
            key={tool.id}
            className={`config-list__item ${selectedConfigId === tool.id ? 'config-list__item--selected' : ''} ${!tool.enabled ? 'config-list__item--disabled' : ''}`}
            onClick={() => this.handleToolClick(tool.id)}
          >
            <span className="config-list__item-icon">🔧</span>
            <span className="config-list__item-name">{tool.name}</span>
            {!tool.enabled && <span className="config-list__badge">off</span>}
          </div>
        ))}
      </div>
    )
  }

  renderSkills() {
    const { skills, selectedConfigId } = this.props
    return (
      <div className="config-list__items">
        <div className="config-list__skills-header">
          <button
            className="config-list__install-btn"
            onClick={this.handleSkillInstall.bind(this)}
            title="从本地文件夹安装技能"
          >
            + 安装技能
          </button>
        </div>
        {skills.length === 0 && (
          <div className="config-list__empty">暂无技能（点击「安装技能」添加）</div>
        )}
        {skills.map(skill => (
          <div
            key={skill.id}
            className={`config-list__item ${selectedConfigId === skill.id ? 'config-list__item--selected' : ''} ${skill.enabled === false ? 'config-list__item--disabled' : ''}`}
            onClick={() => this.handleSkillClick(skill.id)}
          >
            <span className="config-list__item-icon">⚙</span>
            <span className="config-list__item-name">{skill.name}</span>
            {skill.contentInjected ? (
              <span
                className={`config-list__skill-content-btn config-list__skill-content-btn--on`}
                title="由 LLM 激活后自动注入（通过 Task 开关控制）"
              >
                Content ✓
              </span>
            ) : (
              <button
                className={`config-list__skill-content-btn ${skill.enabled === false ? 'config-list__skill-content-btn--off' : ''}`}
                onClick={(e) => this.handleSkillContentToggle(e, skill.id)}
                disabled={skill.enabled === false}
                title={skill.enabled === false ? '需先启用技能' : '注入 Content（点击启用）'}
              >
                Content ○
              </button>
            )}
            {skill.enabled === false && <span className="config-list__badge">off</span>}
          </div>
        ))}
      </div>
    )
  }

  renderMcps() {
    const { mcps, selectedConfigId } = this.props
    return (
      <div className="config-list__items">
        {mcps.length === 0 && (
          <div className="config-list__empty">暂无 MCP（由用户在 UI 中添加）</div>
        )}
        {mcps.map(mcp => (
          <div
            key={mcp.id}
            className={`config-list__item ${selectedConfigId === mcp.id ? 'config-list__item--selected' : ''}`}
            onClick={() => this.handleMcpClick(mcp.id)}
          >
            <span className="config-list__item-icon">🔌</span>
            <span className="config-list__item-name">{mcp.name}</span>
          </div>
        ))}
      </div>
    )
  }

  renderContent() {
    switch (this.props.selectedTab) {
      case 'system': return this.renderSystem()
      case 'tools': return this.renderTools()
      case 'skills': return this.renderSkills()
      case 'mcps': return this.renderMcps()
      default: return null
    }
  }

  render() {
    return (
      <div className="config-list">
        {this.renderContent()}
      </div>
    )
  }
}

export default connect(state => ({
  selectedTab: state.context.selectedTab,
  selectedConfigId: state.context.selectedConfigId,
  systemPrompt: state.context.systemPrompt,
  tools: state.context.tools,
  skills: state.context.skills,
  mcps: state.context.mcps,
}))(ConfigList)
