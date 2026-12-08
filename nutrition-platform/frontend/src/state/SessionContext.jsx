import React, { createContext, useContext, useState } from 'react'

const SessionContext = createContext(null)

const STORAGE_KEY = 'trainer_session_v1'

function loadInitial() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY)
    return raw ? JSON.parse(raw) : { profile: null, workout: null, recommendation: null, history: [] }
  } catch {
    return { profile: null, workout: null, recommendation: null, history: [] }
  }
}

export function SessionProvider({ children }) {
  const [state, setState] = useState(loadInitial)

  const persist = (next) => {
    setState(next)
    try { localStorage.setItem(STORAGE_KEY, JSON.stringify(next)) } catch {}
  }

  const setProfile = (profile) => persist({ ...state, profile })
  const setWorkout = (workout) => persist({ ...state, workout, recommendation: null })
  const setRecommendation = (recommendation) => {
    const history = recommendation
      ? [{ workout: state.workout, recommendation, at: new Date().toISOString() }, ...state.history].slice(0, 20)
      : state.history
    persist({ ...state, recommendation, history })
  }
  const reset = () => persist({ profile: state.profile, workout: null, recommendation: null, history: state.history })

  return (
    <SessionContext.Provider value={{ ...state, setProfile, setWorkout, setRecommendation, reset }}>
      {children}
    </SessionContext.Provider>
  )
}

export const useSession = () => useContext(SessionContext)
