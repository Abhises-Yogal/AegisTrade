import { vi } from 'vitest'

export const reply = (status, body = null) =>
  new Response(body === null ? null : JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })

export const PROFILE = {
  id: '11111111-1111-1111-1111-111111111111',
  email: 'aarav@example.com',
  full_name: 'Aarav Rai',
  role: 'user',
}
export const TOKENS = { access_token: 'access-1', refresh_token: 'refresh-1', token_type: 'bearer' }

/** Install a fake fetch. `routes` maps "METHOD /path" to a handler returning a Response. */
export function mockBackend(routes) {
  const fake = vi.fn(async (url, init = {}) => {
    const key = `${init.method ?? 'GET'} ${url}`
    const handler = routes[key]
    if (!handler) throw new Error(`Unexpected request: ${key}`)
    return handler(init)
  })
  vi.stubGlobal('fetch', fake)
  return fake
}

export const signedInBackend = (extra = {}) =>
  mockBackend({
    'POST /api/auth/login': () => reply(200, TOKENS),
    'GET /api/auth/me': () => reply(200, PROFILE),
    'POST /api/auth/logout': () => reply(204),
    ...extra,
  })
