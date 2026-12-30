const TONES = {
  neutral: 'bg-dark-surface-variant text-dark-on-surface-variant',
  success: 'bg-dark-secondary-container text-dark-on-secondary-container',
  danger: 'bg-dark-error-container text-dark-on-error-container',
}

export default function Badge({ tone = 'neutral', children }) {
  return (
    <span
      className={`inline-flex items-center rounded-full px-2.5 py-0.5 font-label text-label-sm ${TONES[tone]}`}
    >
      {children}
    </span>
  )
}
