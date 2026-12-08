import React from 'react'
import { Card, Stat } from './Ui.jsx'

export default function WorkoutSummaryCard({ workout }) {
  if (!workout) return null
  return (
    <Card title="Workout summary">
      <div className="grid grid-cols-2 md:grid-cols-4 gap-px bg-line border border-line mb-4">
        <Stat label="Exercise" value={workout.exercise_type} />
        <Stat label="Duration" value={workout.duration_minutes} sub="min" />
        <Stat label="Reps / Sets" value={`${workout.repetitions}/${workout.sets}`} />
        <Stat label="Intensity" value={workout.intensity} />
      </div>
      <div className="flex flex-wrap gap-4 text-sm text-muted font-mono">
        <span>Calories: <b className="text-ink">{workout.calories_burned ?? '—'}</b></span>
        <span>Form score: <b className="text-ink">{workout.form_score ?? '—'}</b></span>
        <span>Muscles: <b className="text-ink">{(workout.trained_muscles || []).join(', ') || '—'}</b></span>
        <span className="text-muted">source: {workout.source}</span>
      </div>
    </Card>
  )
}
