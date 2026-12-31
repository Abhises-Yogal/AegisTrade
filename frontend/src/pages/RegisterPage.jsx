import { useState } from 'react'
import { Link, Navigate, useNavigate } from 'react-router-dom'

import AuthLayout from '../components/layout/AuthLayout.jsx'
import Alert from '../components/ui/Alert.jsx'
import Badge from '../components/ui/Badge.jsx'
import Button from '../components/ui/Button.jsx'
import Card from '../components/ui/Card.jsx'
import Input from '../components/ui/Input.jsx'
import { api, describeError } from '../lib/api.js'
import { useAuth } from '../lib/auth-context.js'

const MIN_PASSWORD_LENGTH = 12 // keep in sync with the backend schema
const MAX_PASSWORD_LENGTH = 128

function validate({ fullName, email, password }) {
  const errors = {}
  if (!fullName.trim()) errors.fullName = 'Enter your full name.'
  else if (fullName.trim().length > 100) errors.fullName = 'Use at most 100 characters.'
  if (!/^\S+@\S+\.\S+$/.test(email.trim())) errors.email = 'Enter a valid email address.'
  if (password.length < MIN_PASSWORD_LENGTH) {
    errors.password = `Use at least ${MIN_PASSWORD_LENGTH} characters.`
  } else if (password.length > MAX_PASSWORD_LENGTH) {
    errors.password = `Use at most ${MAX_PASSWORD_LENGTH} characters.`
  }
  return errors
}

export default function RegisterPage() {
  const { isAuthenticated } = useAuth()
  const navigate = useNavigate()
  const [values, setValues] = useState({ fullName: '', email: '', password: '' })
  const [errors, setErrors] = useState({})
  const [formError, setFormError] = useState('')
  const [submitting, setSubmitting] = useState(false)

  if (isAuthenticated) return <Navigate to="/" replace />

  const update = (field) => (event) => setValues({ ...values, [field]: event.target.value })

  async function handleSubmit(event) {
    event.preventDefault()
    if (submitting) return
    const found = validate(values)
    setErrors(found)
    setFormError('')
    if (Object.keys(found).length > 0) return

    setSubmitting(true)
    try {
      await api.register({
        full_name: values.fullName.trim(),
        email: values.email.trim(),
        password: values.password,
      })
      // The server answers identically whether or not the email was already taken (so accounts
      // cannot be enumerated), and this message is deliberately just as non-committal.
      navigate('/login', {
        replace: true,
        state: {
          notice: 'Registration received. If this email was not already in use, your account is ready: sign in to continue.',
        },
      })
    } catch (failure) {
      setFormError(describeError(failure))
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <AuthLayout
      title="Create your AegisTrade account"
      subtitle="Your name and email are encrypted before they are stored."
      width="max-w-lg"
      footer={
        <>
          Already registered?{' '}
          <Link to="/login" className="font-label text-dark-on-primary-container hover:underline">
            Sign in
          </Link>
        </>
      }
    >
      <Card title="Account details" aside={<Badge>NPR 1,500,000 paper credit</Badge>}>
        <form onSubmit={handleSubmit} noValidate className="flex flex-col gap-gutter-md">
          {formError && <Alert tone="error">{formError}</Alert>}
          <Input
            label="Full name"
            name="full_name"
            autoComplete="name"
            value={values.fullName}
            onChange={update('fullName')}
            error={errors.fullName}
          />
          <Input
            label="Email address"
            name="email"
            type="email"
            autoComplete="email"
            value={values.email}
            onChange={update('email')}
            error={errors.email}
          />
          <Input
            label="Password"
            name="password"
            type="password"
            autoComplete="new-password"
            value={values.password}
            onChange={update('password')}
            error={errors.password}
            hint={`At least ${MIN_PASSWORD_LENGTH} characters. Stored as an Argon2id hash, never in plain text.`}
          />
          <Button type="submit" fullWidth loading={submitting}>
            Create account
          </Button>
        </form>
      </Card>
    </AuthLayout>
  )
}
