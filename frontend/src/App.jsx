import { lazy, Suspense } from 'react'
import { Navigate, Route, Routes } from 'react-router-dom'
import Layout from './components/Layout.jsx'
import { useAuth } from './lib/auth.jsx'
import AuthPage from './pages/AuthPage.jsx'
import Dashboard from './pages/Dashboard.jsx'
import Settings from './pages/Settings.jsx'

const Chat = lazy(() => import('./pages/Chat.jsx'))
const Admin = lazy(() => import('./pages/Admin.jsx'))

const Loading = () => <div className="grid h-full place-items-center text-soft">Loading…</div>

export default function App() {
  const { user, loading, error, retry } = useAuth()
  if (loading) return <Loading />
  if (error) {
    return (
      <div className="grid h-full place-content-center justify-items-center gap-3">
        <p>{error}</p>
        <button className="btn" onClick={retry}>Try again</button>
      </div>
    )
  }
  if (!user) return <AuthPage />
  return (
    <Suspense fallback={<Loading />}>
      <Routes>
        <Route element={<Layout />}>
          <Route index element={<Dashboard />} />
          <Route path="chat/:id?" element={<Chat />} />
          <Route path="settings" element={<Settings />} />
          {user.is_admin && <Route path="admin" element={<Admin />} />}
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </Suspense>
  )
}
