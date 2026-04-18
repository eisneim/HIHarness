import update from 'react-addons-update'

export default function rootReducer(props = {}, action, spdpd, state) {
  if (!spdpd || !spdpd.store) return props
  const { payload, type } = action

  switch (type) {
    case 'WS_CONNECTED':
      return update(props, {
        ws: { status: { $set: 'connected' } }
      })

    case 'WS_DISCONNECTED':
      return update(props, {
        ws: { status: { $set: 'disconnected' } }
      })

    case 'WS_AUTH_SUCCESS':
      return update(props, {
        ws: { clientId: { $set: payload.clientId } }
      })

    case 'WS_ERROR':
      return update(props, {
        ws: { error: { $set: payload } }
      })

    case 'SENDING_SET':
      return update(props, {
        loading: { sending: { $set: payload } }
      })

    default:
      return props
  }
}
