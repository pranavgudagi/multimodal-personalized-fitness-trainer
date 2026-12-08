import React from 'react'
import ReactDOM from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import App from './App.jsx'
import './index.css'

// Carry existing browser data across the project rename before React reads it.
try {
  for (const suffix of ['_session_v1', '_camera_id', '-theme']) {
    const previous = 'fuel' + suffix
    const current = 'trainer' + suffix
    const value = localStorage.getItem(previous)
    if (value === null) continue
    if (localStorage.getItem(current) === null) localStorage.setItem(current, value)
    localStorage.removeItem(previous)
  }
} catch {
  // Storage can be unavailable in private browsing.
}

ReactDOM.createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <BrowserRouter>
      <App />
    </BrowserRouter>
  </React.StrictMode>,
)
