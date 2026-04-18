export function wsConnected() {
  return { type: 'WS_CONNECTED' }
}

export function wsDisconnected() {
  return { type: 'WS_DISCONNECTED' }
}

export function wsAuthSuccess(clientId) {
  return {
    type: 'WS_AUTH_SUCCESS',
    payload: { clientId }
  }
}

export function wsError(error) {
  return {
    type: 'WS_ERROR',
    payload: error
  }
}

export function sendingSet(isSending) {
  return {
    type: 'SENDING_SET',
    payload: isSending
  }
}
