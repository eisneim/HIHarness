import React from 'react'
import { connect } from 'react-redux'
import { toggleToolEnabled, selectConfig, toggleSkillEnabled } from '../actions/act.context.jsx'

class DetailView extends React.Component {
  handleToggleTool(toolId) {
    this.props.dispatch(toggleToolEnabled(toolId))
  }

  handleToggleSkill(skillId) {
    this.props.dispatch(toggleSkillEnabled(skillId))
  }

  handleBackToList() {
    this.props.dispatch(selectConfig(null))
  }

  // ---- Tool Detail ----
  renderToolDetail(tool) {
    return (
      <div className="detail-view__section">
        <div className="detail-view__tool-header">
          <span className="detail-view__tool-name">🔧 {tool.name}</span>
          <button
            className={`detail-view__toggle-btn ${tool.enabled ? 'detail-view__toggle-btn--on' : 'detail-view__toggle-btn--off'}`}
            onClick={() => this.handleToggleTool(tool.id)}
          >
            {tool.enabled ? '启用中 ✓' : '已禁用 ✗'}
          </button>
        </div>

        <div className="detail-view__field">
          <label className="detail-view__label">描述</label>
          <div className="detail-view__value">{tool.description}</div>
        </div>

        <div className="detail-view__field">
          <label className="detail-view__label">参数定义</label>
          <pre className="detail-view__code">{JSON.stringify(tool.parameters, null, 2)}</pre>
        </div>
      </div>
    )
  }

  // ---- Skill Detail ----
  renderSkillDetail(skill) {
    return (
      <div className="detail-view__section">
        <div className="detail-view__tool-header">
          <span className="detail-view__tool-name">⚙ {skill.name}</span>
          <button
            className={`detail-view__toggle-btn ${skill.enabled !== false ? 'detail-view__toggle-btn--on' : 'detail-view__toggle-btn--off'}`}
            onClick={() => this.handleToggleSkill(skill.id)}
          >
            {skill.enabled !== false ? '启用中 ✓' : '已禁用 ✗'}
          </button>
        </div>

        {skill.whenToUse && (
          <div className="detail-view__field">
            <label className="detail-view__label">使用场景</label>
            <div className="detail-view__value">{skill.whenToUse}</div>
          </div>
        )}

        {skill.description && skill.description !== skill.whenToUse && (
          <div className="detail-view__field">
            <label className="detail-view__label">描述</label>
            <div className="detail-view__value">{skill.description}</div>
          </div>
        )}

        {skill.userInvocable !== undefined && (
          <div className="detail-view__field">
            <label className="detail-view__label">调用方式</label>
            <div className="detail-view__value">
              {skill.userInvocable
                ? <span className="detail-view__badge detail-view__badge--warn">用户触发</span>
                : <span className="detail-view__badge detail-view__badge--ok">自动注入</span>
              }
            </div>
          </div>
        )}

        {skill.params && skill.params.length > 0 && (
          <div className="detail-view__field">
            <label className="detail-view__label">参数</label>
            <div className="detail-view__params">
              {skill.params.map(p => (
                <div key={p.name} className="detail-view__param">
                  <span className="detail-view__param-name">{p.name}</span>
                  <span className="detail-view__param-type">{p.type}</span>
                  {p.required && <span className="detail-view__param-required">必填</span>}
                  {p.default !== undefined && p.default !== null && (
                    <span className="detail-view__param-default">默认: {String(p.default)}</span>
                  )}
                  {p.description && <div className="detail-view__param-desc">{p.description}</div>}
                </div>
              ))}
            </div>
          </div>
        )}

        {skill.allowedTools && skill.allowedTools.length > 0 && (
          <div className="detail-view__field">
            <label className="detail-view__label">允许的工具</label>
            <div className="detail-view__value">
              {skill.allowedTools.map(t => (
                <span key={t} className="detail-view__tool-tag">{t}</span>
              ))}
            </div>
          </div>
        )}

        {skill.content && (
          <div className="detail-view__field">
            <label className="detail-view__label">内容</label>
            <pre className="detail-view__code">{skill.content}</pre>
          </div>
        )}
      </div>
    )
  }

  // ---- MCP Detail ----
  renderMcpDetail(mcp) {
    return (
      <div className="detail-view__section">
        <div className="detail-view__section-title">🔌 {mcp.name}</div>
        <div className="detail-view__field">
          <label className="detail-view__label">配置</label>
          <pre className="detail-view__code">{JSON.stringify(mcp.config, null, 2)}</pre>
        </div>
      </div>
    )
  }

  // ---- Task Item Detail ----
  renderTaskItemDetail() {
    const { tasks, selectedItemId } = this.props
    let item = null
    for (const t of tasks) {
      const found = t.items.find(i => i.id === selectedItemId)
      if (found) { item = found; break }
    }
    if (!item) return null

    return (
      <div className="detail-view__section">
        <div className="detail-view__section-title">
          {item.type === 'tool_call' && `🔧 工具调用: ${item.toolName}`}
          {item.type === 'tool_exec' && `⚡ 工具结果: ${item.toolName}`}
          {item.type === 'user' && '👤 用户消息'}
          {item.type === 'assistant' && '🤖 助手回复'}
          {item.type === 'error' && '❌ 错误'}
        </div>

        {item.tool_call_id && (
          <div className="detail-view__field">
            <label className="detail-view__label">tool_call_id</label>
            <div className="detail-view__value detail-view__value--mono">{item.tool_call_id}</div>
          </div>
        )}

        {item.toolArgs && (
          <div className="detail-view__field">
            <label className="detail-view__label">参数</label>
            <pre className="detail-view__code">{item.toolArgs}</pre>
          </div>
        )}

        {(item.content || item.toolResult) && (
          <div className="detail-view__field">
            <label className="detail-view__label">内容</label>
            <pre className="detail-view__code detail-view__code--scrollable">
              {item.toolResult || item.content}
            </pre>
          </div>
        )}

        {item.reasoning && (
          <div className="detail-view__field">
            <label className="detail-view__label">推理</label>
            <pre className="detail-view__code detail-view__code--think">{item.reasoning}</pre>
          </div>
        )}

        {item.status && (
          <div className="detail-view__field">
            <label className="detail-view__label">状态</label>
            <div className={`detail-view__value detail-view__value--status detail-view__value--status-${item.status}`}>
              {item.status}
            </div>
          </div>
        )}

        {item.enabled !== undefined && (
          <div className="detail-view__field">
            <label className="detail-view__label">参与 Context</label>
            <div className="detail-view__value">{item.enabled ? '是' : '否'}</div>
          </div>
        )}
      </div>
    )
  }

  // ---- Main render ----
  renderContent() {
    const { selectedConfigId, selectedItemId, tools, skills, mcps } = this.props

    // Task item detail takes priority
    if (selectedItemId) {
      return this.renderTaskItemDetail()
    }

    // Config detail (tool / skill / mcp)
    if (selectedConfigId) {
      const tool = tools.find(t => t.id === selectedConfigId)
      if (tool) return this.renderToolDetail(tool)

      const skill = skills.find(s => s.id === selectedConfigId)
      if (skill) return this.renderSkillDetail(skill)

      const mcp = mcps.find(m => m.id === selectedConfigId)
      if (mcp) return this.renderMcpDetail(mcp)
    }

    // Nothing selected
    return (
      <div className="detail-view__empty">
        从左侧选择一个工具、技能、MCP 或任务项查看详情
      </div>
    )
  }

  render() {
    return (
      <div className="detail-view">
        <div className="detail-view__header">
          <span>详情</span>
        </div>
        <div className="detail-view__body">
          {this.renderContent()}
        </div>
      </div>
    )
  }
}

export default connect(state => ({
  selectedConfigId: state.context.selectedConfigId,
  selectedItemId: state.context.selectedItemId,
  tools: state.context.tools,
  skills: state.context.skills,
  mcps: state.context.mcps,
  tasks: state.context.tasks,
}))(DetailView)
