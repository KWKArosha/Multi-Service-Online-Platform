import { Component, StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import App from './App.jsx'

class AppErrorBoundary extends Component {
  state = { hasError: false, errorMessage: '' }

  static getDerivedStateFromError(error) {
    return { hasError: true, errorMessage: error?.message || String(error) }
  }

  componentDidCatch(error, info) {
    console.error('Application render failed', error, info)
  }

  render() {
    if (this.state.hasError) {
      return (
        <main className="app-shell">
          <section className="upload-panel" role="alert">
            <p className="eyebrow">Something went wrong</p>
            <h1>The page could not display this upload</h1>
            <p className="error-text">{this.state.errorMessage || 'An unexpected rendering error occurred.'}</p>
            
            <button type="button" className="primary-button" onClick={() => window.location.reload()}>Reload page</button>
          </section>
        </main>
      )
    }
    return this.props.children
  }
}

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <AppErrorBoundary>
      <App />
    </AppErrorBoundary>
  </StrictMode>,
)
