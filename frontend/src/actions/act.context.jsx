import { v4 as uuid } from 'uuid'

// ---- UI State Actions ----

export function selectItem(itemId) {
  return {
    type: 'SELECT_ITEM',
    payload: { itemId }
  }
}

export function selectTab(tab) {
  return {
    type: 'SELECT_TAB',
    payload: { tab }
  }
}

export function selectConfig(configId) {
  return {
    type: 'SELECT_CONFIG',
    payload: { configId }
  }
}

export function toggleTaskExpanded(taskId) {
  return {
    type: 'TOGGLE_TASK_EXPANDED',
    payload: { taskId }
  }
}

export function expandTask(taskId) {
  return {
    type: 'EXPAND_TASK',
    payload: { taskId }
  }
}

export function collapseTask(taskId) {
  return {
    type: 'COLLAPSE_TASK',
    payload: { taskId }
  }
}

// ---- Config Actions ----

// Server's built base system prompt (read-only, displayed in Col3)
export function updateBaseSystemPrompt(text) {
  return {
    type: 'UPDATE_BASE_SYSTEM_PROMPT',
    payload: { text }
  }
}

// User's extra/additional system prompt (editable textarea)
export function updateSystemPrompt(text) {
  return {
    type: 'UPDATE_SYSTEM_PROMPT',
    payload: { text }
  }
}

export function updateToolConfig(toolId, updates) {
  return {
    type: 'UPDATE_TOOL_CONFIG',
    payload: { toolId, updates }
  }
}

export function toggleToolEnabled(toolId) {
  return {
    type: 'TOGGLE_TOOL_ENABLED',
    payload: { toolId }
  }
}

export function addSkill(skill) {
  return {
    type: 'ADD_SKILL',
    payload: skill
  }
}

export function removeSkill(skillId) {
  return {
    type: 'REMOVE_SKILL',
    payload: { skillId }
  }
}

export function setSkills(skills) {
  return {
    type: 'SET_SKILLS',
    payload: skills
  }
}

export function toggleSkillEnabled(skillId) {
  return {
    type: 'TOGGLE_SKILL_ENABLED',
    payload: { skillId }
  }
}

export function toggleSkillContentInjected(skillId) {
  return {
    type: 'TOGGLE_SKILL_CONTENT_INJECTED',
    payload: { skillId }
  }
}

export function setSkillContentInjected(skillId, value = true) {
  return {
    type: 'SET_SKILL_CONTENT_INJECTED',
    payload: { skillId, value }
  }
}

export function updateSkill(skillId, updates) {
  return {
    type: 'UPDATE_SKILL',
    payload: { skillId, updates }
  }
}

export function addMcp(mcp) {
  return {
    type: 'ADD_MCP',
    payload: mcp
  }
}

export function removeMcp(mcpId) {
  return {
    type: 'REMOVE_MCP',
    payload: { mcpId }
  }
}

export function updateMcp(mcpId, updates) {
  return {
    type: 'UPDATE_MCP',
    payload: { mcpId, updates }
  }
}

// ---- Task Actions ----

export function createTask(userMessage) {
  console.log('[action] createTask:', userMessage)
  const taskId = `task_${Date.now()}`
  return {
    type: 'CREATE_TASK',
    payload: {
      taskId,
      userMessage,
      createdAt: Date.now(),
    }
  }
}

export function updateTaskCompleted(taskId, completed) {
  return {
    type: 'UPDATE_TASK_COMPLETED',
    payload: { taskId, completed }
  }
}

// ---- Retry Task (clear assistant replies and resend) ----
export function retryTask(taskId) {
  return {
    type: 'RETRY_TASK',
    payload: { taskId }
  }
}

// ---- Item Actions ----

export function toggleTaskEnabled(taskId) {
  return {
    type: 'TOGGLE_TASK_ENABLED',
    payload: { taskId }
  }
}

export function toggleItemEnabled(taskId, itemId) {
  return {
    type: 'TOGGLE_ITEM_ENABLED',
    payload: { taskId, itemId }
  }
}

export function removeItem(taskId, itemId) {
  return {
    type: 'REMOVE_ITEM',
    payload: { taskId, itemId }
  }
}

export function removeTask(taskId) {
  return {
    type: 'REMOVE_TASK',
    payload: { taskId }
  }
}

export function updateItemField(taskId, itemId, field, value) {
  return {
    type: 'UPDATE_ITEM_FIELD',
    payload: { taskId, itemId, field, value }
  }
}

export function setTaskEnabled(taskId, enabled) {
  return {
    type: 'SET_TASK_ENABLED',
    payload: { taskId, enabled }
  }
}

// ---- Reset ----

export function resetTasks() {
  return {
    type: 'RESET_TASKS',
  }
}

export function updateTools(tools) {
  return {
    type: 'UPDATE_TOOLS',
    payload: { tools }
  }
}

export function updateSkills(skills) {
  return {
    type: 'UPDATE_SKILLS',
    payload: { skills }
  }
}

export function updateModel(model) {
  return {
    type: 'UPDATE_MODEL',
    payload: { model }
  }
}

export function updateContextSize(context_size) {
  return {
    type: 'UPDATE_CONTEXT_SIZE',
    payload: { context_size }
  }
}

export function setContextSize(tokens, limit) {
  return {
    type: 'SET_CONTEXT_SIZE',
    payload: { tokens, limit }
  }
}

export function agentStart(taskId) {
  return {
    type: 'AGENT_START',
    payload: { taskId }
  }
}

export function agentThinkChunk(taskId, text) {
  return {
    type: 'AGENT_THINK_CHUNK',
    payload: { taskId, text }
  }
}

export function agentChunk(taskId, text) {
  return {
    type: 'AGENT_CHUNK',
    payload: { taskId, text }
  }
}

export function agentToolCall(taskId, name, tid, arguments_text, status) {
  return {
    type: 'AGENT_TOOL_CALL',
    payload: { taskId, name, tid, arguments_text, status }
  }
}

export function agentToolArg(taskId, name, argChunk) {
  return {
    type: 'AGENT_TOOL_ARG',
    payload: { taskId, name, argChunk }
  }
}

export function agentToolExec(taskId, name, result, status) {
  return {
    type: 'AGENT_TOOL_EXEC',
    payload: { taskId, name, result, status }
  }
}

export function agentDone(taskId, text) {
  return {
    type: 'AGENT_DONE',
    payload: { taskId, text }
  }
}

export function agentInterrupted(taskId) {
  return {
    type: 'AGENT_INTERRUPTED',
    payload: { taskId }
  }
}

export function agentError(taskId, error) {
  return {
    type: 'AGENT_ERROR',
    payload: { taskId, error }
  }
}
