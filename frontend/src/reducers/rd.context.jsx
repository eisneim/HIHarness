import update from 'react-addons-update'
import { v4 as uuid } from 'uuid'

export default function contextReducer(props = {}, action, spdpd, state) {
  const { payload, type } = action

  switch (type) {
    // ---- Restore from localStorage ----
    // ---- Restore from localStorage ----
    case 'RESTORE_STATE':
      return payload.context || props

    // ---- Reset (clear tasks, keep config) ----
    case 'RESET_TASKS':
      return update(props, {
        tasks: { $set: [] },
        selectedItemId: { $set: null },
        expandedTaskIds: { $set: [] }
      })

    // ---- Update tools from server ----
    case 'UPDATE_TOOLS':
      return update(props, {
        tools: { $set: payload.tools }
      })

    // ---- Update skills from server ----
    case 'UPDATE_SKILLS':
      return update(props, {
        skills: { $set: payload.skills.map(s => ({ ...s, contentInjected: false })) }
      })

    case 'UPDATE_MODEL':
      return update(props, {
        model: { $set: payload.model }
      })

    case 'UPDATE_CONTEXT_SIZE':
      return update(props, {
        context_size: { $set: payload.context_size }
      })

    case 'SET_CONTEXT_SIZE':
      return update(props, {
        context_tokens: { $set: payload.tokens },
        context_size: { $set: payload.limit },
      })

    case 'TOGGLE_SKILL_CONTENT_INJECTED': {
      const skillIdx = props.skills.findIndex(s => s.id === payload.skillId)
      if (skillIdx < 0) return props
      return update(props, {
        skills: {
          [skillIdx]: { contentInjected: { $apply: v => !v } }
        }
      })
    }

    case 'SET_SKILL_CONTENT_INJECTED': {
      const skillIdx = props.skills.findIndex(s => s.id === payload.skillId)
      if (skillIdx < 0) return props
      return update(props, {
        skills: {
          [skillIdx]: { contentInjected: { $set: payload.value } }
        }
      })
    }

    // ---- UI State ----
    case 'SELECT_ITEM':
      return update(props, {
        selectedItemId: { $set: payload.itemId },
        selectedConfigId: { $set: null }
      })

    case 'SELECT_TAB':
      return update(props, {
        selectedTab: { $set: payload.tab },
        selectedItemId: { $set: null },
        selectedConfigId: { $set: null }
      })

    case 'SELECT_CONFIG':
      return update(props, {
        selectedConfigId: { $set: payload.configId },
        selectedItemId: { $set: null }
      })

    case 'TOGGLE_TASK_EXPANDED': {
      const idx = props.expandedTaskIds.indexOf(payload.taskId)
      const newIds = idx >= 0
        ? props.expandedTaskIds.filter(id => id !== payload.taskId)
        : [...props.expandedTaskIds, payload.taskId]
      return update(props, { expandedTaskIds: { $set: newIds } })
    }

    case 'EXPAND_TASK': {
      if (props.expandedTaskIds.includes(payload.taskId)) return props
      return update(props, {
        expandedTaskIds: { $push: [payload.taskId] }
      })
    }

    case 'COLLAPSE_TASK': {
      if (!props.expandedTaskIds.includes(payload.taskId)) return props
      return update(props, {
        expandedTaskIds: { $set: props.expandedTaskIds.filter(id => id !== payload.taskId) }
      })
    }

    // ---- Config ----
    // Sets the server-built base system prompt (read-only, from /api/config).
    // Does NOT overwrite the user's editable extra prompt (state.context.systemPrompt).
    case 'UPDATE_BASE_SYSTEM_PROMPT':
      return update(props, {
        baseSystemPrompt: { $set: payload.text }
      })

    // Sets the user's extra/additional system prompt (editable textarea).
    case 'UPDATE_SYSTEM_PROMPT':
      return update(props, {
        systemPrompt: { $set: payload.text }
      })

    case 'UPDATE_TOOL_CONFIG': {
      const toolIdx = props.tools.findIndex(t => t.id === payload.toolId)
      if (toolIdx < 0) return props
      return update(props, {
        tools: {
          [toolIdx]: { $merge: payload.updates }
        }
      })
    }

    case 'TOGGLE_TOOL_ENABLED': {
      const toolIdx = props.tools.findIndex(t => t.id === payload.toolId)
      if (toolIdx < 0) return props
      return update(props, {
        tools: {
          [toolIdx]: { enabled: { $apply: v => !v } }
        }
      })
    }

    case 'ADD_SKILL': {
      const skill = { id: uuid(), ...payload }
      return update(props, {
        skills: { $push: [skill] }
      })
    }

    case 'TOGGLE_SKILL_ENABLED': {
      const skillIdx = props.skills.findIndex(s => s.id === payload.skillId)
      if (skillIdx < 0) return props
      return update(props, {
        skills: {
          [skillIdx]: { enabled: { $apply: v => !(v === true) } }
        }
      })
    }

    case 'REMOVE_SKILL':
      return update(props, {
        skills: { $set: props.skills.filter(s => s.id !== payload.skillId) }
      })

    case 'SET_SKILLS':
      return update(props, {
        skills: { $set: payload.map(s => ({ ...s, contentInjected: false })) }
      })

    case 'UPDATE_SKILL': {
      const idx = props.skills.findIndex(s => s.id === payload.skillId)
      if (idx < 0) return props
      return update(props, {
        skills: { [idx]: { $merge: payload.updates } }
      })
    }

    case 'ADD_MCP': {
      const mcp = { id: uuid(), ...payload }
      return update(props, {
        mcps: { $push: [mcp] }
      })
    }

    case 'REMOVE_MCP':
      return update(props, {
        mcps: { $set: props.mcps.filter(m => m.id !== payload.mcpId) }
      })

    case 'UPDATE_MCP': {
      const idx = props.mcps.findIndex(m => m.id === payload.mcpId)
      if (idx < 0) return props
      return update(props, {
        mcps: { [idx]: { $merge: payload.updates } }
      })
    }

    // ---- Task ----
    case 'CREATE_TASK': {
      console.log('[reducer] CREATE_TASK:', payload.userMessage, 'taskId:', payload.taskId)
      const userItem = {
        id: uuid(),
        type: 'user',
        role: 'user',
        content: payload.userMessage,
        enabled: true,
        toolName: null,
        toolArgs: null,
        toolResult: null,
        status: null,
        reasoning: null,
        tool_calls: null,
        tool_call_id: null,
      }
      const newTask = {
        id: payload.taskId,
        title: payload.userMessage.slice(0, 60) + (payload.userMessage.length > 60 ? '...' : ''),
        createdAt: payload.createdAt,
        completed: false,
        enabled: true,
        items: [userItem],
        thinkingContent: '',
        assistantContent: '',
      }
      return update(props, {
        tasks: { $push: [newTask] },
        expandedTaskIds: { $push: [payload.taskId] },
        selectedItemId: { $set: userItem.id }
      })
    }

    case 'UPDATE_TASK_COMPLETED': {
      const taskIdx = props.tasks.findIndex(t => t.id === payload.taskId)
      if (taskIdx < 0) return props
      return update(props, {
        tasks: { [taskIdx]: { completed: { $set: payload.completed } } }
      })
    }

    case 'TOGGLE_TASK_ENABLED': {
      const taskIdx = props.tasks.findIndex(t => t.id === payload.taskId)
      if (taskIdx < 0) return props
      return update(props, {
        tasks: { [taskIdx]: { enabled: { $apply: v => !v } } }
      })
    }

    case 'SET_TASK_ENABLED': {
      const taskIdx = props.tasks.findIndex(t => t.id === payload.taskId)
      if (taskIdx < 0) return props
      return update(props, {
        tasks: { [taskIdx]: { enabled: { $set: payload.enabled } } }
      })
    }

    case 'TOGGLE_ITEM_ENABLED': {
      const taskIdx = props.tasks.findIndex(t => t.id === payload.taskId)
      if (taskIdx < 0) return props
      const itemIdx = props.tasks[taskIdx].items.findIndex(i => i.id === payload.itemId)
      if (itemIdx < 0) return props
      return update(props, {
        tasks: {
          [taskIdx]: {
            items: {
              [itemIdx]: { enabled: { $apply: v => !v } }
            }
          }
        }
      })
    }

    case 'REMOVE_TASK': {
      const taskIdx = props.tasks.findIndex(t => t.id === payload.taskId)
      if (taskIdx < 0) return props
      const newTasks = props.tasks.filter(t => t.id !== payload.taskId)
      // Clear selectedItemId if it pointed to an item in the removed task
      const selectedItemId = newTasks.some(t => t.items.some(i => i.id === props.selectedItemId))
        ? props.selectedItemId
        : null
      return update(props, {
        tasks: { $set: newTasks },
        selectedItemId: { $set: selectedItemId }
      })
    }

    case 'REMOVE_ITEM': {
      const taskIdx = props.tasks.findIndex(t => t.id === payload.taskId)
      if (taskIdx < 0) return props
      const newItems = props.tasks[taskIdx].items.filter(i => i.id !== payload.itemId)
      // Clear selectedItemId if it pointed to the removed item
      const selectedItemId = payload.itemId === props.selectedItemId ? null : props.selectedItemId
      return update(props, {
        tasks: {
          [taskIdx]: {
            items: { $set: newItems }
          }
        },
        selectedItemId: { $set: selectedItemId }
      })
    }

    case 'UPDATE_ITEM_FIELD': {
      const taskIdx = props.tasks.findIndex(t => t.id === payload.taskId)
      if (taskIdx < 0) return props
      const itemIdx = props.tasks[taskIdx].items.findIndex(i => i.id === payload.itemId)
      if (itemIdx < 0) return props
      return update(props, {
        tasks: {
          [taskIdx]: {
            items: {
              [itemIdx]: {
                [payload.field]: { $set: payload.value }
              }
            }
          }
        }
      })
    }

    // ---- Retry Task ----
    case 'RETRY_TASK': {
      const taskIdx = props.tasks.findIndex(t => t.id === payload.taskId)
      if (taskIdx < 0) return props
      // Keep only the first item (user message), discard everything after it
      const newItems = props.tasks[taskIdx].items.slice(0, 1)
      return update(props, {
        tasks: {
          [taskIdx]: {
            completed: { $set: false },
            thinkingContent: { $set: '' },
            assistantContent: { $set: '' },
            items: { $set: newItems }
          }
        },
        selectedItemId: { $set: null }
      })
    }

    // ---- Agent Streaming ----

    case 'AGENT_START': {
      return update(props, {
        tasks: {
          [props.tasks.findIndex(t => t.id === payload.taskId)]: {
            completed: { $set: false },
            thinkingContent: { $set: '' },
            assistantContent: { $set: '' }
          }
        },
        // Clear selectedItemId so DetailView doesn't show stale content from another task
        selectedItemId: { $set: null }
      })
    }

    case 'AGENT_THINK_CHUNK': {
      const taskIdx = props.tasks.findIndex(t => t.id === payload.taskId)
      if (taskIdx < 0) return props
      return update(props, {
        tasks: {
          [taskIdx]: {
            thinkingContent: { $apply: v => (v || '') + payload.text }
          }
        }
      })
    }

    case 'AGENT_CHUNK': {
      const taskIdx = props.tasks.findIndex(t => t.id === payload.taskId)
      if (taskIdx < 0) return props
      return update(props, {
        tasks: {
          [taskIdx]: {
            assistantContent: { $apply: v => (v || '') + payload.text }
          }
        }
      })
    }

    case 'AGENT_TOOL_CALL': {
      const taskIdx = props.tasks.findIndex(t => t.id === payload.taskId)
      if (taskIdx < 0) return props

      const newItem = {
        id: uuid(),
        type: 'tool_call',
        role: 'assistant',
        content: '',
        enabled: true,
        toolName: payload.name,
        toolArgs: payload.arguments_text,
        toolResult: null,
        status: 'calling',
        reasoning: null,
        tool_calls: null,
        tool_call_id: payload.tid,
      }

      return update(props, {
        tasks: {
          [taskIdx]: {
            items: { $push: [newItem] }
          }
        },
        selectedItemId: { $set: newItem.id }
      })
    }

    case 'AGENT_TOOL_ARG': {
      // Append arguments to the last tool_call item
      const taskIdx = props.tasks.findIndex(t => t.id === payload.taskId)
      if (taskIdx < 0) return props
      const items = props.tasks[taskIdx].items
      const lastIdx = items.length - 1
      if (lastIdx < 0) return props
      const lastItem = items[lastIdx]
      if (lastItem.type !== 'tool_call') return props

      return update(props, {
        tasks: {
          [taskIdx]: {
            items: {
              [lastIdx]: {
                toolArgs: { $apply: v => (v || '') + payload.argChunk }
              }
            }
          }
        }
      })
    }

    case 'AGENT_TOOL_EXEC': {
      const taskIdx = props.tasks.findIndex(t => t.id === payload.taskId)
      if (taskIdx < 0) return props
      const items = props.tasks[taskIdx].items

      // Find the most recent tool_call item by tid
      let toolCallIdx = -1
      for (let i = items.length - 1; i >= 0; i--) {
        if (items[i].type === 'tool_call' && items[i].tool_call_id === payload.tid) {
          toolCallIdx = i
          break
        }
      }

      if (toolCallIdx >= 0) {
        // Update the existing tool_call item with tool_calls and result
        const toolCall = items[toolCallIdx]
        const toolCallsArray = [{
          id: payload.tid,
          type: 'function',
          function: { name: payload.name, arguments: toolCall.toolArgs || '' }
        }]
        return update(props, {
          tasks: {
            [taskIdx]: {
              items: {
                [toolCallIdx]: {
                  status: { $set: payload.status === 'done' ? 'success' : 'error' },
                  toolResult: { $set: payload.result },
                  tool_calls: { $set: toolCallsArray }
                }
              }
            }
          }
        })
      }

      // Fallback: no matching tool_call found — insert tool_exec after last tool_call
      let insertIdx = items.length
      for (let i = items.length - 1; i >= 0; i--) {
        if (items[i].type === 'tool_call') { insertIdx = i + 1; break }
      }

      const newItem = {
        id: uuid(),
        type: 'tool_exec',
        role: 'tool',
        content: payload.result,
        enabled: true,
        toolName: payload.name,
        toolArgs: null,
        toolResult: payload.result,
        status: payload.status === 'done' ? 'success' : 'error',
        reasoning: null,
        tool_calls: null,
        tool_call_id: payload.tid || null,
      }

      return update(props, {
        tasks: {
          [taskIdx]: {
            items: { $splice: [[insertIdx, 0, newItem]] }
          }
        }
      })
    }

    case 'AGENT_DONE': {
      const taskIdx = props.tasks.findIndex(t => t.id === payload.taskId)
      if (taskIdx < 0) return props

      const task = props.tasks[taskIdx]
      const hasStreamingContent = task.thinkingContent || task.assistantContent

      // Extract <think>...</think> tags into separate reasoning field
      const stripReasoning = (text) => {
        const END = '<think>'
        const end = '</think>'
        const si = text.indexOf(END)
        const ei = text.indexOf(end)
        if (si === 0 && ei > 0) {
          return { reasoning: text.slice(END.length, ei).trim(), clean: text.slice(ei + end.length).trim() }
        }
        return { reasoning: null, clean: text }
      }

      const buildAssistantItem = (content) => {
        const { reasoning, clean } = stripReasoning(content)
        return {
          id: uuid(),
          type: 'assistant',
          role: 'assistant',
          content: clean,
          enabled: true,
          toolName: null,
          toolArgs: null,
          toolResult: null,
          status: 'success',
          reasoning: reasoning,
          tool_calls: null,
          tool_call_id: null,
        }
      }

      if (hasStreamingContent) {
        const assistantItem = buildAssistantItem((task.assistantContent || '').trim())
        const activeIds = payload.activeSkillIds || []
        return update(props, {
          tasks: {
            [taskIdx]: {
              completed: { $set: true },
              thinkingContent: { $set: '' },
              assistantContent: { $set: '' },
              items: { $push: [assistantItem] }
            }
          },
          selectedItemId: { $set: assistantItem.id },
          skills: { $set: props.skills.map(s => ({ ...s, contentInjected: activeIds.includes(s.id) })) }
        })
      }

      // Otherwise (tool calls were involved), add the final assistant item
      const assistantItem = buildAssistantItem(payload.text || '')
      const activeIds = payload.activeSkillIds || []
      return update(props, {
        tasks: {
          [taskIdx]: {
            completed: { $set: true },
            thinkingContent: { $set: '' },
            items: { $push: [assistantItem] }
          }
        },
        selectedItemId: { $set: assistantItem.id },
        // Sync contentInjected: active → true, others → false
        skills: { $set: props.skills.map(s => ({ ...s, contentInjected: activeIds.includes(s.id) })) }
      })
    }

    case 'AGENT_INTERRUPTED': {
      const taskIdx = props.tasks.findIndex(t => t.id === payload.taskId)
      if (taskIdx < 0) return props
      return update(props, {
        tasks: {
          [taskIdx]: { completed: { $set: true } }
        }
      })
    }

    case 'AGENT_ERROR': {
      const taskIdx = props.tasks.findIndex(t => t.id === payload.taskId)
      if (taskIdx < 0) return props

      const errorItem = {
        id: uuid(),
        type: 'error',
        role: 'assistant',
        content: `Error: ${payload.error}`,
        enabled: true,
        toolName: null,
        toolArgs: null,
        toolResult: null,
        status: 'error',
        reasoning: null,
        tool_calls: null,
        tool_call_id: null,
      }

      return update(props, {
        tasks: {
          [taskIdx]: {
            completed: { $set: true },
            items: { $push: [errorItem] }
          }
        }
      })
    }

    default:
      return props
  }
}
