import Card from '../components/ui/Card.jsx'

export default function DashboardPage() {
  return (
    <div className="flex flex-col gap-gutter-lg">
      <h1 className="font-headline text-headline-lg text-dark-on-surface">Trading Desk</h1>
      <Card title="Coming soon">
        <p className="text-body-md text-dark-on-surface-variant">
          Market data, order execution and your portfolio arrive in Weeks 4 and 5.
        </p>
      </Card>
    </div>
  )
}
