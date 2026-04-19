import React from 'react'
import { connect } from 'react-redux'
import { toggleToolEnabled, selectConfig, toggleSkillEnabled, updateItemField } from '../actions/act.context.jsx'

// Which item types are editable, and which field to edit
const EDITABLE_ITEMS = {
  user: 'content',
  assistant: 'content',
  tool_exec: 'toolResult',
  error: 'content',
}

class DetailView extends React.Component {
  constructor(props) {
    super(props)
    this.state = {
      // { fieldPath: { localValue, isDirty } } e.g. { 'content': { localValue: '...', isDirty: false } }
      localValues: {},
    }
  }

  // When selected item changes, reset local values
  componentDidUpdate(prevProps) {
    if (prevProps.selectedItemId !== this.props.selectedItemId) {
      this.setState({ localValues: {} })
    }
  }

  _getItem() {
    const { tasks, selectedItemId } = this.props
    for (const t of tasks) {
      // Check streaming assistant content (selected while task is running)
      if (selectedItemId === '__streaming__' && t.assistantContent) {
        return {
          item: { id: '__streaming__', type: 'assistant', content: t.assistantContent, reasoning: null },
          taskId: t.id
        }
      }
      const found = t.items.find(i => i.id === selectedItemId)
      if (found) return { item: found, taskId: t.id }
    }
    return null
  }

  _getLocalValue(field) {
    const key = field
    if (this.state.localValues[key] !== undefined) {
      return this.state.localValues[key].localValue
    }
    const result = this._getItem()
    if (!result) return ''
    return result.item[field] || ''
  }

  _isDirty(field) {
    const key = field
    return this.state.localValues[key] !== undefined
      ? this.state.localValues[key].isDirty
      : false
  }

  _handleChange(field, value) {
    const result = this._getItem()
    if (!result) return
    const original = result.item[field] || ''
    this.setState(s => ({
      localValues: {
        ...s.localValues,
        [field]: { localValue: value, isDirty: value !== original }
      }
    }))
  }

  _handleBlur(field) {
    const key = field
    const entry = this.state.localValues[key]
    if (!entry || !entry.isDirty) return
    const result = this._getItem()
    if (!result) return
    this.props.dispatch(updateItemField(result.taskId, result.item.id, field, entry.localValue))
    this.setState(s => ({
      localValues: {
        ...s.localValues,
        [key]: { ...s.localValues[key], isDirty: false }
      }
    }))
  }

  _renderEditableField(item, taskId, field, label, extraClass = '') {
    const value = this._getLocalValue(field)
    const isDirty = this._isDirty(field)
    return (
      <div className="detail-view__field">
        <label className="detail-view__label">{label}</label>
        <textarea
          className={`detail-view__textarea ${extraClass}`}
          value={value}
          rows={extraClass.includes('--tall') ? 20 : 3}
          onChange={e => this._handleChange(field, e.target.value)}
          onBlur={() => this._handleBlur(field)}
        />
        <div className={`detail-view__save-hint detail-view__save-hint--${isDirty ? 'dirty' : 'saved'}`}>
          {isDirty ? '未保存' : '已保存'}
        </div>
      </div>
    )
  }

  _renderReadOnlyField(label, children) {
    return (
      <div className="detail-view__field">
        <label className="detail-view__label">{label}</label>
        {children}
      </div>
    )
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
    const result = this._getItem()
    if (!result) return null
    const { item, taskId } = result

    // Determine if this item type is editable
    const editableField = EDITABLE_ITEMS[item.type]

    return (
      <div className="detail-view__section">
        <div className="detail-view__section-title">
          {item.type === 'tool_call' && `🔧 工具调用: ${item.toolName}`}
          {item.type === 'tool_exec' && `⚡ 工具结果: ${item.toolName}`}
          {item.type === 'user' && '👤 用户消息'}
          {item.type === 'assistant' && '🤖 助手回复'}
          {item.type === 'error' && '❌ 错误'}
          {editableField && (
            <span className="detail-view__section-editable-hint">（可编辑）</span>
          )}
        </div>

        {item.tool_call_id && (
          this._renderReadOnlyField('tool_call_id',
            <div className="detail-view__value detail-view__value--mono">{item.tool_call_id}</div>
          )
        )}

        {item.toolArgs && (
          this._renderReadOnlyField('参数',
            <pre className="detail-view__code">{item.toolArgs}</pre>
          )
        )}

        {/* Editable content/toolResult field */}
        {editableField ? (
          this._renderEditableField(item, taskId, editableField, '内容', 'detail-view__textarea--tall')
        ) : (
          (item.content || item.toolResult) && this._renderReadOnlyField('内容',
            <pre className="detail-view__code detail-view__code--scrollable">
              {item.toolResult || item.content}
            </pre>
          )
        )}

        {item.reasoning && (
          this._renderReadOnlyField('推理',
            <pre className="detail-view__code detail-view__code--think">{item.reasoning}</pre>
          )
        )}

        {item.tool_calls && item.tool_calls.length > 0 && (
          this._renderReadOnlyField('tool_calls',
            <pre className="detail-view__code">{JSON.stringify(item.tool_calls, null, 2)}</pre>
          )
        )}

        {item.status && (
          this._renderReadOnlyField('状态',
            <div className={`detail-view__value detail-view__value--status detail-view__value--status-${item.status}`}>
              {item.status}
            </div>
          )
        )}

        {item.enabled !== undefined && (
          this._renderReadOnlyField('参与 Context',
            <div className="detail-view__value">{item.enabled ? '是' : '否'}</div>
          )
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
