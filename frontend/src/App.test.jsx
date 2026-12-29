import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'

import App from './App.jsx'

function renderAt(path) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <App />
    </MemoryRouter>,
  )
}

describe('routing', () => {
  it('shows the sign-in page at /login', () => {
    renderAt('/login')
    expect(screen.getByRole('heading', { name: 'Sign in to AegisTrade' })).toBeInTheDocument()
    expect(screen.getByLabelText('Email address')).toBeInTheDocument()
    expect(screen.getByLabelText('Password')).toBeInTheDocument()
  })

  it('shows the registration page at /register', () => {
    renderAt('/register')
    expect(screen.getByRole('heading', { name: /create your aegistrade account/i })).toBeInTheDocument()
    expect(screen.getByLabelText('Full name')).toBeInTheDocument()
  })

  it('shows the app shell with navigation at /', () => {
    renderAt('/')
    expect(screen.getByRole('navigation', { name: 'Primary' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Trading Desk' })).toHaveAttribute('aria-current', 'page')
    expect(screen.getByRole('heading', { name: 'Trading Desk' })).toBeInTheDocument()
  })

  it('shows a not-found page for unknown routes', () => {
    renderAt('/nope')
    expect(screen.getByRole('heading', { name: 'Page not found' })).toBeInTheDocument()
  })

  it('links between sign-in and registration', async () => {
    const user = userEvent.setup()
    renderAt('/login')
    await user.click(screen.getByRole('link', { name: 'Create an account' }))
    expect(screen.getByLabelText('Full name')).toBeInTheDocument()
    await user.click(screen.getByRole('link', { name: 'Sign in' }))
    expect(screen.getByRole('heading', { name: 'Sign in to AegisTrade' })).toBeInTheDocument()
  })
})
