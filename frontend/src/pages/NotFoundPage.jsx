import { Link } from 'react-router-dom'

import AuthLayout from '../components/layout/AuthLayout.jsx'

export default function NotFoundPage() {
  return (
    <AuthLayout
      title="Page not found"
      subtitle="The page you are looking for does not exist."
      footer={
        <Link to="/" className="font-label text-dark-on-primary-container hover:underline">
          Back to the trading desk
        </Link>
      }
    />
  )
}
