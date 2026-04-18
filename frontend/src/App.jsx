import React from 'react'
import { connect } from 'react-redux'
import PageChat from './components/PageChat.jsx'

class App extends React.Component {
  render() {
    return <PageChat />
  }
}

export default connect(state => state)(App)
