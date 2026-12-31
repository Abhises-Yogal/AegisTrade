import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useEffect } from 'react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import App from './App.jsx'
import { clearTokens, getTokens } from './lib/api.js'
import AuthProvider from './lib/AuthProvider.jsx'
import { useAuth } from './lib/auth-context.js'
import { mockBackend, reply, signedInBackend, TOKENS } from './test/fakeApi.js'

function renderAt(path) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <AuthProvider>
        <App />
      </AuthProvider>
    </MemoryRouter>,
  )
}

async function fillAndSubmitLogin(user, email = 'aarav@example.com', password = 'a-long-password-1') {
  await user.type(screen.getByLabelText('Email address'), email)
  await user.type(screen.getByLabelText('Password'), password)
  await user.click(screen.getByRole('button', { name: 'Sign in' }))
}

beforeEach(() => clearTokens())
afterEach(() => vi.unstubAllGlobals())

describe('route protection', () => {
  it('sends signed-out visitors to the sign-in page', () => {
    renderAt('/')
    expect(screen.getByRole('heading', { name: 'Sign in to AegisTrade' })).toBeInTheDocument()
  })
})

describe('signing in', () => {
  it('logs in, loads the profile and shows the trading desk', async () => {
    const user = userEvent.setup()
    const backend = signedInBackend()
    renderAt('/login')
    await fillAndSubmitLogin(user)

    expect(await screen.findByRole('heading', { name: 'Trading Desk' })).toBeInTheDocument()
    expect(screen.getByText('Aarav Rai')).toBeInTheDocument()
    expect(screen.getByText('aarav@example.com')).toBeInTheDocument()

    const [url, init] = backend.mock.calls[0]
    expect(url).toBe('/api/auth/login')
    expect(JSON.parse(init.body)).toEqual({ email: 'aarav@example.com', password: 'a-long-password-1' })
    expect(backend.mock.calls[1][1].headers.Authorization).toBe('Bearer access-1')
  })

  it('shows a generic error and empties the password on bad credentials', async () => {
    const user = userEvent.setup()
    mockBackend({ 'POST /api/auth/login': () => reply(401, { detail: 'Invalid credentials' }) })
    renderAt('/login')
    await fillAndSubmitLogin(user, 'aarav@example.com', 'wrong-password-1')

    expect(await screen.findByRole('alert')).toHaveTextContent('Invalid email or password.')
    expect(screen.getByLabelText('Password')).toHaveValue('')
    expect(screen.getByLabelText('Email address')).toHaveValue('aarav@example.com')
    expect(getTokens().access).toBeNull()
  })

  it('does not call the server when a field is empty', async () => {
    const user = userEvent.setup()
    const backend = mockBackend({})
    renderAt('/login')
    await user.click(screen.getByRole('button', { name: 'Sign in' }))
    expect(screen.getByRole('alert')).toHaveTextContent('Enter your email address and password.')
    expect(backend).not.toHaveBeenCalled()
  })

  it('blocks double submission while the request is in flight', async () => {
    const user = userEvent.setup()
    let release
    const backend = signedInBackend({
      'POST /api/auth/login': () => new Promise((resolve) => (release = () => resolve(reply(200, TOKENS)))),
    })
    renderAt('/login')
    await fillAndSubmitLogin(user)

    const button = screen.getByRole('button', { name: 'Sign in' })
    expect(button).toBeDisabled()
    expect(button).toHaveAttribute('aria-busy', 'true')
    await user.click(button)
    expect(backend.mock.calls.filter(([url]) => url === '/api/auth/login')).toHaveLength(1)

    release()
    expect(await screen.findByRole('heading', { name: 'Trading Desk' })).toBeInTheDocument()
  })

  it('reports an unreachable server', async () => {
    const user = userEvent.setup()
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Failed to fetch')))
    renderAt('/login')
    await fillAndSubmitLogin(user)
    expect(await screen.findByRole('alert')).toHaveTextContent(/cannot reach the server/i)
  })

  it('drops tokens if the profile cannot be loaded after login', async () => {
    const user = userEvent.setup()
    mockBackend({
      'POST /api/auth/login': () => reply(200, TOKENS),
      'GET /api/auth/me': () => reply(500, { detail: 'boom' }),
      'POST /api/auth/logout': () => reply(204),
    })
    renderAt('/login')
    await fillAndSubmitLogin(user)
    expect(await screen.findByRole('alert')).toHaveTextContent(/server had a problem/i)
    expect(getTokens().refresh).toBeNull()
  })
})

describe('signing out', () => {
  it('revokes the session and returns to the sign-in page', async () => {
    const user = userEvent.setup()
    const backend = signedInBackend()
    renderAt('/login')
    await fillAndSubmitLogin(user)
    await screen.findByRole('heading', { name: 'Trading Desk' })

    await user.click(screen.getByRole('button', { name: 'Sign out' }))

    expect(await screen.findByRole('heading', { name: 'Sign in to AegisTrade' })).toBeInTheDocument()
    const logout = backend.mock.calls.find(([url]) => url === '/api/auth/logout')
    expect(JSON.parse(logout[1].body)).toEqual({ refresh_token: 'refresh-1' })
    expect(getTokens().refresh).toBeNull()
  })
})

describe('registration', () => {
  async function fillRegistration(user, overrides = {}) {
    const values = { name: 'Aarav Rai', email: 'aarav@example.com', password: 'a-long-password-1', ...overrides }
    await user.type(screen.getByLabelText('Full name'), values.name)
    await user.type(screen.getByLabelText('Email address'), values.email)
    await user.type(screen.getByLabelText('Password'), values.password)
    await user.click(screen.getByRole('button', { name: 'Create account' }))
  }

  it('validates in the browser before contacting the server', async () => {
    const user = userEvent.setup()
    const backend = mockBackend({})
    renderAt('/register')
    await fillRegistration(user, { name: ' ', email: 'nope', password: 'short' })

    expect(screen.getByText('Enter your full name.')).toBeInTheDocument()
    expect(screen.getByText('Enter a valid email address.')).toBeInTheDocument()
    expect(screen.getByLabelText('Password')).toHaveAccessibleDescription('Use at least 12 characters.')
    expect(backend).not.toHaveBeenCalled()
  })

  it('submits the details and continues to sign-in with a non-committal notice', async () => {
    const user = userEvent.setup()
    const backend = mockBackend({
      'POST /api/auth/register': () => reply(201, { detail: 'If the email is valid, the account has been created.' }),
    })
    renderAt('/register')
    await fillRegistration(user, { name: '  Aarav Rai  ' })

    expect(await screen.findByRole('heading', { name: 'Sign in to AegisTrade' })).toBeInTheDocument()
    expect(screen.getByRole('status')).toHaveTextContent(/registration received/i)
    expect(JSON.parse(backend.mock.calls[0][1].body)).toEqual({
      full_name: 'Aarav Rai',
      email: 'aarav@example.com',
      password: 'a-long-password-1',
    })
  })

  it('shows a safe message when the server rejects the input', async () => {
    const user = userEvent.setup()
    mockBackend({ 'POST /api/auth/register': () => reply(422, { detail: [{ msg: 'internal detail' }] }) })
    renderAt('/register')
    await fillRegistration(user)
    const alert = await screen.findByRole('alert')
    expect(alert).toHaveTextContent('Please check the details you entered.')
    expect(alert).not.toHaveTextContent('internal detail')
  })
})

describe('already signed in', () => {
  // Signs in through the real provider before the app mounts, like a returning session.
  function SignedIn({ children }) {
    const { login, isAuthenticated } = useAuth()
    useEffect(() => {
      login('aarav@example.com', 'a-long-password-1')
    }, [login])
    return isAuthenticated ? children : null
  }

  it.each(['/login', '/register'])('redirects %s to the trading desk', async (path) => {
    signedInBackend()
    render(
      <MemoryRouter initialEntries={[path]}>
        <AuthProvider>
          <SignedIn>
            <App />
          </SignedIn>
        </AuthProvider>
      </MemoryRouter>,
    )
    expect(await screen.findByRole('heading', { name: 'Trading Desk' })).toBeInTheDocument()
    expect(screen.queryByLabelText('Email address')).not.toBeInTheDocument()
  })
})
