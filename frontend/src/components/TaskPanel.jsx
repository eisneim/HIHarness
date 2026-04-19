import React from 'react'
import { connect } from 'react-redux'
import { toggleTaskExpanded, toggleTaskEnabled, selectItem, selectConfig, removeItem, removeTask, expandTask, collapseTask } from '../actions/act.context.jsx'

class TaskPanel extends React.Component {
  handleTaskToggle(taskId) {
    // Toggle expand/collapse AND sync with left panel
    this.props.dispatch(toggleTaskExpanded(taskId))
  }

  handleTaskCheckbox(e, taskId) {
    e.stopPropagation()
    this.props.dispatch(toggleTaskEnabled(taskId))
    // Auto-collapse in left panel after toggling enabled state
    this.props.dispatch(collapseTask(taskId))
  }

  handleRemoveItem(e, taskId, itemId) {
    e.stopPropagation()
    this.props.dispatch(removeItem(taskId, itemId))
  }

  handleRemoveTask(e, taskId) {
    e.stopPropagation()
    this.props.dispatch(removeTask(taskId))
  }

  handleItemClick(itemId) {
    this.props.dispatch(selectItem(itemId))
  }

  getItemIcon(type) {
    switch (type) {
      case 'user': return '👤'
      case 'assistant': return '🤖'
      case 'tool_call': return '🔧'
      case 'tool_exec': return '⚡'
      case 'error': return '❌'
      default: return '📝'
    }
  }

  getStatusIcon(status) {
    switch (status) {
      case 'success': return '✓'
      case 'error': return '✗'
      case 'pending': return '◌'
      case 'calling': return '⚙'
      default: return ''
    }
  }

  renderItem(item, taskId) {
    const isSelected = this.props.selectedItemId === item.id
    const statusIcon = this.getStatusIcon(item.status)
    const isEnabled = item.enabled

    let label = ''
    if (item.type === 'tool_call') {
      try {
        const args = JSON.parse(item.toolArgs || '{}')
        label = `${item.toolName}(${Object.keys(args).join(', ')})`
      } catch {
        label = item.toolName || 'tool_call'
      }
    } else if (item.type === 'tool_exec') {
      const result = item.toolResult || ''
      label = `${item.toolName}: ${result.slice(0, 40)}${result.length > 40 ? '...' : ''}`
    } else {
      label = item.content?.slice(0, 50) || ''
    }

    return (
      <div
        key={item.id}
        className={`task-panel__item task-panel__item--${item.type} ${isSelected ? 'task-panel__item--selected' : ''} ${!isEnabled ? 'task-panel__item--disabled' : ''}`}
        onClick={() => this.handleItemClick(item.id)}
      >
        <span className="task-panel__item-icon">{this.getItemIcon(item.type)}</span>
        {statusIcon && <span className={`task-panel__status task-panel__status--${item.status}`}>{statusIcon}</span>}
        <span className="task-panel__item-label">{label}</span>
        <button
          className="task-panel__remove-btn"
          onClick={(e) => this.handleRemoveItem(e, taskId, item.id)}
          title="删除"
        >🗑</button>
      </div>
    )
  }

  renderTask(task) {
    const isExpanded = this.props.expandedTaskIds.includes(task.id)
    const allEnabled = task.enabled
    const allItems = task.items || []
    const isRunning = !task.completed && (
      (task.thinkingContent && task.thinkingContent.length > 0) ||
      (task.assistantContent && task.assistantContent.length > 0) ||
      allItems.some(i => i.type === 'tool_call' && i.status === 'calling')
    )

    return (
      <div key={task.id} className={`task-panel__task ${isRunning ? 'task-panel__task--running' : ''}`}>
        <div
          className={`task-panel__task-header ${isExpanded ? 'task-panel__task-header--expanded' : ''}`}
          onClick={() => this.handleTaskToggle(task.id)}
        >
          {isRunning && <span className="task-panel__running-dot" title="运行中..." />}
          <input
            type="checkbox"
            className="task-panel__checkbox task-panel__checkbox--task"
            checked={allEnabled}
            onChange={(e) => this.handleTaskCheckbox(e, task.id)}
            onClick={(e) => e.stopPropagation()}
          />
          <span className="task-panel__expand-icon">{isExpanded ? '▼' : '▶'}</span>
          <span className="task-panel__task-title">{task.title}</span>
          <span className="task-panel__task-count">{allItems.length}</span>
          {task.completed && !allItems.some(i => i.status === 'error') && <span className="task-panel__done-badge">done</span>}
          {allItems.some(i => i.status === 'error') && <span className="task-panel__error-badge">error</span>}
          {!allEnabled && <span className="task-panel__disabled-badge">off</span>}
          <button
            className="task-panel__remove-btn task-panel__remove-btn--task"
            onClick={(e) => this.handleRemoveTask(e, task.id)}
            title="删除 Task"
          >🗑</button>
        </div>

        {isExpanded && (
          <div className="task-panel__task-body">
            {allItems.map(item => this.renderItem(item, task.id))}
          </div>
        )}
      </div>
    )
  }

  render() {
    const { tasks } = this.props

    return (
      <div className="task-panel">
        <div className="task-panel__header">
          <span>Tasks</span>
          <span className="task-panel__count">{tasks.length}</span>
        </div>
        <div className="task-panel__body">
          {tasks.length === 0 && (
            <div className="task-panel__empty">无任务记录</div>
          )}
          {tasks.map(task => this.renderTask(task))}
        </div>
      </div>
    )
  }
}

export default connect(state => ({
  tasks: state.context.tasks,
  expandedTaskIds: state.context.expandedTaskIds,
  selectedItemId: state.context.selectedItemId,
}))(TaskPanel)
