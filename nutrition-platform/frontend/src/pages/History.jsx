import React from 'react'
import { useSession } from '../state/SessionContext.jsx'
import { Empty } from '../components/Ui.jsx'
import { Link } from 'react-router-dom'

export default function History() {
  const { history } = useSession()

  if (!history?.length) {
    return (
      <div className="max-w-4xl mx-auto px-6 py-14">
        <h1 className="font-display text-3xl mb-8">Session history</h1>
        <Empty title="No sessions yet" hint="Workouts with generated recommendations will appear here." action={<Link to="/workout" className="trainer-primary inline-flex px-4 py-2">Log a workout</Link>} />
      </div>
    )
  }

  return (
    <div className="max-w-4xl mx-auto px-6 py-14">
      <h1 className="font-display text-3xl mb-2">Session history</h1>
      <p className="text-muted text-sm mb-8">Sessions saved in this browser.</p>
      <ul className="trainer-surface divide-y divide-line">
        {history.map((h, i) => (
          <li key={i} className="p-4 sm:p-6">
            <div className="flex items-center justify-between flex-wrap gap-3">
              <div>
                <div className="font-display text-lg">{h.workout?.exercise_type}</div>
                <div className="font-mono text-xs text-muted mt-1">
                  {h.workout?.duration_minutes} min · {h.workout?.intensity} intensity · {new Date(h.at).toLocaleString()}
                </div>
              </div>
              <div className="font-mono text-xs text-primary">{h.recommendation?.recommendations?.length ?? 0} meals suggested</div>
            </div>
          </li>
        ))}
      </ul>
    </div>
  )
}
