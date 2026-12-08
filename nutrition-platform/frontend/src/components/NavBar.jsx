import React, { useState } from 'react'
import { Link, NavLink, useLocation } from 'react-router-dom'
import { Button } from '@radix-ui/themes'

const links = [
  { to: '/', label: 'Home', end: true },
  { to: '/profile', label: 'Profile' },
  { to: '/record', label: 'Workout studio' },
  { to: '/dashboard', label: 'Nutrition' },
  { to: '/workout', label: 'Log workout' },
  { to: '/history', label: 'History' },
  { to: '/settings', label: 'Settings' },
]

export default function NavBar({ mode, onToggleTheme }) {
  const [menuOpen, setMenuOpen] = useState(false)
  const { pathname } = useLocation()
  const current = links.find(link => link.to === pathname)
  return (
    <><header className="border-b border-line sticky top-0 bg-panel/90 backdrop-blur z-50">
      <div className="max-w-7xl mx-auto px-4 sm:px-8 py-3 grid grid-cols-[1fr_auto] items-center gap-x-4 gap-y-2 xl:grid-cols-[auto_1fr_auto]">
        <Link to="/" className="w-fit font-semibold xl:hidden">Home</Link>
        <nav id="trainer-nav" aria-label="Main navigation" className={`${menuOpen ? 'flex' : 'hidden'} col-span-2 row-start-2 flex-col gap-1 text-sm xl:col-span-1 xl:row-start-1 xl:flex xl:flex-row xl:justify-center`}>
          {links.map(l => (
            <NavLink
              key={l.to}
              to={l.to}
              end={l.end}
              onClick={() => setMenuOpen(false)}
              className={({ isActive }) =>
                `rounded-lg px-3 py-2 font-medium transition-colors ${isActive ? 'bg-amber-dim text-amber' : 'text-muted hover:bg-panel2 hover:text-ink'}`
              }
            >
              {l.label}
            </NavLink>
          ))}
        </nav>
        <div className="col-start-2 row-start-1 flex items-center gap-2 xl:col-start-3">
          <Button type="button" variant="soft" onClick={onToggleTheme}>{mode === 'dark' ? 'Light mode' : 'Dark mode'}</Button>
          <Link to="/record" className="trainer-primary hidden whitespace-nowrap px-3 py-2 text-sm xl:inline-flex">Start exercising →</Link>
          <button type="button" aria-controls="trainer-nav" aria-expanded={menuOpen} onClick={() => setMenuOpen(value => !value)} className="trainer-secondary px-3 py-1.5 text-sm xl:hidden">{menuOpen ? 'Close' : 'Menu'}</button>
        </div>
      </div>
    </header>
    {pathname !== '/' && current && <nav aria-label="Breadcrumb" className="mx-auto w-full max-w-7xl px-4 pt-4 text-xs text-muted sm:px-8"><Link to="/" className="hover:underline">Home</Link><span aria-hidden="true"> / </span><span aria-current="page">{current.label}</span></nav>}
    </>
  )
}
