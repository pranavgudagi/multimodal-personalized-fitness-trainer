import React, { useEffect, useState } from 'react'
import { Theme } from '@radix-ui/themes'
import '@radix-ui/themes/styles.css'
import { Routes, Route, Link } from 'react-router-dom'
import NavBar from './components/NavBar.jsx'
import { SessionProvider } from './state/SessionContext.jsx'
import Landing from './pages/Landing.jsx'
import Profile from './pages/Profile.jsx'
import WorkoutSummary from './pages/WorkoutSummary.jsx'
import Dashboard from './pages/Dashboard.jsx'
import History from './pages/History.jsx'
import Settings from './pages/Settings.jsx'
import RecordWorkout from './pages/RecordWorkout.jsx'

export default function App() {
  const [mode, setMode] = useState(() => {
    try {
      const saved = localStorage.getItem('trainer-theme')
      if (saved === 'light' || saved === 'dark') return saved
    } catch {}
    return window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'
  })

  useEffect(() => {
    document.documentElement.dataset.theme = mode
    try { localStorage.setItem('trainer-theme', mode) } catch {}
  }, [mode])

  return (
    <SessionProvider>
      <Theme appearance={mode} accentColor="blue" grayColor="slate" radius="medium" className="trainer-app flex flex-col">
      <a href="#main-content" className="sr-only focus:not-sr-only focus:p-3">Skip to content</a>
      <NavBar mode={mode} onToggleTheme={() => setMode(value => value === 'dark' ? 'light' : 'dark')} />
      <main id="main-content" className="flex-1">
      <Routes>
        <Route path="/" element={<Landing />} />
        <Route path="/profile" element={<Profile />} />
        <Route path="/workout" element={<WorkoutSummary />} />
        <Route path="/record" element={<RecordWorkout />} />
        <Route path="/dashboard" element={<Dashboard />} />
        <Route path="/history" element={<History />} />
        <Route path="/settings" element={<Settings />} />
      </Routes>
      </main>
      <footer className="border-t border-line bg-panel2">
        <div className="mx-auto grid max-w-6xl grid-cols-2 gap-8 px-6 py-10 text-sm sm:grid-cols-3">
          <div className="col-span-2 sm:col-span-1"><Link to="/" className="font-display text-xl">AI Personal Fitness Tracker</Link><p className="mt-2 text-muted">Project PW26_GT05</p></div>
          <nav aria-label="Training links" className="grid content-start gap-2"><strong>Training</strong><Link to="/record" className="text-muted hover:underline">Workout studio</Link><Link to="/workout" className="text-muted hover:underline">Log workout</Link><Link to="/history" className="text-muted hover:underline">History</Link></nav>
          <nav aria-label="Account and nutrition links" className="grid content-start gap-2"><strong>Workspace</strong><Link to="/dashboard" className="text-muted hover:underline">Nutrition</Link><Link to="/profile" className="text-muted hover:underline">Profile</Link><Link to="/settings" className="text-muted hover:underline">Settings</Link></nav>
        </div>
      </footer>
      </Theme>
    </SessionProvider>
  )
}
