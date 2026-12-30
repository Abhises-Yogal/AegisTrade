import { useCallback, useEffect, useMemo, useState } from 'react'

import { api, setSessionLostHandler } from './api.js'
import { AuthContext } from './auth-context.js'

export default function AuthProvider({ children }) {
  const [user, setUser] = useState(null)

  useEffect(() => {
    // The API client calls this when a refresh fails for good (expired or revoked session).
    setSessionLostHandler(() => setUser(null))
    return () => setSessionLostHandler(null)
  }, [])

  const login = useCallback(async (email, password) => {
    await api.login(email, password)
    try {
      const profile = await api.me()
      setUser(profile)
      return profile
    } catch (error) {
      await api.logout() // never keep tokens for a session we could not complete
      throw error
    }
  }, [])

  const logout = useCallback(async () => {
    await api.logout()
    setUser(null)
  }, [])

  const value = useMemo(
    () => ({ user, isAuthenticated: user !== null, login, logout }),
    [user, login, logout],
  )
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
