import { Link } from 'react-router-dom'

import AuthLayout from '../components/layout/AuthLayout.jsx'
import Button from '../components/ui/Button.jsx'
import Card from '../components/ui/Card.jsx'
import Input from '../components/ui/Input.jsx'

export default function LoginPage() {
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
        {/* Behaviour is wired on Friday. */}
        <form onSubmit={(event) => event.preventDefault()} className="flex flex-col gap-gutter-md">
          <Input label="Email address" name="email" type="email" autoComplete="username" required />
          <Input
            label="Password"
            name="password"
            type="password"
            autoComplete="current-password"
            required
          />
          <Button type="submit" fullWidth>
            Sign in
          </Button>
        </form>
      </Card>
    </AuthLayout>
  )
}
