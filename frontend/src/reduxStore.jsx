import { createStore, applyMiddleware } from 'redux'
import appReducer from './reducers/index.jsx'

const logger = store => next => action => {
  if (action.meta && action.meta.ignoreLog) return next(action)
  let result = next(action)
  // Auto-save to localStorage
  if (typeof localStorage !== 'undefined' && !action.meta?.ignorePersist) {
    const state = store.getState()
    try {
      localStorage.setItem('hiharness_state', JSON.stringify(state))
    } catch (e) {
      console.warn('Failed to persist state', e)
    }
  }
  return result
}

const createStoreWithMiddleware = applyMiddleware(logger)(createStore)

export function makeStore(instance, defaultState) {
  return createStoreWithMiddleware(
    appReducer(instance),
    defaultState
  )
}
