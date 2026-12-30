// Thin fetch wrapper around the FastAPI backend.
//
// Tokens live in memory only. They are never written to localStorage or sessionStorage, where
// any injected script could read them. The price: a page reload signs the user out. Week 7 moves
// the refresh token into an httpOnly cookie, which makes reloads seamless without that exposure.

const BASE = '/api' // proxied to FastAPI by Vite (dev) and Nginx (production)

export class ApiError extends Error {
  constructor(status, message) {
    super(message)
    this.name = 'ApiError'
    this.status = status // 0 = the server could not be reached
  }
}

let tokens = { access: null, refresh: null }
let onSessionLost = () => {}
let refreshInFlight = null

export const getTokens = () => ({ ...tokens })
export const clearTokens = () => {
  tokens = { access: null, refresh: null }
}
const storeTokens = (data) => {
  tokens = { access: data.access_token, refresh: data.refresh_token }
}
export const setSessionLostHandler = (handler) => {
  onSessionLost = handler ?? (() => {})
}

async function send(path, { method = 'GET', body, token } = {}) {
  const headers = {}
  if (body !== undefined) headers['Content-Type'] = 'application/json'
  if (token) headers.Authorization = `Bearer ${token}`

  let response
  try {
    response = await fetch(`${BASE}${path}`, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
    })
  } catch {
    throw new ApiError(0, 'network error')
  }

  if (response.status === 204) return null
  let data = null
  try {
    data = await response.json()
  } catch {
    // empty or non-JSON body: fall through with data = null
  }
  if (!response.ok) {
    throw new ApiError(response.status, typeof data?.detail === 'string' ? data.detail : 'request failed')
  }
  return data
}

// One refresh at a time: parallel 401s must not each burn the single-use refresh token,
// because the server treats a replayed token as theft and revokes the whole login.
function refreshTokens() {
  if (!tokens.refresh) return Promise.reject(new ApiError(401, 'no session'))
  refreshInFlight ??= send('/auth/refresh', { method: 'POST', body: { refresh_token: tokens.refresh } })
    .then((data) => {
      storeTokens(data)
    })
    .finally(() => {
      refreshInFlight = null
    })
  return refreshInFlight
}

async function authed(path, options = {}) {
  try {
    return await send(path, { ...options, token: tokens.access })
  } catch (error) {
    if (!(error instanceof ApiError) || error.status !== 401 || !tokens.refresh) throw error
  }

  try {
    await refreshTokens()
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) {
      clearTokens() // the session is genuinely over (a network blip must not log the user out)
      onSessionLost()
    }
    throw error
  }
  return send(path, { ...options, token: tokens.access })
}

export const api = {
  register: (payload) => send('/auth/register', { method: 'POST', body: payload }),

  async login(email, password) {
    const data = await send('/auth/login', { method: 'POST', body: { email, password } })
    storeTokens(data)
    return data
  },

  async logout() {
    const refreshToken = tokens.refresh
    clearTokens()
    if (refreshToken) {
      try {
        await send('/auth/logout', { method: 'POST', body: { refresh_token: refreshToken } })
      } catch {
        // already signed out locally; the server-side session expires on its own
      }
    }
  },

  me: () => authed('/auth/me'),
}

const DEFAULT_MESSAGES = {
  0: 'Cannot reach the server. Check your connection and try again.',
  422: 'Please check the details you entered.',
  429: 'Too many attempts. Please wait a moment and try again.',
}

/** Turn an error into a message that is safe to show. `overrides` maps a status to custom text. */
export function describeError(error, overrides = {}) {
  if (!(error instanceof ApiError)) return 'Something went wrong. Please try again.'
  const messages = { ...DEFAULT_MESSAGES, ...overrides }
  if (messages[error.status]) return messages[error.status]
  if (error.status >= 500) return 'The server had a problem. Please try again shortly.'
  return 'Something went wrong. Please try again.'
}
