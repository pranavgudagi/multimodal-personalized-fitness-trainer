import React, { useEffect, useState } from 'react'
import { api } from '../api/client.js'
import { Card, Badge } from '../components/Ui.jsx'
import { useSession } from '../state/SessionContext.jsx'

export default function Settings() {
  const { profile, reset } = useSession()
  const [health, setHealth] = useState('checking')

  useEffect(() => {
    api.health().then(() => setHealth('ok')).catch(() => setHealth('down'))
  }, [])

  return (
    <div className="max-w-2xl mx-auto px-6 py-14">
      <h1 className="font-display text-3xl mb-8">Settings</h1>

      <Card title="Backend connection" className="mb-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <span className="break-all font-mono text-sm text-muted">{import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'}</span>
          <Badge tone={health === 'ok' ? 'info' : 'danger'}>{health === 'checking' ? 'checking…' : health}</Badge>
        </div>
      </Card>

      <Card title="Current profile" className="mb-6">
        {profile ? (
          <pre className="font-mono text-xs text-muted whitespace-pre-wrap">{JSON.stringify(profile, null, 2)}</pre>
        ) : (
          <p className="text-sm text-muted">No profile created yet.</p>
        )}
      </Card>

      <Card title="Local session data">
        <p className="text-sm text-muted mb-4">Clears the locally cached profile, workout, recommendation, and history from this browser only.</p>
        <button
          onClick={() => { reset(); localStorage.removeItem('trainer_session_v1'); window.location.reload() }}
          className="border border-danger text-danger font-mono text-xs px-4 py-2.5 rounded hover:bg-danger-dim/30 transition-colors"
        >
          Clear local session data
        </button>
      </Card>
    </div>
  )
}
