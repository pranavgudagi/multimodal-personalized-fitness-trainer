import React, { useCallback, useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useSession } from '../state/SessionContext.jsx'
import EmgPanel from '../components/EmgPanel.jsx'
import { Badge, Card } from '@radix-ui/themes'
import './RecordWorkout.css'

/* ────────────────────────────────────────────────────────────────
   RecordWorkout
   -------------
   Live bicep-curl form trainer, browser edition. Talks to the
   Python vision_service on ws://localhost:8001/ws, which runs the
   MediaPipe + ONNX pipeline. Silent-not-counted rule: wrong reps
   flash a red alert but do NOT increment the visible counter.
   On "Complete Workout" the vision service forwards the session
   summary to the nutrition backend and we route to /dashboard,
   where the LLM diet plan renders on the existing page.
   ──────────────────────────────────────────────────────────────── */

const VISION_WS_URL =
  import.meta.env.VITE_VISION_WS_URL || 'ws://localhost:8001/ws'
const CAPTURE_FPS = 20                            // higher fps -> tighter skeleton tracking, faster rep detection
const CAPTURE_INTERVAL_MS = Math.round(1000 / CAPTURE_FPS)
const JPEG_QUALITY = 0.82                         // 0..1, high enough to keep elbow landmarks sharp
const CAPTURE_WIDTH = 480                         // smaller than display -> faster JPEG encode + MediaPipe
const CAPTURE_HEIGHT = 360
const BACKPRESSURE_BYTES = 250_000                // don't queue new frames if this many bytes are pending on the WS

/* MediaPipe pose landmark edges we draw (upper body-heavy, since we
   only care about arms + torso here). */
const POSE_EDGES = [
  [11, 12],                       // shoulders
  [11, 13], [13, 15],             // left arm
  [12, 14], [14, 16],             // right arm
  [11, 23], [12, 24], [23, 24],   // torso
  [23, 25], [25, 27],             // left leg
  [24, 26], [26, 28],             // right leg
]

/* Landmarks we highlight with a dot (the ones that matter for curls). */
const POSE_KEY_POINTS = [11, 12, 13, 14, 15, 16, 23, 24]

export default function RecordWorkout() {
  const { profile, setWorkout } = useSession()
  const nav = useNavigate()

  const videoRef = useRef(null)
  const videoFrameTime = useRef(null)
  const [videoActive, setVideoActive] = useState(false)
  const overlayRef = useRef(null)
  const captureCanvasRef = useRef(null)      // hidden, used to encode frames
  const wsRef = useRef(null)
  const streamRef = useRef(null)
  const captureTimerRef = useRef(null)
  const lastFrameRef = useRef(null)          // most recent frame payload from server
  const alertTimerRef = useRef(null)

  const [phase, setPhase] = useState('idle') // idle | connecting | ready | recording | completing | done | error
  const [errorMsg, setErrorMsg] = useState(null)
  const [repCount, setRepCount] = useState(0)
  const [attempts, setAttempts] = useState(0)
  const [avgAng, setAvgAng] = useState(null)
  const [phaseLabel, setPhaseLabel] = useState('WAITING')
  const [alert, setAlert] = useState(null)   // { issues: [...], expiresAt }
  const [lastRep, setLastRep] = useState(null) // { verdict, issues, diag, counted }

  useEffect(() => {
    const video = videoRef.current
    let callback
    let previousTime = -1
    function onFrame(now) {
      videoFrameTime.current = now
      callback = video.requestVideoFrameCallback(onFrame)
    }
    if (video.requestVideoFrameCallback) callback = video.requestVideoFrameCallback(onFrame)
    const timer = setInterval(() => {
      const now = performance.now()
      if (!video.requestVideoFrameCallback && video.readyState >= 2 && video.currentTime !== previousTime) {
        previousTime = video.currentTime
        videoFrameTime.current = now
      }
      setVideoActive(videoFrameTime.current !== null && now - videoFrameTime.current < 500)
    }, 100)
    return () => {
      clearInterval(timer)
      if (callback !== undefined) video.cancelVideoFrameCallback(callback)
      videoFrameTime.current = null
    }
  }, [])

  // Camera picker: PC may have multiple video devices (built-in webcam,
  // phone-as-webcam virtual camera, external cams). Remember the user's
  // last choice so the demo is one click away next time.
  const [cameras, setCameras] = useState([])
  const [cameraId, setCameraId] = useState(() => {
    try { return localStorage.getItem('trainer_camera_id') || '' } catch { return '' }
  })

  /* --------------------- lifecycle: webcam --------------------- */
  useEffect(() => {
    let cancelled = false

    async function bootstrap() {
      try {
        setPhase('connecting')
        // Open the preferred camera (or default if none saved).
        await openStream(cameraId, cancelled)
        if (cancelled) return
        // Now that permission is granted, enumerate to get labeled device list.
        const devices = await navigator.mediaDevices.enumerateDevices()
        const vids = devices.filter(d => d.kind === 'videoinput')
        if (!cancelled) setCameras(vids)
        // If we had no saved camera, remember whatever the browser gave us.
        if (!cameraId && streamRef.current) {
          const active = streamRef.current.getVideoTracks()[0]
          const activeId = active?.getSettings()?.deviceId
          if (activeId) {
            setCameraId(activeId)
            try { localStorage.setItem('trainer_camera_id', activeId) } catch {}
          }
        }
        openWebSocket()
      } catch (err) {
        setErrorMsg(
          err?.name === 'NotAllowedError'
            ? 'Camera permission was denied. Click the camera icon in the address bar and allow it, then reload.'
            : `Could not open the webcam: ${err?.message || err}`,
        )
        setPhase('error')
      }
    }

    bootstrap()
    return () => {
      cancelled = true
      cleanup()
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  // openStream: (re)start the video capture on a specific deviceId.
  async function openStream(deviceId, cancelledCheck) {
    // Close previous stream first so we release the old camera.
    if (streamRef.current) {
      streamRef.current.getTracks().forEach(t => t.stop())
      streamRef.current = null
    }
    const constraints = {
      audio: false,
      video: deviceId
        ? { deviceId: { exact: deviceId }, width: CAPTURE_WIDTH, height: CAPTURE_HEIGHT }
        : { facingMode: 'user', width: CAPTURE_WIDTH, height: CAPTURE_HEIGHT },
    }
    const stream = await navigator.mediaDevices.getUserMedia(constraints)
    if (cancelledCheck) {
      stream.getTracks().forEach(t => t.stop())
      return
    }
    streamRef.current = stream
    if (videoRef.current) {
      videoRef.current.srcObject = stream
      await videoRef.current.play().catch(() => {})
    }
  }

  const switchCamera = async (id) => {
    if (!id || id === cameraId) return
    try {
      setErrorMsg(null)
      setCameraId(id)
      try { localStorage.setItem('trainer_camera_id', id) } catch {}
      await openStream(id, false)
    } catch (err) {
      setErrorMsg(`Could not switch to that camera: ${err?.message || err}`)
    }
  }

  /* --------------------- lifecycle: cleanup --------------------- */
  const cleanup = useCallback(() => {
    if (captureTimerRef.current) {
      clearInterval(captureTimerRef.current)
      captureTimerRef.current = null
    }
    if (alertTimerRef.current) {
      clearTimeout(alertTimerRef.current)
      alertTimerRef.current = null
    }
    if (wsRef.current) {
      try { wsRef.current.close() } catch (_) {}
      wsRef.current = null
    }
    if (streamRef.current) {
      streamRef.current.getTracks().forEach(t => t.stop())
      streamRef.current = null
    }
  }, [])

  /* --------------------- WebSocket -------------------- */
  const openWebSocket = useCallback(() => {
    const ws = new WebSocket(VISION_WS_URL)
    wsRef.current = ws

    ws.onopen = () => {
      setPhase('ready')
      setErrorMsg(null)
    }
    ws.onerror = () => {
      setErrorMsg("Can't reach the vision service on ws://localhost:8001. Is it running?")
      setPhase('error')
    }
    ws.onclose = () => {
      if (captureTimerRef.current) {
        clearInterval(captureTimerRef.current)
        captureTimerRef.current = null
      }
    }
    ws.onmessage = (ev) => {
      let msg
      try { msg = JSON.parse(ev.data) } catch { return }
      handleServerMessage(msg)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const handleServerMessage = (msg) => {
    if (msg.type === 'started') {
      setPhase('recording')
      startCaptureLoop()
      return
    }
    if (msg.type === 'frame') {
      lastFrameRef.current = msg
      setRepCount(msg.rep_count)
      setAttempts(msg.attempts)
      setAvgAng(msg.avg_ang)
      setPhaseLabel(msg.phase)
      drawOverlay(msg.landmarks_2d)
      return
    }
    if (msg.type === 'rep') {
      setLastRep({
        verdict: msg.verdict, issues: msg.issues,
        diag: msg.diag, counted: msg.counted,
      })
      if (!msg.counted && msg.issues && msg.issues.length > 0) {
        // Flash the alert for 2s (silent-not-counted).
        const expiresAt = Date.now() + 2000
        setAlert({ issues: msg.issues, expiresAt })
        if (alertTimerRef.current) clearTimeout(alertTimerRef.current)
        alertTimerRef.current = setTimeout(() => setAlert(null), 2000)
      }
      return
    }
    if (msg.type === 'session_complete') {
      setPhase('done')
      setWorkout(msg.workout)
      // Small delay so the "done" badge is briefly visible, then route.
      setTimeout(() => nav('/dashboard'), 700)
      return
    }
    if (msg.type === 'error') {
      setErrorMsg(msg.message)
      setPhase('error')
      return
    }
  }

  /* --------------------- Frame capture loop --------------------- */
  const startCaptureLoop = useCallback(() => {
    if (captureTimerRef.current) return
    const canvas = captureCanvasRef.current
    const video = videoRef.current
    if (!canvas || !video) return
    canvas.width = CAPTURE_WIDTH
    canvas.height = CAPTURE_HEIGHT
    const ctx = canvas.getContext('2d')

    captureTimerRef.current = setInterval(() => {
      const ws = wsRef.current
      if (!ws || ws.readyState !== WebSocket.OPEN) return
      if (video.readyState < 2) return
      // Backpressure: if bytes are still queued, the server can't keep up.
      // Skip this frame rather than let latency grow unboundedly.
      if (ws.bufferedAmount > BACKPRESSURE_BYTES) return
      ctx.drawImage(video, 0, 0, CAPTURE_WIDTH, CAPTURE_HEIGHT)
      canvas.toBlob((blob) => {
        if (!blob) return
        blob.arrayBuffer().then((buf) => {
          if (ws.readyState === WebSocket.OPEN && ws.bufferedAmount <= BACKPRESSURE_BYTES) {
            ws.send(buf)
          }
        })
      }, 'image/jpeg', JPEG_QUALITY)
    }, CAPTURE_INTERVAL_MS)
  }, [])

  /* --------------------- Skeleton overlay --------------------- */
  const drawOverlay = (landmarks) => {
    const canvas = overlayRef.current
    if (!canvas) return
    const video = videoRef.current
    const dispW = video?.clientWidth || CAPTURE_WIDTH
    const dispH = video?.clientHeight || CAPTURE_HEIGHT
    if (canvas.width !== dispW) canvas.width = dispW
    if (canvas.height !== dispH) canvas.height = dispH

    const ctx = canvas.getContext('2d')
    ctx.clearRect(0, 0, canvas.width, canvas.height)
    if (!landmarks) return

    // Landmark x/y are normalized 0..1 in the frame the server processed.
    // Server flips frames horizontally before MediaPipe (to match training
    // convention), so landmarks are already in flipped-space coordinates,
    // which lines up directly with the mirrored (`scaleX(-1)`) video preview.
    // No additional mirror on the client -- doing so would double-mirror.
    const px = (lm) => lm[0] * canvas.width
    const py = (lm) => lm[1] * canvas.height
    const vis = (i) => (landmarks[i]?.[2] ?? 0) > 0.35

    // Edges
    ctx.lineWidth = 3
    ctx.strokeStyle = 'rgba(232, 163, 61, 0.9)'  // amber
    ctx.lineJoin = 'round'
    for (const [a, b] of POSE_EDGES) {
      if (!vis(a) || !vis(b)) continue
      ctx.beginPath()
      ctx.moveTo(px(landmarks[a]), py(landmarks[a]))
      ctx.lineTo(px(landmarks[b]), py(landmarks[b]))
      ctx.stroke()
    }
    // Keypoints
    ctx.fillStyle = 'rgba(159, 190, 255, 0.95)'
    for (const idx of POSE_KEY_POINTS) {
      if (!vis(idx)) continue
      ctx.beginPath()
      ctx.arc(px(landmarks[idx]), py(landmarks[idx]), 5, 0, Math.PI * 2)
      ctx.fill()
    }
  }

  /* --------------------- Actions --------------------- */
  const startRecording = () => {
    const ws = wsRef.current
    if (!ws || ws.readyState !== WebSocket.OPEN) {
      setErrorMsg('Vision service is not connected.')
      return
    }
    setRepCount(0); setAttempts(0); setAlert(null); setLastRep(null)
    ws.send(JSON.stringify({
      type: 'start',
      user_id: profile?.id || null,
      weight_kg: profile?.weight_kg || 70,
    }))
  }

  const completeRecording = () => {
    const ws = wsRef.current
    if (!ws || ws.readyState !== WebSocket.OPEN) return
    setPhase('completing')
    if (captureTimerRef.current) {
      clearInterval(captureTimerRef.current)
      captureTimerRef.current = null
    }
    ws.send(JSON.stringify({ type: 'complete' }))
  }

  /* --------------------- Render --------------------- */
  return (
    <div className="trainer-studio">
    <div className="mx-auto max-w-7xl px-3 py-3 sm:px-6 sm:py-4">
      <header className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-xl font-semibold tracking-tight sm:text-3xl">Bicep curl session</h1>
        </div>
        <Badge size="2" radius="full" color={phase === 'recording' ? 'blue' : phase === 'error' ? 'red' : 'gray'}>
          {({ idle: 'Connecting', connecting: 'Connecting', ready: 'Ready to record', recording: 'Recording', completing: 'Saving session', done: 'Session saved', error: 'Session unavailable' })[phase]}
        </Badge>
      </header>

      {errorMsg && (
        <div className="mb-5 border border-danger/40 bg-danger-dim text-danger px-4 py-3 rounded text-sm">
          {errorMsg}
        </div>
      )}

      <div className="grid items-start gap-3 md:grid-cols-[minmax(0,1.35fr)_minmax(0,1fr)]">
        {/* --- Left: video + overlay + sensor --- */}
        <Card size="2" className="studio-card min-w-0">
        <div className="mb-3 flex items-center justify-between gap-3">
          <h2 className="font-semibold">Camera preview</h2>
          <Badge radius="full" color={videoActive ? 'blue' : 'amber'}>{videoActive ? 'Active' : 'Not active'}</Badge>
        </div>
        <div className="studio-preview relative bg-black rounded overflow-hidden border border-line" style={{ aspectRatio: '4 / 3' }}>
          <video
            ref={videoRef}
            playsInline muted autoPlay
            className="absolute inset-0 w-full h-full object-cover"
            style={{ transform: 'scaleX(-1)' }}
          />
          <canvas
            ref={overlayRef}
            className="absolute inset-0 w-full h-full pointer-events-none"
          />
          {/* Rep counter overlay */}
          <div className="absolute top-3 left-3 bg-black/80 text-slate-100 px-4 py-2 rounded font-mono text-xs uppercase text-muted border border-line">
            <div className="text-[10px] tracking-wide">reps</div>
            <div className="font-display text-4xl text-primary leading-none mt-1">{repCount}</div>
            <div className="text-[10px] text-muted mt-1">
              attempts: <span className="text-ink">{attempts}</span>
            </div>
          </div>
          {/* Phase indicator + camera picker */}
          <div className="absolute top-3 right-3 flex flex-col items-end gap-2">
            <div className="bg-black/80 text-slate-100 px-3 py-2 rounded font-mono text-[11px] uppercase text-muted border border-line">
              <div>phase: <span className="text-amber">{phaseLabel}</span></div>
              {avgAng !== null && <div>elbow: <span className="text-ink">{avgAng}°</span></div>}
            </div>
            {cameras.length > 0 && (
              <select
                value={cameraId}
                onChange={(e) => switchCamera(e.target.value)}
                className="bg-black/80 text-slate-100 border border-line text-xs font-mono rounded px-2 py-1.5 max-w-[160px] sm:max-w-[220px] focus:border-amber"
                title="Switch camera"
              >
                {cameras.map((c, i) => (
                  <option key={c.deviceId || i} value={c.deviceId}>
                    {c.label || `Camera ${i + 1}`}
                  </option>
                ))}
              </select>
            )}
          </div>
          {/* Alert banner - shows for 2s on wrong-form reps */}
          {alert && (
            <div className="absolute bottom-0 left-0 right-0 bg-red-600/90 text-white px-5 py-4">
              <div className="font-mono text-[10px] uppercase tracking-wider opacity-80">Form issue — rep not counted</div>
              <div className="font-display text-lg mt-0.5">
                {alert.issues.join(' · ')}
              </div>
            </div>
          )}
          {/* State scrim (connecting / ready / done) */}
          {!videoActive && (
            <div className="absolute inset-0 bg-black/80 text-slate-100 flex items-center justify-center">
              <div className="text-center">
                {phase === 'idle' || phase === 'connecting' ? (
                  <div className="text-muted font-mono text-xs uppercase tracking-wider">
                    Opening camera + connecting to vision service…
                  </div>
                ) : (
                  <div className="text-red-300 font-mono text-xs uppercase tracking-wide">
                    Camera feed unavailable
                  </div>
                )}
              </div>
            </div>
          )}
          {phase === 'completing' && (
            <div className="absolute inset-x-0 bottom-0 bg-black/70 py-3 text-center font-mono text-xs uppercase tracking-wider text-amber">
              Finishing session · generating nutrition plan…
            </div>
          )}
          {phase === 'done' && (
            <div className="absolute inset-x-0 bottom-0 bg-primary text-[var(--trainer-on-accent)] py-3 text-center font-display text-sm">
              Session saved · redirecting to your nutrition report…
            </div>
          )}
        </div>
        </Card>
        <div className="grid min-w-0 gap-2">
          <EmgPanel frameTime={videoFrameTime} />
            {phase === 'recording' ? (
              <button
                onClick={completeRecording}
                className="w-full trainer-primary font-display text-sm py-3.5 rounded transition"
              >
                Complete workout →
              </button>
            ) : phase === 'ready' ? (
              <button
                onClick={startRecording}
                className="w-full trainer-primary font-display text-sm py-3.5 rounded transition"
              >
                Start session
              </button>
            ) : (
              <button
                disabled
                className="w-full bg-line text-muted font-display text-sm py-3.5 rounded cursor-not-allowed"
              >
                {phase === 'completing' ? 'Finishing…' : phase === 'done' ? 'Done' : 'Start session'}
              </button>
            )}
        </div>
        <div className="grid gap-5 md:col-span-2 lg:grid-cols-3">
          <Card size="3" className="studio-card">
            <div className="grid grid-cols-2 gap-3 text-center">
              <div className="border border-line rounded p-2">
                <div className="font-mono text-[10px] uppercase text-muted">good reps</div>
                <div className="font-display text-2xl text-primary mt-1">{repCount}</div>
              </div>
              <div className="border border-line rounded p-2">
                <div className="font-mono text-[10px] uppercase text-muted">attempts</div>
                <div className="font-display text-2xl text-ink mt-1">{attempts}</div>
              </div>
            </div>
          </Card>

          <Card size="3" className="studio-card">
            <div className="font-mono text-[11px] uppercase tracking-wide text-muted mb-3">Last rep</div>
            {lastRep ? (
              <>
                <div className={`font-display text-lg ${lastRep.counted ? 'text-primary' : 'text-red-400'}`}>
                  {lastRep.counted ? '✓ Counted' : '✗ Not counted'}
                </div>
                {lastRep.issues?.length > 0 && (
                  <ul className="mt-2 text-sm text-muted list-disc list-inside">
                    {lastRep.issues.map((iss, i) => <li key={i}>{iss}</li>)}
                  </ul>
                )}
                {lastRep.diag && (
                  <div className="mt-3 font-mono text-[10.5px] text-muted leading-relaxed">
                    <div>ae_err {lastRep.diag.ae_err} · shoulder {lastRep.diag.shoulder_ang}°</div>
                    <div>range {lastRep.diag.elbow_range}° · asym {lastRep.diag.asym}°</div>
                  </div>
                )}
              </>
            ) : (
              <div className="text-muted text-sm">Complete a rep to see feedback here.</div>
            )}
          </Card>

          <Card size="3" className="studio-card">
            <div className="font-mono text-[11px] uppercase tracking-wide text-muted mb-3">Setup tips</div>
            <ul className="text-sm text-muted space-y-2 leading-relaxed">
              <li>· Stand side-on so both elbows are visible.</li>
              <li>· Full torso in frame, from hip to head.</li>
              <li>· Even lighting — avoid strong backlight.</li>
              <li>· Do simultaneous curls (both arms together).</li>
            </ul>
          </Card>
        </div>
      </div>

      <canvas ref={captureCanvasRef} className="hidden" />
    </div>
    </div>
  )
}
