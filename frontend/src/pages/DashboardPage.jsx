import Badge from '../components/ui/Badge.jsx'
import Card from '../components/ui/Card.jsx'
import { useAuth } from '../lib/auth-context.js'

export default function DashboardPage() {
  const { user } = useAuth()
  return (
    <div className="flex flex-col gap-gutter-lg">
      <h1 className="font-headline text-headline-lg text-dark-on-surface">Trading Desk</h1>

      <Card title="Your session" aside={<Badge tone="success">Signed in</Badge>}>
        <dl className="grid grid-cols-1 gap-gutter-md sm:grid-cols-3">
          <div>
            <dt className="text-body-sm text-dark-on-surface-variant">Name</dt>
            <dd className="font-label text-label-lg text-dark-on-surface">{user.full_name}</dd>
          </div>
          <div>
            <dt className="text-body-sm text-dark-on-surface-variant">Email</dt>
            <dd className="font-label text-label-lg text-dark-on-surface">{user.email}</dd>
          </div>
          <div>
            <dt className="text-body-sm text-dark-on-surface-variant">Role</dt>
            <dd className="font-label text-label-lg capitalize text-dark-on-surface">{user.role}</dd>
          </div>
        </dl>
      </Card>

      <Card title="Coming soon">
        <p className="text-body-md text-dark-on-surface-variant">
          Market data, order execution and your portfolio arrive in Weeks 4 and 5.
        </p>
      </Card>
    </div>
  )
}
