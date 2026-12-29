import { CircleAlert, CircleCheck, Info } from 'lucide-react'

const TONES = {
  error: {
    style: 'bg-dark-error-container text-dark-on-error-container',
    Icon: CircleAlert,
    role: 'alert',
  },
  success: {
    style: 'bg-dark-secondary-container text-dark-on-secondary-container',
    Icon: CircleCheck,
    role: 'status',
  },
  info: {
    style: 'bg-dark-surface-container-low text-dark-on-surface-variant',
    Icon: Info,
    role: 'status',
  },
}

export default function Alert({ tone = 'info', children }) {
  const { style, Icon, role } = TONES[tone]
  return (
    <div role={role} className={`flex items-start gap-gutter-sm rounded p-3 text-body-sm ${style}`}>
      <Icon size={16} className="mt-0.5 shrink-0" aria-hidden="true" />
      <div>{children}</div>
    </div>
  )
}
