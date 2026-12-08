import React, { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api, ApiError } from '../api/client.js'
import { useSession } from '../state/SessionContext.jsx'
import { Card, ErrorBanner } from '../components/Ui.jsx'

export default function Profile() {
  const { profile, setProfile } = useSession()
  const nav = useNavigate()
  const [form, setForm] = useState(profile || {
    name: '', age: 24, weight_kg: 70, height_cm: 175,
    goal: 'maintenance', diet_type: 'omnivore', allergies: [], dislikes: [],
  })
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)

  const update = (k, v) => setForm(f => ({ ...f, [k]: v }))

  const submit = async (e) => {
    e.preventDefault()
    setLoading(true); setError(null)
    try {
      const created = await api.createProfile(form)
      setProfile(created)
      nav('/workout')
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Something went wrong saving your profile.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="max-w-2xl mx-auto px-6 py-14">
      <h1 className="font-display text-3xl mb-2">Your profile</h1>
      <p className="text-muted text-sm mb-8">Used by the rule-based personalization layer — BMI, goal and diet type all shape the recovery plan.</p>

      <ErrorBanner message={error} />

      <Card>
        <form onSubmit={submit} className="flex flex-col gap-5">
          <div className="grid grid-cols-2 gap-4">
            <Field label="Age">
              <input type="number" min={10} max={100} value={form.age} onChange={e => update('age', +e.target.value)} className="input" />
            </Field>
            <Field label="Weight (kg)">
              <input type="number" min={30} max={300} value={form.weight_kg} onChange={e => update('weight_kg', +e.target.value)} className="input" />
            </Field>
          </div>
          <div className="grid grid-cols-2 gap-4">
            <Field label="Height (cm)">
              <input type="number" min={100} max={230} value={form.height_cm} onChange={e => update('height_cm', +e.target.value)} className="input" />
            </Field>
            <Field label="Fitness goal">
              <select value={form.goal} onChange={e => update('goal', e.target.value)} className="input">
                <option value="muscle_gain">Muscle gain</option>
                <option value="fat_loss">Fat loss</option>
                <option value="maintenance">Maintenance</option>
                <option value="endurance">Endurance</option>
              </select>
            </Field>
          </div>
          <Field label="Diet type">
            <select value={form.diet_type} onChange={e => update('diet_type', e.target.value)} className="input">
              <option value="omnivore">No restriction</option>
              <option value="vegetarian">Vegetarian</option>
              <option value="vegan">Vegan</option>
              <option value="high_protein_veg">High-protein vegetarian</option>
            </select>
          </Field>
          <Field label="Dislikes (comma-separated, optional)">
            <input
              type="text"
              placeholder="e.g. mushrooms, tofu"
              value={(form.dislikes || []).join(', ')}
              onChange={e => update('dislikes', e.target.value.split(',').map(s => s.trim()).filter(Boolean))}
              className="input"
            />
          </Field>
          <button disabled={loading} className="mt-2 trainer-primary font-display text-sm py-3.5 rounded disabled:opacity-50 transition-colors">
            {loading ? 'Saving…' : 'Save & continue →'}
          </button>
        </form>
      </Card>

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
