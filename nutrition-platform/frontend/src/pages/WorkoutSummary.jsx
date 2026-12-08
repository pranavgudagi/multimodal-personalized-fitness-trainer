import React, { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api, ApiError } from '../api/client.js'
import { useSession } from '../state/SessionContext.jsx'
import { Card, ErrorBanner, Empty } from '../components/Ui.jsx'
import WorkoutSummaryCard from '../components/WorkoutSummaryCard.jsx'

const EXERCISES = ['Bicep Curl', 'Squat', 'Push-up', 'Deadlift', 'Lunge']

export default function WorkoutSummary() {
  const { profile, workout, setWorkout } = useSession()
  const nav = useNavigate()
  const [mode, setMode] = useState('mock')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)
  const [manual, setManual] = useState({
    exerciseType: 'Bicep Curl', durationMinutes: 35, repetitions: 48, sets: 4,
    intensity: 'moderate', caloriesBurned: 220, formScore: 82,
  })

  const runMock = async (exercise) => {
    setLoading(true); setError(null)
    try {
      const w = await api.generateMockWorkout(profile?.weight_kg || 70, exercise)
      setWorkout(w)
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Could not generate a mock workout.')
    } finally {
      setLoading(false)
    }
  }

  const submitManual = async (e) => {
    e.preventDefault()
    setLoading(true); setError(null)
    try {
      const w = await api.createWorkout({ ...manual, trainedMuscles: [] })
      setWorkout(w)
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Could not save this workout — check the values.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="max-w-3xl mx-auto px-6 py-14">
      <h1 className="font-display text-3xl mb-2">Session input</h1>
      <p className="text-muted text-sm mb-8">
        Log a completed workout or generate a sample session to explore your nutrition report.
      </p>

      <ErrorBanner message={error} onRetry={mode === 'mock' ? () => runMock() : undefined} />

      <div className="flex gap-2 mb-6">
        {['mock', 'manual'].map(m => (
          <button
            key={m}
            onClick={() => setMode(m)}
            className={`font-mono text-xs uppercase px-4 py-2 rounded-full border transition-colors ${
              mode === m ? 'border-amber text-amber' : 'border-line text-muted hover:text-ink'
            }`}
          >
            {m === 'mock' ? 'Mock data' : 'Manual input'}
          </button>
        ))}
      </div>

      {mode === 'mock' && (
        <Card title="Generate a mock session">
          <p className="text-sm text-muted mb-4">Stands in for the real MediaPipe/LSTM pipeline output.</p>
          <div className="flex flex-wrap gap-2 mb-2">
            {EXERCISES.map(ex => (
              <button
                key={ex}
                disabled={loading}
                onClick={() => runMock(ex)}
                className="font-mono text-xs border border-line px-4 py-2.5 rounded hover:border-primary hover:text-primary transition-colors disabled:opacity-50"
              >
                {ex}
              </button>
            ))}
          </div>
        </Card>
      )}

      {mode === 'manual' && (
        <Card title="Enter session manually">
          <form onSubmit={submitManual} className="grid grid-cols-2 gap-4">
            <Field label="Exercise">
              <select className="input" value={manual.exerciseType} onChange={e => setManual(m => ({ ...m, exerciseType: e.target.value }))}>
                {EXERCISES.map(ex => <option key={ex}>{ex}</option>)}
              </select>
            </Field>
            <Field label="Intensity">
              <select className="input" value={manual.intensity} onChange={e => setManual(m => ({ ...m, intensity: e.target.value }))}>
                <option value="low">Low</option><option value="moderate">Moderate</option><option value="high">High</option>
              </select>
            </Field>
            <Field label="Duration (min)">
              <input className="input" type="number" value={manual.durationMinutes} onChange={e => setManual(m => ({ ...m, durationMinutes: +e.target.value }))} />
            </Field>
            <Field label="Calories burned">
              <input className="input" type="number" value={manual.caloriesBurned} onChange={e => setManual(m => ({ ...m, caloriesBurned: +e.target.value }))} />
            </Field>
            <Field label="Reps">
              <input className="input" type="number" value={manual.repetitions} onChange={e => setManual(m => ({ ...m, repetitions: +e.target.value }))} />
            </Field>
            <Field label="Sets">
              <input className="input" type="number" value={manual.sets} onChange={e => setManual(m => ({ ...m, sets: +e.target.value }))} />
            </Field>
            <Field label="Form score">
              <input className="input" type="number" min={0} max={100} value={manual.formScore} onChange={e => setManual(m => ({ ...m, formScore: +e.target.value }))} />
            </Field>
            <button disabled={loading} className="col-span-2 mt-2 trainer-primary font-display text-sm py-3.5 rounded disabled:opacity-50 transition-colors">
              {loading ? 'Saving…' : 'Save session'}
            </button>
          </form>
        </Card>
      )}

      <div className="mt-8">
        {workout ? (
          <>
            <WorkoutSummaryCard workout={workout} />
            <button
              onClick={() => nav('/dashboard')}
              className="mt-6 w-full trainer-primary font-display text-sm py-3.5 rounded transition"
            >
              Continue to nutrition analysis →
            </button>
          </>
        ) : (
          <Empty title="No session yet" hint="Generate a mock session or enter one manually above." />
        )}
      </div>

    </div>
  )
}

function Field({ label, children }) {
  return (
    <div>
      <label className="block font-mono text-[11px] text-muted uppercase tracking-wide mb-1.5">{label}</label>
      {children}
    </div>
  )
}
