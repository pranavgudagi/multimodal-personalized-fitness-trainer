import React from 'react'
import { Link } from 'react-router-dom'

const tools = [
  ['/record','Workout studio','View the camera and EMG together during your set.','M3 6h12v12H3z M15 10l6-3v10l-6-3'],
  ['/workout','Workout log','Enter your session or try a sample workout.','M5 4h14v16H5z M8 9h8 M8 14h6'],
  ['/dashboard','Nutrition report','Review meal suggestions and hydration targets.','M4 13h16a8 8 0 01-16 0z M8 9V6 M12 9V4 M16 9V6'],
  ['/history','Session history','Revisit workouts saved in this browser.','M4 10a8 8 0 118 10 M4 5v5h5 M12 7v6l4 2'],
  ['/profile','Fitness profile','Set your goal and dietary preferences.','M8 7a4 4 0 108 0a4 4 0 10-8 0 M4 21a8 8 0 0116 0'],
  ['/settings','Settings','Check the backend connection and manage local data.','M3 7h7m4 0h7 M3 17h11m4 0h3 M10 4v6 M15 14v6'],
]

export default function Landing() {
  return <div className="launcher mx-auto max-w-7xl px-5 sm:px-8">
    <section className="launch-hero">
      <div>
        <h1>Multimodal Personalized Fitness Trainer with <em>RealTime</em> Posture Correction and Nutrition Feedback</h1>
        <p className="my-5 max-w-xl text-muted">See your curl form and muscle activity as you train. Finish your session to get meal suggestions for recovery.</p>
        <Link to="/record" className="launch-action trainer-primary inline-flex px-6 py-3">Start exercising →</Link>
        <p className="mt-4 text-xs text-muted">Powered by MediaPipe and ONNX Runtime</p>
      </div>
      <figure className="curl-figure trainer-surface">
        <figcaption className="flex justify-between gap-3 text-sm font-semibold">Curl mechanics <span className="text-muted font-normal">Illustration</span></figcaption>
        <svg viewBox="0 0 300 164" aria-label="Arm diagram showing a curl from extension to contraction" role="img">
          <path d="M100 22 L102 94 L157 146" fill="none" stroke="currentColor" opacity=".3" strokeDasharray="4 5" strokeWidth="5"/>
          <path d="M100 22 L102 94 L166 47" fill="none" stroke="currentColor" strokeWidth="8" strokeLinecap="round"/>
          <path d="M153 135 Q200 102 172 64" fill="none" stroke="currentColor" strokeDasharray="3 4"/>
          {[[100,22],[102,94],[166,47]].map(([x,y])=><circle key={x} cx={x} cy={y} r="7" fill="rgb(var(--trainer-panel))" stroke="currentColor" strokeWidth="3"/>)}
        </svg>
        <div className="flex justify-between border-t border-line pt-3 text-xs text-muted"><span>Extension</span><span>Contraction</span></div>
      </figure>
    </section>
    <section className="border-t border-line py-8" aria-labelledby="tools-heading"><h2 id="tools-heading" className="mb-5 text-2xl font-semibold">Training tools</h2>
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">{tools.map(([to,title,description,path])=>
        <Link key={to} to={to} className="tool-tile trainer-surface trainer-lift p-5" onPointerMove={event=>{
          const box = event.currentTarget.getBoundingClientRect()
          event.currentTarget.style.setProperty('--spot-x', (event.clientX-box.left)+'px')
          event.currentTarget.style.setProperty('--spot-y', (event.clientY-box.top)+'px')
        }}>
          <div className="mb-4 flex items-center justify-between text-primary"><svg className="rounded-lg bg-amber-dim p-2" width="36" height="36" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" aria-hidden="true"><path d={path}/></svg><span aria-hidden="true">↗</span></div>
          <h3 className="font-semibold">{title}</h3><p className="mt-1 text-sm text-muted">{description}</p>
        </Link>)}</div>
    </section>
    <div className="sticky bottom-0 z-10 border-t border-line bg-panel/95 py-2 sm:hidden"><Link className="trainer-primary block py-3 text-center text-sm" to="/record">Start exercising →</Link></div>
  </div>
}
