import React from 'react'

export function Card({ title, action, children, className = '' }) {
  return (
    <div className={`trainer-surface p-5 sm:p-6 ${className}`}>
      {(title || action) && (
        <div className="flex items-center justify-between mb-4">
          {title && (
            <h3 className="font-display text-base flex items-center gap-2">
              {title}
            </h3>
          )}
          {action}
        </div>
      )}
      {children}
    </div>
  )
}

export function Stat({ label, value, sub }) {
  return (
    <div className="bg-bg p-5">
      <div className="font-mono text-[10px] text-muted uppercase tracking-wide mb-2">{label}</div>
      <div className="font-display text-2xl">{value}{sub && <span className="font-body text-sm text-muted font-medium ml-1">{sub}</span>}</div>
    </div>
  )
}

export function Loading({ label = 'Loading…' }) {
  return (
    <div role="status" className="trainer-surface grid gap-3 p-6 text-muted text-sm">
      <span aria-hidden="true" className="h-3 w-2/3 rounded bg-panel2 motion-safe:animate-pulse" />
      <span aria-hidden="true" className="h-3 w-1/3 rounded bg-panel2 motion-safe:animate-pulse" />
      {label}
    </div>
  )
}

export function Empty({ title, hint, action }) {
  return (
    <div className="text-center py-14 text-muted font-mono text-sm border border-dashed border-line rounded">
      <span aria-hidden="true" className="mx-auto mb-3 grid h-9 w-9 place-items-center rounded-lg bg-amber-dim text-primary">≡</span>
      <div className="mb-2 font-body text-base font-semibold text-ink">{title}</div>
      {hint && <div className="text-xs mb-4">{hint}</div>}
      {action}
    </div>
  )
}

export function ErrorBanner({ message, onRetry }) {
  if (!message) return null
  return (
    <div role="alert" className="border border-danger/40 bg-danger-dim text-danger rounded-lg px-4 py-3 text-sm flex items-center justify-between gap-4 mb-4">
      <span>⚠ {message}</span>
      {onRetry && (
        <button onClick={onRetry} className="text-xs underline shrink-0">Retry</button>
      )}
    </div>
  )
}

export function Badge({ children, tone = 'info' }) {
  const tones = {
    info: 'border-primary text-primary',
    danger: 'border-danger text-danger',
    amber: 'border-amber text-amber',
  }
  return (
    <span className={`font-mono text-[11px] px-3 py-1.5 rounded-full border ${tones[tone]}`}>
      {children}
    </span>
  )
}
