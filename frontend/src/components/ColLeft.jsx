import React from 'react'
import { connect } from 'react-redux'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { toggleTaskExpanded, toggleTaskEnabled, selectItem, expandTask } from '../actions/act.context.jsx'
import ChatInput from './ChatInput.jsx'

// Shared markdown component with eye-toggle and optional reasoning block
class MarkdownItem extends React.Component {
  constructor(props) {
    super(props)
    this.state = { raw: false, reasoningExpanded: false }
  }

  toggle = () => {
    this.setState(s => ({ raw: !s.raw }))
  }

  toggleReasoning = (e) => {
    e.stopPropagation()
    this.setState(s => ({ reasoningExpanded: !s.reasoningExpanded }))
  }

  handleClick = () => {
    if (this.props.onSelect) this.props.onSelect()
  }

  render() {
    const { content, reasoning, icon, type, isSelected, onRetry } = this.props
    const { raw, reasoningExpanded } = this.state

    return (
      <div
        className={`chat-bubble chat-bubble--${type} ${isSelected ? 'chat-bubble--selected' : ''}`}
        onClick={this.handleClick}
      >
        <div className="chat-bubble__header">
          <span className="chat-bubble__icon">{icon}</span>
          <span className="chat-bubble__role">
            {type === 'assistant' ? 'AI' : type === 'user' ? 'You' : type}
          </span>
          {reasoning && (
            <button className="chat-bubble__toggle" onClick={this.toggleReasoning} title={reasoningExpanded ? 'Hide thinking' : 'Show thinking'}>
              💭 {reasoningExpanded ? '▲' : '▼'}
            </button>
          )}
          {onRetry && (
            <button className="chat-bubble__toggle chat-bubble__toggle--retry" onClick={e => { e.stopPropagation(); onRetry() }} title="重新执行">
              ↺
            </button>
          )}
          <button className="chat-bubble__toggle" onClick={this.toggle} title={raw ? 'Show rendered' : 'Show raw'}>
            {raw ? '👁‍🗨' : '📄'}
          </button>
        </div>
        <div className="chat-bubble__body">
          {reasoning && reasoningExpanded && (
            <div className="chat-bubble__reasoning">
              <pre className="chat-bubble__reasoning-text">{reasoning}</pre>
            </div>
          )}
          {raw ? (
            <pre className="chat-bubble__raw">{content}</pre>
          ) : (
            <div className="chat-bubble__md">
              <ReactMarkdown remarkPlugins={[remarkGfm]}>{content}</ReactMarkdown>
            </div>
          )}
        </div>
      </div>
    )
  }
}

// Inline streaming content for running tasks (only while task is in-progress)
class StreamContent extends React.Component {
  render() {
    const { thinkingContent, assistantContent, completed, selectedItemId, onItemSelect } = this.props
    // Only show while task is still running
    if (completed) return null
    if (!thinkingContent && !assistantContent) return null
    return (
      <div className="stream-content">
        {thinkingContent && (
          <div className="stream-content__thinking">
            <span className="stream-content__label">Thinking...</span>
            <pre className="stream-content__text">{thinkingContent}</pre>
          </div>
        )}
        {assistantContent && (
          <div className="stream-content__assistant">
            <MarkdownItem
              content={assistantContent}
              icon="🤖"
              type="assistant"
              isSelected={selectedItemId === '__streaming__'}
              onSelect={onItemSelect ? () => onItemSelect('__streaming__') : undefined}
            />
          </div>
        )}
      </div>
    )
  }
}

class ColLeft extends React.Component {
  constructor(props) {
    super(props)
    this.bodyRef = React.createRef()
  }

  componentDidUpdate(prevProps) {
    let shouldScroll = false

    for (const task of this.props.tasks) {
      const prev = prevProps.tasks.find(t => t.id === task.id)
      if (!prev) continue

      // Auto-expand tasks when they start running
      const wasRunning = !prev.completed && (prev.thinkingContent || prev.assistantContent)
      const isRunning = !task.completed && (
        task.thinkingContent || task.assistantContent ||
        (task.items || []).some(i => i.type === 'tool_call' && i.status === 'calling')
      )
      if (isRunning && !wasRunning && !this.props.expandedTaskIds.includes(task.id)) {
        this.props.dispatch(expandTask(task.id))
      }

      // When task completes, auto-select the last assistant item so it's expanded
      if (task.completed && !prev.completed) {
        const assistantItems = (task.items || []).filter(i => i.type === 'assistant')
        if (assistantItems.length > 0) {
          const lastAssistant = assistantItems[assistantItems.length - 1]
          if (!this.props.selectedItemId || this.props.selectedItemId !== lastAssistant.id) {
            this.props.dispatch(selectItem(lastAssistant.id))
          }
        }
        shouldScroll = true
      }

      // Also scroll when streaming content is actively growing
      if (!task.completed && (task.assistantContent !== prev.assistantContent)) {
        shouldScroll = true
      }
    }

    if (shouldScroll && this.bodyRef.current) {
      this.bodyRef.current.scrollTop = this.bodyRef.current.scrollHeight
    }
  }

  handleItemClick = (itemId) => {
    const { selectedItemId } = this.props
    // Toggle: clicking selected item collapses it
    if (selectedItemId === itemId) {
      this.props.dispatch(selectItem(null))
    } else {
      this.props.dispatch(selectItem(itemId))
    }
  }

  handleRetry = (taskId) => {
    const { tasks } = this.props
    const taskIdx = tasks.findIndex(t => t.id === taskId)
    if (taskIdx < 0) return
    const isLast = taskIdx === tasks.length - 1

    let confirmed = false
    if (isLast) {
      confirmed = window.confirm('确定重新执行吗？当前回复将被清空。')
    } else {
      confirmed = window.confirm('该操作会删除后续所有任务，你确定吗？')
    }
    if (!confirmed) return

    // If not the last task, remove all tasks after this one
    if (!isLast) {
      for (let i = tasks.length - 1; i > taskIdx; i--) {
        this.props.dispatch({ type: 'REMOVE_TASK', payload: { taskId: tasks[i].id } })
      }
    }

    // Clear assistant replies in this task (keep user message), then resend
    this.props.dispatch({ type: 'RETRY_TASK', payload: { taskId } })

    // Get the user message from the target task (first item)
    const freshTasks = window.hiharness.store.getState().context.tasks
    const targetTask = freshTasks.find(t => t.id === taskId)
    if (!targetTask) return
    const userMessage = targetTask.items[0]?.content
    if (!userMessage || !window.hiharness.ws) return

    const contextState = window.hiharness.store.getState().context
    window.hiharness.ws.send({
      type: 'agent_chat',
      taskId,
      prompt: userMessage,
      state: contextState,
    })
    this.props.dispatch({ type: 'SENDING_SET', payload: true })
  }

  handleTaskToggle = (e, taskId) => {
    e.stopPropagation()
    this.props.dispatch(toggleTaskExpanded(taskId))
  }

  handleTaskCheckbox = (e, taskId) => {
    e.stopPropagation()
    this.props.dispatch(toggleTaskEnabled(taskId))
  }

  renderItem(item, taskId) {
    const { selectedItemId } = this.props
    const isSelected = selectedItemId === item.id
    const type = item.type

    if (type === 'user') {
      return (
        <div
          key={item.id}
          className={`chat-bubble chat-bubble--user ${isSelected ? 'chat-bubble--selected' : ''} ${!item.enabled ? 'chat-bubble--disabled' : ''}`}
          onClick={() => this.handleItemClick(item.id)}
        >
          <div className="chat-bubble__header">
            <span className="chat-bubble__icon">👤</span>
            <span className="chat-bubble__role">You</span>
          </div>
          <div className="chat-bubble__body">
            <div className="chat-bubble__raw">{item.content}</div>
          </div>
        </div>
      )
    }

    if (type === 'assistant') {
      // Only show retry on the last assistant item of the last task
      const lastTask = this.props.tasks[this.props.tasks.length - 1]
      const lastAssistant = lastTask?.items.filter(i => i.type === 'assistant').pop()
      const showRetry = lastAssistant?.id === item.id
      return (
        <MarkdownItem
          key={item.id}
          content={item.content}
          reasoning={item.reasoning}
          icon="🤖"
          type="assistant"
          isSelected={isSelected}
          onSelect={() => this.handleItemClick(item.id)}
          onRetry={showRetry ? this.handleRetry : undefined}
        />
      )
    }

    if (type === 'tool_call') {
      const isExpanded = isSelected
      const argsText = item.toolArgs || ''
      // Collapsed: single line "toolName: first 60 chars..."
      const summary = item.toolName + ': ' + (argsText.length > 60 ? argsText.slice(0, 60) + '…' : argsText)
      return (
        <div
          key={item.id}
          className={`chat-bubble chat-bubble--tool-call ${isSelected ? 'chat-bubble--selected' : ''} ${!item.enabled ? 'chat-bubble--disabled' : ''}`}
        >
          {isExpanded ? (
            <>
              <div className="chat-bubble__header">
                <span className="chat-bubble__icon">🔧</span>
                <span className="chat-bubble__role">{item.toolName || 'tool'}</span>
                {item.status === 'calling' && (
                  <span className="chat-bubble__status chat-bubble__status--calling">⟳</span>
                )}
                <span className="chat-bubble__expand-hint" onClick={() => this.handleItemClick(item.id)}>▲</span>
              </div>
              <div className="chat-bubble__body">
                <pre className="chat-bubble__raw">{argsText}</pre>
              </div>
            </>
          ) : (
            <div className="chat-bubble__body chat-bubble__body--compact" onClick={() => this.handleItemClick(item.id)}>
              <span className="chat-bubble__summary">{summary}</span>
              <span className="chat-bubble__expand-hint">▼</span>
            </div>
          )}
        </div>
      )
    }

    if (type === 'tool_exec') {
      const isExpanded = isSelected
      const resultText = item.content || item.toolResult || ''
      const summary = item.toolName + ': ' + (resultText.length > 60 ? resultText.slice(0, 60) + '…' : resultText)
      return (
        <div
          key={item.id}
          className={`chat-bubble chat-bubble--tool-result ${isSelected ? 'chat-bubble--selected' : ''} ${!item.enabled ? 'chat-bubble--disabled' : ''}`}
        >
          {isExpanded ? (
            <>
              <div className="chat-bubble__header">
                <span className="chat-bubble__icon">⚡</span>
                <span className="chat-bubble__role">{item.toolName || 'result'}</span>
                {item.status === 'error' && (
                  <span className="chat-bubble__status chat-bubble__status--error">✗</span>
                )}
                <span className="chat-bubble__expand-hint" onClick={() => this.handleItemClick(item.id)}>▲</span>
              </div>
              <div className="chat-bubble__body">
                <pre className="chat-bubble__raw">{resultText}</pre>
              </div>
            </>
          ) : (
            <div className="chat-bubble__body chat-bubble__body--compact" onClick={() => this.handleItemClick(item.id)}>
              <span className="chat-bubble__summary">{summary}</span>
              <span className="chat-bubble__expand-hint">▼</span>
            </div>
          )}
        </div>
      )
    }

    if (type === 'error') {
      return (
        <div
          key={item.id}
          className={`chat-bubble chat-bubble--error ${isSelected ? 'chat-bubble--selected' : ''}`}
          onClick={() => this.handleItemClick(item.id)}
        >
          <div className="chat-bubble__header">
            <span className="chat-bubble__icon">❌</span>
            <span className="chat-bubble__role">Error</span>
          </div>
          <div className="chat-bubble__body">
            <div className="chat-bubble__raw">{item.content}</div>
          </div>
        </div>
      )
    }

    return null
  }

  renderTask(task) {
    const { expandedTaskIds } = this.props
    const isExpanded = expandedTaskIds.includes(task.id)
    const isRunning = !task.completed && (task.thinkingContent || task.assistantContent)

    return (
      <div key={task.id} className={`task-item ${!task.enabled ? 'task-item--disabled' : ''}`}>
        <div className="task-item__header" onClick={e => this.handleTaskToggle(e, task.id)}>
          <input
            type="checkbox"
            checked={task.enabled}
            onChange={e => this.handleTaskCheckbox(e, task.id)}
            title="Enable/disable task"
          />
          <span className="task-item__expand">{isExpanded ? '▼' : '▶'}</span>
          <span className="task-item__title" title={task.title}>{task.title}</span>
          {isRunning && <span className="task-item__running-dot" title="Running">●</span>}
          {task.completed && <span className="task-item__done-badge" title="Completed">✓</span>}
        </div>

        {isExpanded && (
          <div className="task-item__body">
            {/* Completed items first: user → tool_calls → tool_exec → assistant */}
            {(task.items || []).map(item => this.renderItem(item, task.id))}
            {/* Streaming content at the bottom while task is still running */}
            <StreamContent
              thinkingContent={task.thinkingContent}
              assistantContent={task.assistantContent}
              completed={task.completed}
              selectedItemId={this.props.selectedItemId}
              onItemSelect={(itemId) => this.handleItemClick(itemId)}
            />
          </div>
        )}
      </div>
    )
  }

  render() {
    const { tasks } = this.props

    return (
      <div className="col-left">
        <div className="col-left__body" ref={this.bodyRef}>
          {tasks.length === 0 ? (
            <div className="col-left__empty">
              <span>No messages yet. Start a conversation below.</span>
            </div>
          ) : (
            tasks.map(task => this.renderTask(task))
          )}
        </div>
        <div className="col-left__input">
          <ChatInput />
        </div>
      </div>
    )
  }
}

export default connect(state => ({
  tasks: state.context.tasks,
  expandedTaskIds: state.context.expandedTaskIds,
  selectedItemId: state.context.selectedItemId,
}))(ColLeft)
