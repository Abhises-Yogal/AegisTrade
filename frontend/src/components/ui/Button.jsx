import { Loader2 } from 'lucide-react'

const VARIANTS = {
  primary: 'bg-dark-primary text-dark-on-primary hover:bg-dark-primary-container',
  secondary:
    'border border-dark-outline-variant text-dark-on-surface hover:bg-dark-surface-container-low',
  ghost:
    'text-dark-on-surface-variant hover:bg-dark-surface-container-low hover:text-dark-on-surface',
}

export default function Button({
  variant = 'primary',
  loading = false,
  fullWidth = false,
  disabled = false,
  type = 'button',
  className = '',
  children,
  ...props
}) {
  return (
    <button
      type={type}
      disabled={disabled || loading}
      aria-busy={loading || undefined}
      className={[
        'inline-flex items-center justify-center gap-gutter-sm rounded-full px-5 py-2.5',
        'font-label text-label-lg transition-colors duration-state-change ease-state-change',
        'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-dark-primary',
        'disabled:cursor-not-allowed disabled:opacity-60',
        VARIANTS[variant],
        fullWidth ? 'w-full' : '',
        className,
      ].join(' ')}
      {...props}
    >
      {loading && <Loader2 size={16} className="animate-spin" aria-hidden="true" />}
      {children}
    </button>
  )
}
