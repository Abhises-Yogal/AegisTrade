import { LogOut } from 'lucide-react'
import { NavLink, Outlet, useNavigate } from 'react-router-dom'

import { useAuth } from '../../lib/auth-context.js'
import BrandMark from '../BrandMark.jsx'
import Button from '../ui/Button.jsx'

// Pages are added here as they are built (Portfolio & Ledger, Watchlist, Orders & History).
const NAV_ITEMS = [{ to: '/', label: 'Trading Desk', end: true }]

const linkClass = ({ isActive }) =>
  [
    'rounded-full px-4 py-1.5 font-label text-label-md transition-colors',
    'duration-state-change ease-state-change',
    isActive
      ? 'bg-dark-surface-variant text-dark-on-surface'
      : 'text-dark-on-surface-variant hover:bg-dark-surface-container-low hover:text-dark-on-surface',
  ].join(' ')

function initials(user) {
  const source = (user?.full_name || user?.email || '?').trim()
  const words = source.split(/\s+/).filter(Boolean)
  const letters = words.length > 1 ? words[0][0] + words[1][0] : source.slice(0, 2)
  return letters.toUpperCase()
}

export default function AppLayout() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()

  async function handleSignOut() {
    await logout()
    navigate('/login', { replace: true })
  }

  return (
    <div className="min-h-screen bg-dark-surface">
      <header className="sticky top-0 z-30 border-b border-dark-outline-variant bg-dark-surface-container-lowest">
        <div className="mx-auto flex h-16 max-w-[1440px] items-center justify-between gap-gutter-lg px-page-margin">
          <div className="flex items-center gap-gutter-xl">
            <NavLink to="/" className="flex items-center gap-gutter-sm">
              <BrandMark size="md" />
              <span className="font-headline text-headline-sm tracking-tight text-dark-on-surface">
                AegisTrade
              </span>
            </NavLink>
            <nav aria-label="Primary" className="hidden items-center gap-gutter-xs md:flex">
              {NAV_ITEMS.map((item) => (
                <NavLink key={item.to} to={item.to} end={item.end} className={linkClass}>
                  {item.label}
                </NavLink>
              ))}
            </nav>
          </div>
          <div className="flex items-center gap-gutter-md">
            <span
              title={user?.email}
              className="flex h-8 w-8 items-center justify-center rounded-full bg-dark-primary font-label text-label-sm text-dark-on-primary"
            >
              {initials(user)}
            </span>
            <Button variant="ghost" onClick={handleSignOut} className="!px-3 !py-1.5">
              <LogOut size={16} aria-hidden="true" />
              Sign out
            </Button>
          </div>
        </div>
      </header>
      <main className="mx-auto max-w-[1440px] p-page-margin">
        <Outlet />
      </main>
    </div>
  )
}
