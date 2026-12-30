import { useState } from 'react'
import { Link, Navigate, useLocation, useNavigate } from 'react-router-dom'

import AuthLayout from '../components/layout/AuthLayout.jsx'
import Alert from '../components/ui/Alert.jsx'
import Button from '../components/ui/Button.jsx'
import Card from '../components/ui/Card.jsx'
import Input from '../components/ui/Input.jsx'
import { describeError } from '../lib/api.js'
import { useAuth } from '../lib/auth-context.js'

export default function LoginPage() {
  const { login, isAuthenticated } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [submitting, setSubmitting] = useState(false)

  const destination = location.state?.from?.pathname ?? '/'
  const notice = location.state?.notice

  if (isAuthenticated) return <Navigate to={destination} replace />

  async function handleSubmit(event) {
    event.preventDefault()
    if (submitting) return
    if (!email.trim() || !password) {
      setError('Enter your email address and password.')
      return
    }
    setError('')
    setSubmitting(true)
    try {
      await login(email.trim(), password)
      navigate(destination, { replace: true })
    } catch (failure) {
      setError(describeError(failure, { 401: 'Invalid email or password.' }))
      setPassword('') // never leave a rejected password sitting in the field
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <AuthLayout
      title="Sign in to AegisTrade"
      subtitle="Protected by account lockout, rotating sessions and an audited login trail."
      footer={
        <>
          New trader?{' '}
          <Link to="/register" className="font-label text-dark-on-primary-container hover:underline">
            Create an account
          </Link>
        </>
      }
    >
      <Card title="Credentials">
        <form onSubmit={handleSubmit} noValidate className="flex flex-col gap-gutter-md">
          {notice && <Alert tone="success">{notice}</Alert>}
          {error && <Alert tone="error">{error}</Alert>}
          <Input
            label="Email address"
            name="email"
            type="email"
            autoComplete="username"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
          />
          <Input
            label="Password"
            name="password"
            type="password"
            autoComplete="current-password"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
          />
          <Button type="submit" fullWidth loading={submitting}>
            Sign in
          </Button>
        </form>
      </Card>
    </AuthLayout>
  )
}
