import { useState } from 'react'
import { Alert, Field, Logo } from '../components/ui.jsx'
import { api } from '../lib/api.js'
import { useAuth } from '../lib/auth.jsx'

export default function AuthPage() {
  const { signIn } = useAuth()
  const [registering, setRegistering] = useState(false)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const submit = async (e) => {
    e.preventDefault()
    const body = Object.fromEntries(new FormData(e.target))
    setBusy(true)
    setError('')
    try {
      signIn(await api(`/auth/${registering ? 'register' : 'login'}`, { method: 'POST', body }))
    } catch (err) {
      setError(err.message)
      setBusy(false)
    }
  }

  return (
    <div className="grid min-h-full place-items-center p-4">
      <div className="w-full max-w-sm">
        <Logo />
        <h1 className="mt-8 text-2xl font-semibold">
          {registering ? 'Create your account' : 'Welcome back'}
        </h1>
        <p className="mt-1 text-soft">Talk with AI naturally, by voice or text.</p>
        <form onSubmit={submit} className="mt-6 space-y-4">
          <Alert>{error}</Alert>
          {registering && (
            <Field label="Name">
              <input className="field" name="name" required maxLength={100} autoComplete="name" />
            </Field>
          )}
          <Field label="Email">
            <input className="field" name="email" type="email" required autoComplete="email" />
          </Field>
          <Field label="Password" hint={registering && 'At least 8 characters'}>
            <input
              className="field" name="password" type="password" required
              minLength={registering ? 8 : undefined}
              autoComplete={registering ? 'new-password' : 'current-password'}
            />
          </Field>
          <button className="btn-primary w-full" disabled={busy}>
            {registering ? 'Create account' : 'Log in'}
          </button>
        </form>
        <p className="mt-4 text-sm text-soft">
          {registering ? 'Already have an account?' : 'New to VoiceFlow?'}{' '}
          <button
            className="font-medium text-accent underline"
            onClick={() => { setRegistering(!registering); setError('') }}
          >
            {registering ? 'Log in' : 'Create an account'}
          </button>
        </p>
      </div>
    </div>
  )
}
