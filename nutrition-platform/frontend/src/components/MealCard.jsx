import React from 'react'

export default function MealCard({ meal }) {
  return (
    <div className="py-4 border-b border-line last:border-b-0 last:pb-0 first:pt-0">
      <div className="font-mono text-[11px] text-primary uppercase tracking-wide mb-1">{meal.reason}</div>
      <div className="text-ink text-[15px]">{meal.meal}</div>
      <div className="font-mono text-xs text-muted mt-1.5">
        {meal.protein} · {meal.carbohydrates} carbs · {meal.fat} fat · {meal.calories}
      </div>
    </div>
  )
}
