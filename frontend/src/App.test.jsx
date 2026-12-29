import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import App from './App.jsx'

describe('App shell', () => {
  it('renders the brand heading', () => {
    render(<App />)
    expect(screen.getByRole('heading', { name: 'AegisTrade' })).toBeInTheDocument()
  })
})
