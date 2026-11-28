import { Component, type ReactNode } from 'react'
import Icon from './Icon'

type State = { error: Error | null }

/** Keeps the shell alive when a screen fails to load or render, and offers a reload. */
export default class ScreenError extends Component<{ children: ReactNode }, State> {
  state: State = { error: null }

  static getDerivedStateFromError(error: Error): State {
    return { error }
  }

  render() {
    const { error } = this.state
    if (!error) {
      return this.props.children
    }
    return (
      <div className="page">
        <h1 className="page-title">No se pudo abrir esta pantalla</h1>
        <div className="alert" role="alert">
          <Icon name="alert" />
          <p className="alert__text">{error.message}</p>
          <button type="button" className="button button--secondary" onClick={() => window.location.reload()}>
            Volver a cargar
          </button>
        </div>
      </div>
    )
  }
}
