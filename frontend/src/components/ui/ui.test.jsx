import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import Alert from './Alert.jsx'
import Button from './Button.jsx'
import Input from './Input.jsx'

describe('Button', () => {
  it('is a plain button unless told otherwise', () => {
    render(<Button>Go</Button>)
    expect(screen.getByRole('button', { name: 'Go' })).toHaveAttribute('type', 'button')
  })

  it('is disabled and marked busy while loading', () => {
    render(<Button loading>Go</Button>)
    const button = screen.getByRole('button', { name: 'Go' })
    expect(button).toBeDisabled()
    expect(button).toHaveAttribute('aria-busy', 'true')
  })
})

describe('Input', () => {
  it('connects the label to the field', () => {
    render(<Input label="Email address" />)
    expect(screen.getByLabelText('Email address')).toBeInTheDocument()
  })

  it('announces errors and marks the field invalid', () => {
    render(<Input label="Password" error="Too short" hint="Use 12 characters" />)
    const field = screen.getByLabelText('Password')
    expect(field).toHaveAttribute('aria-invalid', 'true')
    expect(field).toHaveAccessibleDescription('Too short')
    expect(screen.queryByText('Use 12 characters')).not.toBeInTheDocument()
  })

  it('describes the field with its hint when there is no error', () => {
    render(<Input label="Password" hint="Use 12 characters" />)
    expect(screen.getByLabelText('Password')).toHaveAccessibleDescription('Use 12 characters')
  })
})

describe('Alert', () => {
  it('uses role=alert for errors so screen readers announce them', () => {
    render(<Alert tone="error">Nope</Alert>)
    expect(screen.getByRole('alert')).toHaveTextContent('Nope')
  })

  it('uses role=status for non-errors', () => {
    render(<Alert tone="success">Done</Alert>)
    expect(screen.getByRole('status')).toHaveTextContent('Done')
  })
})
