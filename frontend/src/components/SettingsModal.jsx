import React from 'react'
import Modal from './ui/Modal.jsx'

export default class SettingsModal extends React.Component {
  constructor(props) {
    super(props)
    this.state = {
      api_base: '',
      api_key: '',
      model: '',
      context_size: '',
      workspace_dir: '',
      error: '',
      saving: false,
      loaded: false,
    }
  }

  componentDidUpdate(prevProps) {
    if (!prevProps.isOpen && this.props.isOpen && !this.state.loaded) {
      this._fetch()
    }
  }

  _fetch = async () => {
    const wsHost = import.meta.env.DEV ? 'http://localhost:8001' : window.location.origin
    try {
      const r = await fetch(`${wsHost}/api/user_config`)
      if (!r.ok) throw new Error(r.status)
      const d = await r.json()
      this.setState({
        api_base: d.api_base || '',
        api_key: d.api_key || '',
        model: d.model || '',
        context_size: d.context_size != null ? String(d.context_size) : '',
        workspace_dir: d.workspace_dir || '',
        loaded: true,
        error: '',
      })
    } catch (e) {
      this.setState({ error: '加载配置失败: ' + e.message })
    }
  }

  _save = async () => {
    const { api_base, api_key, model, context_size, workspace_dir } = this.state
    const body = {
      llm: {
        api_base,
        api_key,
        model,
        context_size: context_size ? parseInt(context_size, 10) : undefined,
      },
      workspace_dir,
    }
    this.setState({ saving: true, error: '' })
    const wsHost = import.meta.env.DEV ? 'http://localhost:8001' : window.location.origin
    try {
      const r = await fetch(`${wsHost}/api/user_config`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      })
      const d = await r.json()
      if (!r.ok) throw new Error(d.detail || r.status)
      this.setState({ saving: false })
      this.props.onSaved()
    } catch (e) {
      this.setState({ error: e.message, saving: false })
    }
  }

  _browseWorkspace = async () => {
    const wsHost = import.meta.env.DEV ? 'http://localhost:8001' : window.location.origin
    try {
      const r = await fetch(`${wsHost}/api/open_file_dialog`)
      const d = await r.json()
      if (d.paths && d.paths.length) {
        this.setState({ workspace_dir: d.paths[0] })
      }
    } catch (_) {}
  }

  render() {
    const { isOpen, onClose } = this.props
    const { api_base, api_key, model, context_size, workspace_dir, error, saving } = this.state
    const canSave = api_base.trim() && api_key.trim() && model.trim()

    return (
      <Modal isOpen={isOpen} onClose={onClose} title="⚙ 设置">
        <div className="settings-modal">
          {error && <div className="settings-modal__error">{error}</div>}

          <div className="settings-modal__field">
            <label className="settings-modal__label">API Base</label>
            <input
              className="settings-modal__input"
              value={api_base}
              onChange={e => this.setState({ api_base: e.target.value })}
              placeholder="https://api.minimaxi.com/v1"
            />
          </div>

          <div className="settings-modal__field">
            <label className="settings-modal__label">API Key</label>
            <input
              className="settings-modal__input"
              type="password"
              value={api_key}
              onChange={e => this.setState({ api_key: e.target.value })}
              placeholder="sk-..."
            />
          </div>

          <div className="settings-modal__field">
            <label className="settings-modal__label">Model</label>
            <input
              className="settings-modal__input"
              value={model}
              onChange={e => this.setState({ model: e.target.value })}
              placeholder="MiniMax-M2.7"
            />
          </div>

          <div className="settings-modal__field">
            <label className="settings-modal__label">Context Size (max_tokens)</label>
            <input
              className="settings-modal__input"
              type="number"
              value={context_size}
              onChange={e => this.setState({ context_size: e.target.value })}
              placeholder="200000"
            />
          </div>

          <div className="settings-modal__field">
            <label className="settings-modal__label">Workspace 路径</label>
            <div className="settings-modal__row">
              <input
                className="settings-modal__input settings-modal__input--grow"
                value={workspace_dir}
                onChange={e => this.setState({ workspace_dir: e.target.value })}
                placeholder="/Users/.../workspace"
              />
              <button className="settings-modal__browse" onClick={this._browseWorkspace}>浏览…</button>
            </div>
          </div>

          <div className="settings-modal__footer">
            <button className="settings-modal__cancel" onClick={onClose}>取消</button>
            <button
              className="settings-modal__save"
              onClick={this._save}
              disabled={!canSave || saving}
            >
              {saving ? '保存中…' : '保存'}
            </button>
          </div>
        </div>
      </Modal>
    )
  }
}
