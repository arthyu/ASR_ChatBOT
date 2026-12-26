import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import { api, getToken, setToken } from './api.js'

const AuthContext = createContext(null)
export const useAuth = () => useContext(AuthContext)

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(Boolean(getToken()))
  const [error, setError] = useState('')

  const logout = useCallback(() => {
    setToken(null)
    setUser(null)
  }, [])

  const load = useCallback(() => {
    if (!getToken()) return
    setLoading(true)
    setError('')
    api('/me')
      .then(setUser)
      .catch((e) => getToken() && setError(e.message))
      .finally(() => setLoading(false))
  }, [])

  useEffect(() => {
    window.addEventListener('voiceflow:logout', logout)
    load()
    return () => window.removeEventListener('voiceflow:logout', logout)
  }, [load, logout])

  const signIn = ({ access_token, user }) => {
    setToken(access_token)
    setError('')
    setUser(user)
  }

  return (
    <AuthContext.Provider value={{ user, setUser, loading, error, retry: load, signIn, logout }}>
      {children}
    </AuthContext.Provider>
  )
}
