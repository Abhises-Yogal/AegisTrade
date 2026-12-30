import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { api, ApiError, clearTokens, describeError, getTokens, setSessionLostHandler } from './api.js'

const reply = (status, body = null) =>
  new Response(body === null ? null : JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })

const TOKENS_1 = { access_token: 'access-1', refresh_token: 'refresh-1', token_type: 'bearer' }
const TOKENS_2 = { access_token: 'access-2', refresh_token: 'refresh-2', token_type: 'bearer' }

let fetchMock

beforeEach(() => {
  clearTokens()
  setSessionLostHandler(null)
  fetchMock = vi.fn()
  vi.stubGlobal('fetch', fetchMock)
})

afterEach(() => {
  vi.unstubAllGlobals()
  localStorage.clear()
  sessionStorage.clear()
})

async function signIn() {
  fetchMock.mockResolvedValueOnce(reply(200, TOKENS_1))
  await api.login('alice@example.com', 'a-long-password-1')
  fetchMock.mockReset()
}

describe('login', () => {
  it('posts credentials as JSON and keeps the tokens in memory', async () => {
    fetchMock.mockResolvedValueOnce(reply(200, TOKENS_1))
    await api.login('alice@example.com', 'a-long-password-1')

    const [url, init] = fetchMock.mock.calls[0]
    expect(url).toBe('/api/auth/login')
    expect(init.method).toBe('POST')
    expect(init.headers['Content-Type']).toBe('application/json')
    expect(JSON.parse(init.body)).toEqual({ email: 'alice@example.com', password: 'a-long-password-1' })
    expect(getTokens()).toEqual({ access: 'access-1', refresh: 'refresh-1' })
  })

  it('never writes tokens to browser storage', async () => {
    fetchMock.mockResolvedValueOnce(reply(200, TOKENS_1))
    await api.login('alice@example.com', 'a-long-password-1')
    expect(localStorage.length).toBe(0)
    expect(sessionStorage.length).toBe(0)
  })

  it('rejects with the status code on bad credentials', async () => {
    fetchMock.mockResolvedValueOnce(reply(401, { detail: 'Invalid credentials' }))
    await expect(api.login('a@example.com', 'x')).rejects.toMatchObject({ status: 401 })
    expect(getTokens().access).toBeNull()
  })
})

describe('authenticated requests', () => {
  it('send the access token as a bearer header', async () => {
    await signIn()
    fetchMock.mockResolvedValueOnce(reply(200, { email: 'alice@example.com' }))
    await api.me()
    expect(fetchMock.mock.calls[0][1].headers.Authorization).toBe('Bearer access-1')
  })

  it('refresh once on 401 and retry with the new token', async () => {
    await signIn()
    fetchMock
      .mockResolvedValueOnce(reply(401, { detail: 'Not authenticated' }))
      .mockResolvedValueOnce(reply(200, TOKENS_2))
      .mockResolvedValueOnce(reply(200, { email: 'alice@example.com' }))

    await expect(api.me()).resolves.toEqual({ email: 'alice@example.com' })

    const [, refreshInit] = fetchMock.mock.calls[1]
    expect(JSON.parse(refreshInit.body)).toEqual({ refresh_token: 'refresh-1' })
    expect(fetchMock.mock.calls[2][1].headers.Authorization).toBe('Bearer access-2')
    expect(getTokens()).toEqual({ access: 'access-2', refresh: 'refresh-2' })
  })

  it('share a single refresh between parallel requests', async () => {
    await signIn()
    let refreshCalls = 0
    fetchMock.mockImplementation(async (url, init) => {
      if (url === '/api/auth/refresh') {
        refreshCalls += 1
        return reply(200, TOKENS_2)
      }
      return init.headers.Authorization === 'Bearer access-1'
        ? reply(401, { detail: 'Not authenticated' })
        : reply(200, { ok: true })
    })

    await Promise.all([api.me(), api.me(), api.me()])
    expect(refreshCalls).toBe(1) // a second use of the same refresh token would revoke the login
  })

  it('end the session when the refresh token is rejected', async () => {
    await signIn()
    const lost = vi.fn()
    setSessionLostHandler(lost)
    fetchMock
      .mockResolvedValueOnce(reply(401, { detail: 'Not authenticated' }))
      .mockResolvedValueOnce(reply(401, { detail: 'Invalid refresh token' }))

    await expect(api.me()).rejects.toMatchObject({ status: 401 })
    expect(getTokens()).toEqual({ access: null, refresh: null })
    expect(lost).toHaveBeenCalledTimes(1)
  })

  it('keep the session when the refresh fails only because the network is down', async () => {
    await signIn()
    const lost = vi.fn()
    setSessionLostHandler(lost)
    fetchMock
      .mockResolvedValueOnce(reply(401, { detail: 'Not authenticated' }))
      .mockRejectedValueOnce(new TypeError('Failed to fetch'))

    await expect(api.me()).rejects.toMatchObject({ status: 0 })
    expect(getTokens().refresh).toBe('refresh-1')
    expect(lost).not.toHaveBeenCalled()
  })

  it('do not try to refresh when there is no session', async () => {
    fetchMock.mockResolvedValueOnce(reply(401, { detail: 'Not authenticated' }))
    await expect(api.me()).rejects.toMatchObject({ status: 401 })
    expect(fetchMock).toHaveBeenCalledTimes(1)
  })
})

describe('logout', () => {
  it('revokes the session on the server and clears memory', async () => {
    await signIn()
    fetchMock.mockResolvedValueOnce(reply(204))
    await api.logout()
    const [url, init] = fetchMock.mock.calls[0]
    expect(url).toBe('/api/auth/logout')
    expect(JSON.parse(init.body)).toEqual({ refresh_token: 'refresh-1' })
    expect(getTokens()).toEqual({ access: null, refresh: null })
  })

  it('still clears memory when the server cannot be reached', async () => {
    await signIn()
    fetchMock.mockRejectedValueOnce(new TypeError('Failed to fetch'))
    await expect(api.logout()).resolves.toBeUndefined()
    expect(getTokens().access).toBeNull()
  })
})

describe('error handling', () => {
  it('reports an unreachable server as status 0', async () => {
    fetchMock.mockRejectedValueOnce(new TypeError('Failed to fetch'))
    await expect(api.register({})).rejects.toMatchObject({ name: 'ApiError', status: 0 })
  })

  it('copes with a non-JSON error body', async () => {
    fetchMock.mockResolvedValueOnce(new Response('Bad gateway', { status: 502 }))
    await expect(api.register({})).rejects.toMatchObject({ status: 502 })
  })

  it('describeError gives safe, friendly messages', () => {
    expect(describeError(new ApiError(0, 'x'))).toMatch(/cannot reach/i)
    expect(describeError(new ApiError(422, 'x'))).toMatch(/check the details/i)
    expect(describeError(new ApiError(429, 'x'))).toMatch(/too many/i)
    expect(describeError(new ApiError(503, 'x'))).toMatch(/server had a problem/i)
    expect(describeError(new ApiError(401, 'x'), { 401: 'Invalid email or password.' })).toBe(
      'Invalid email or password.',
    )
    expect(describeError(new Error('boom'))).toMatch(/something went wrong/i)
  })
})
