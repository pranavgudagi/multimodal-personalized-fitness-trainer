import React, { useEffect, useRef, useState } from 'react'
import { Badge, Button, Card } from '@radix-ui/themes'

const HISTORY_MS = 5000
const STALE_MS = 500

function parseLine(line) {
  const status = line.match(/bicep\s*:\s*(activated|active|relaxed)\b/i)
  if (status) {
    const signal = line.match(/signal\s*:\s*(-?\d+(?:\.\d+)?)/i)
    return { active: status[1].toLowerCase() !== 'relaxed', envelope: signal ? Number(signal[1]) : null }
  }
  const fields = line.trim().split(',')
  if (fields.length !== 4 || fields.some(field => !field.trim())) return null
  const [millis, raw, envelope, active] = fields.map(Number)
  if (!Number.isInteger(millis) || !Number.isInteger(raw) || !Number.isFinite(envelope) ||
      (active !== 0 && active !== 1)) return null
  return { active: Boolean(active), envelope }
}

export default function EmgPanel({ frameTime }) {
  const session = useRef(null)
  const samples = useRef([])
  const [baud, setBaud] = useState(115200)
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState('')
  const [view, setView] = useState({ samples: [], time: 0, synced: false })

  useEffect(() => {
    const timer = setInterval(() => {
      const now = performance.now()
      const synced = frameTime.current !== null && now - frameTime.current < STALE_MS
      const time = synced ? frameTime.current : now
      setView({ time, synced, samples: samples.current.filter(s => s.time >= time - HISTORY_MS && s.time <= time) })
    }, 100)
    return () => {
      clearInterval(timer)
      if (session.current) stop(session.current)
    }
  }, [frameTime])

  function stop(connection) {
    connection.stopped = true
    connection.reader?.cancel().catch(() => {})
    samples.current = []
  }

  async function connect() {
    if (session.current) return
    const connection = { stopped: false }
    session.current = connection
    setBusy(true)
    setMessage('')
    let port
    let opened = false
    try {
      port = await navigator.serial.requestPort()
      if (connection.stopped) return
      await port.open({ baudRate: baud })
      opened = true
      if (connection.stopped) return
      const reader = port.readable.getReader()
      connection.reader = reader
      const decoder = new TextDecoder()
      let partial = ''
      try {
        while (!connection.stopped) {
          const { value, done } = await reader.read()
          if (done || connection.stopped) break
          const time = performance.now()
          const lines = (partial + decoder.decode(value, { stream: true })).split('\n')
          partial = lines.pop().slice(-1024)
          for (const line of lines) {
            const sample = parseLine(line)
            if (sample) {
              samples.current.push({ ...sample, time })
              if (samples.current.length > 5000) samples.current.shift()
            } else if (/calibrat|relax|flex/i.test(line)) {
              setMessage(line.trim().slice(0, 160))
            }
          }
        }
      } finally {
        reader.releaseLock()
        connection.reader = null
      }
    } catch (error) {
      if (!connection.stopped && error.name !== 'NotFoundError') {
        setMessage('Check the Arduino connection and close Streamlit or Serial Monitor.')
      }
    } finally {
      if (opened) await port.close().catch(() => {})
      samples.current = []
      session.current = null
      if (!connection.stopped || connection.userDisconnected) setBusy(false)
    }
  }

  const latest = view.samples.at(-1)
  const age = latest ? view.time - latest.time : Infinity
  const fresh = age <= STALE_MS
  const useEnvelope = view.samples.some(sample => sample.envelope !== null)
  const peak = view.samples.reduce((max, sample) => Math.max(max, Math.abs(sample.envelope ?? 0)), 1)
  let previous
  const trace = view.samples.map(sample => {
    if (useEnvelope && sample.envelope === null) return ''
    const x = 500 * (1 - (view.time - sample.time) / HISTORY_MS)
    const level = useEnvelope ? Math.abs(sample.envelope) / peak : Number(sample.active)
    const command = previous !== undefined && sample.time - previous <= STALE_MS ? 'L' : 'M'
    previous = sample.time
    return `${command}${x.toFixed(1)},${(94 - 85 * level).toFixed(1)}`
  }).join(' ')

  return (
    <Card size="3" className="studio-card min-w-0" aria-labelledby="emg-heading">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 id="emg-heading" className="font-semibold">Muscle activity</h2>
        <Badge radius="full" color={fresh ? 'blue' : 'amber'}>{fresh ? 'EMG active' : 'EMG not active'}</Badge>
      </div>
      <div className="mt-5">
        <div className="studio-label">Bicep state</div>
        <div className="mt-1 text-3xl font-semibold tracking-tight" aria-live="polite">
          {fresh ? (latest.active ? 'Activated' : 'Relaxed') : 'No signal'}
        </div>
      </div>
      <svg viewBox="0 0 500 100" preserveAspectRatio="none" className="studio-chart mt-4 h-36 w-full rounded-lg border border-line" role="img"
        aria-label={useEnvelope ? 'EMG signal envelope over five seconds' : 'Muscle activation over five seconds'}>
        <path d="M0,94 H500" stroke="currentColor" className="text-muted" />
        <path d={trace} stroke="currentColor" className="text-primary" strokeWidth="2" fill="none" />
      </svg>
      <div className="mt-2 flex justify-between text-xs text-muted">
        <span>−5 seconds</span><span>{view.synced ? 'Video frame' : 'Live sensor time'}</span>
      </div>
      <p className="my-3 text-sm text-muted">
        {!navigator.serial ? 'Use Chrome or Edge on localhost to connect the Arduino.'
          : fresh ? `${latest.envelope === null ? 'Activation signal' : `${latest.envelope.toFixed(2)} ADC`} · sample age ${Math.round(age)} ms`
            : message || (busy ? 'Waiting for Arduino data. Check the baud rate if this persists.' : 'Connect your Arduino to see muscle activity.')}
      </p>
      <div className="flex flex-wrap gap-2">
        <select aria-label="EMG baud rate" disabled={busy} value={baud}
          onChange={event => setBaud(Number(event.target.value))}
          className="bg-bg border border-line rounded px-2 py-1.5 text-sm">
          <option value={9600}>9600 baud</option>
          <option value={115200}>115200 baud</option>
        </select>
        <Button type="button" variant={busy ? 'soft' : 'solid'} disabled={!navigator.serial} onClick={busy ? () => {
          if (!session.current) return
          session.current.userDisconnected = true
          stop(session.current)
        } : connect} className="cursor-pointer">
          {busy ? 'Disconnect EMG' : 'Connect EMG'}
        </Button>
      </div>
    </Card>
  )
}
