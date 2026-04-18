import rootReducer from './rd.root.jsx'
import contextReducer from './rd.context.jsx'

export const appReducer = spdpd => (state = {}, action) => {
  return {
    root: rootReducer(state.root, action, spdpd, state),
    context: contextReducer(state.context, action, spdpd, state),
  }
}

export default appReducer
