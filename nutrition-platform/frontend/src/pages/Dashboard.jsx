import React, { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, ApiError } from '../api/client.js'
import { useSession } from '../state/SessionContext.jsx'
import { Card, Stat, Loading, Empty, ErrorBanner, Badge } from '../components/Ui.jsx'
import WorkoutSummaryCard from '../components/WorkoutSummaryCard.jsx'
import MealCard from '../components/MealCard.jsx'

export default function Dashboard() {
  const { profile, workout, recommendation, setRecommendation } = useSession()
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)

  const generate = async (forceProvider) => {
    if (!workout) return
    setLoading(true); setError(null)
    try {
      const rec = await api.recommend(workout.id, profile?.id, forceProvider)
      setRecommendation(rec)
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Could not generate a recommendation.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    if (workout && !recommendation) generate()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [workout])

  if (!workout) {
    return (
      <div className="max-w-3xl mx-auto px-6 py-14">
        <h1 className="font-display text-3xl mb-6">Nutrition report</h1>
        <Empty
          title="No workout session loaded yet"
          hint="Record a session, log a workout, or try a sample workout to generate a plan."
          action={<Link to="/workout" className="trainer-primary inline-flex px-4 py-2">Log a workout →</Link>}
        />
      </div>
    )
  }

  return (
    <div className="max-w-5xl mx-auto px-6 py-14">
      <div className="flex items-end justify-between flex-wrap gap-4 mb-8">
        <div>
          <h1 className="font-display text-3xl">Nutrition report</h1>
        </div>
        {recommendation && (
          <Badge tone={recommendation.workoutAnalysis?.mistakesFlagged?.length ? 'danger' : 'info'}>
            {recommendation.workoutAnalysis?.mistakesFlagged?.length ? 'form: needs work' : 'form: solid'}
          </Badge>
        )}
      </div>

      <ErrorBanner message={error} onRetry={() => generate()} />

      <div className="mb-8"><WorkoutSummaryCard workout={workout} /></div>

      {loading && <Loading label="Generating recommendation…" />}

      {!loading && recommendation && (
        <>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-px bg-line border border-line mb-6">
            <Stat label="Calories burned" value={recommendation.workoutAnalysis.caloriesBurned ?? '—'} sub="kcal" />
            <Stat label="Protein target" value={extractProteinTotal(recommendation)} sub="g" />
            <Stat label="Refuel window" value={extractWindow(recommendation)} />
            <Stat label="Mistakes flagged" value={recommendation.workoutAnalysis.mistakesFlagged?.length ?? 0} />
          </div>

          <div className="border-l-2 border-amber bg-panel border border-line rounded px-5 py-3.5 mb-8 font-mono text-sm text-muted">
            {recommendation.summary}
          </div>

          <div className="grid md:grid-cols-[1.3fr_1fr] gap-8">
            <Card
              title="Meal plan"
              action={
                <button onClick={() => generate()} className="font-mono text-[10.5px] border border-line text-muted px-2.5 py-1.5 rounded-full hover:border-amber hover:text-amber transition-colors">
                  ↻ regenerate
                </button>
              }
            >
              {recommendation.recommendations.map((m, i) => <MealCard key={i} meal={m} />)}
              <div className="mt-6 pt-5 border-t border-dashed border-line flex items-center justify-between">
                <span className="font-mono text-[11px] text-muted uppercase tracking-wide">Hydration target</span>
                <span className="font-display text-2xl text-primary">{recommendation.hydration}</span>
              </div>
            </Card>

            <Card title="Recovery notes">
              <ul className="flex flex-col gap-3.5">
                {recommendation.recoveryTips.map((t, i) => (
                  <li key={i} className="text-sm text-muted flex gap-2.5">
                    <span className="text-amber shrink-0">→</span>{t}
                  </li>
                ))}
              </ul>
              <div className="mt-6 pt-5 border-t border-line text-xs text-muted leading-relaxed">
                <div className="font-mono uppercase tracking-wide text-[10.5px] mb-1.5">Why this plan</div>
                {recommendation.explanation}
              </div>
              <div className="mt-4 text-[11px] text-muted/80 italic leading-relaxed">
                {recommendation.disclaimer}
              </div>
              <div className="mt-2 font-mono text-[10px] text-muted">
                provider: {recommendation.provider}
              </div>
            </Card>
          </div>
        </>
      )}
    </div>
  )
}

function extractProteinTotal(rec) {
  const first = rec.recommendations?.[0]?.protein || ''
  const match = first.match(/\d+/)
  return match ? match[0] : '—'
}
function extractWindow(rec) {
  return rec.recoveryTips?.[0]?.match(/[\d–\-]+ min/)?.[0] || '—'
}
