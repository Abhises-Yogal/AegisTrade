import { useId } from 'react'

export default function Input({ label, error, hint, action, id, className = '', ...props }) {
  const generatedId = useId()
  const inputId = id ?? generatedId
  const errorId = `${inputId}-error`
  const hintId = `${inputId}-hint`
  const showHint = Boolean(hint) && !error
  const describedBy = error ? errorId : showHint ? hintId : undefined

  return (
    <div className="flex flex-col gap-1.5">
      <div className="flex items-center justify-between">
        <label htmlFor={inputId} className="font-label text-label-md text-dark-on-surface">
          {label}
        </label>
        {action}
      </div>
      <input
        id={inputId}
        aria-invalid={error ? 'true' : undefined}
        aria-describedby={describedBy}
        className={[
          'w-full rounded border bg-dark-surface-container-lowest px-3.5 py-2.5',
          'font-body text-body-md text-dark-on-surface placeholder:text-dark-outline',
          'focus:outline-none focus:ring-2',
          error
            ? 'border-dark-error focus:border-dark-error focus:ring-dark-error/20'
            : 'border-dark-outline-variant focus:border-dark-primary focus:ring-dark-primary/20',
          className,
        ].join(' ')}
        {...props}
      />
      {showHint && (
        <p id={hintId} className="text-body-sm text-dark-on-surface-variant">
          {hint}
        </p>
      )}
      {error && (
        <p id={errorId} className="text-body-sm text-dark-error">
          {error}
        </p>
      )}
    </div>
  )
}
