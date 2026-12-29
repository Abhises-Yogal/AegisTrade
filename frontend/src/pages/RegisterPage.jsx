import { Link } from 'react-router-dom'

import AuthLayout from '../components/layout/AuthLayout.jsx'
import Badge from '../components/ui/Badge.jsx'
import Button from '../components/ui/Button.jsx'
import Card from '../components/ui/Card.jsx'
import Input from '../components/ui/Input.jsx'

export default function RegisterPage() {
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
        {/* Behaviour is wired on Friday. */}
        <form onSubmit={(event) => event.preventDefault()} className="flex flex-col gap-gutter-md">
          <Input label="Full name" name="full_name" autoComplete="name" required />
          <Input label="Email address" name="email" type="email" autoComplete="email" required />
          <Input
            label="Password"
            name="password"
            type="password"
            autoComplete="new-password"
            hint="At least 12 characters. Stored as an Argon2id hash, never in plain text."
            required
          />
          <Button type="submit" fullWidth>
            Create account
          </Button>
        </form>
      </Card>
    </AuthLayout>
  )
}
