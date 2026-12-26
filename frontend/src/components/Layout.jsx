import { LayoutDashboard, LogOut, MessageCircle, Settings, Shield } from 'lucide-react'
import { NavLink, Outlet } from 'react-router-dom'
import { useAuth } from '../lib/auth.jsx'
import { Logo } from './ui.jsx'

export default function Layout() {
  const { user, logout } = useAuth()
  const links = [
    ['/', 'Dashboard', LayoutDashboard],
    ['/chat', 'Chat', MessageCircle],
    ['/settings', 'Settings', Settings],
    ...(user.is_admin ? [['/admin', 'Admin', Shield]] : []),
  ]
  return (
    <div className="flex h-dvh flex-col">
      <header className="flex items-center justify-between gap-2 border-b border-line bg-card px-3 py-2 sm:px-5">
        <span className="hidden sm:block"><Logo /></span>
        <nav className="flex gap-1">
          {links.map(([to, label, Icon]) => (
            <NavLink
              key={to}
              to={to}
              end={to === '/'}
              className={({ isActive }) =>
                `flex items-center gap-2 rounded-lg px-3 py-2 text-sm font-medium ${
                  isActive ? 'bg-tint text-accent' : 'text-soft hover:text-ink'
                }`
              }
            >
              <Icon size={17} aria-hidden />
              <span className="max-sm:sr-only">{label}</span>
            </NavLink>
          ))}
        </nav>
        <button className="icon-btn" onClick={logout} aria-label="Log out" title="Log out">
          <LogOut size={18} />
        </button>
      </header>
      <main className="min-h-0 flex-1"><Outlet /></main>
    </div>
  )
}
