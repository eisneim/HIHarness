import React from 'react'
import { connect } from 'react-redux'
import TabBar from './TabBar.jsx'
import ConfigList from './ConfigList.jsx'
import TaskPanel from './TaskPanel.jsx'

class ColMiddle extends React.Component {
  render() {
    return (
      <div className="col-middle">
        <div className="col-middle__top">
          <TabBar />
          <ConfigList />
        </div>
        <div className="col-middle__divider" />
        <div className="col-middle__bottom">
          <TaskPanel />
        </div>
      </div>
    )
  }
}

export default connect(state => ({
  context: state.context,
}))(ColMiddle)
