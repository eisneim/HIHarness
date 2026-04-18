import React from 'react'
import { connect } from 'react-redux'
import { selectTab } from '../actions/act.context.jsx'

const TABS = [
  { key: 'system', label: '附加系统指令' },
  { key: 'tools', label: '工具' },
  { key: 'skills', label: '技能' },
  { key: 'mcps', label: 'MCP' },
]

class TabBar extends React.Component {
  handleTabClick(tab) {
    this.props.dispatch(selectTab(tab))
  }

  render() {
    const { selectedTab } = this.props

    return (
      <div className="tab-bar">
        {TABS.map(tab => (
          <button
            key={tab.key}
            className={`tab-bar__tab ${selectedTab === tab.key ? 'tab-bar__tab--active' : ''}`}
            onClick={() => this.handleTabClick(tab.key)}
          >
            {tab.label}
          </button>
        ))}
      </div>
    )
  }
}

export default connect(state => ({
  selectedTab: state.context.selectedTab,
}))(TabBar)
