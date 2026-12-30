import BrandMark from '../BrandMark.jsx'

export default function AuthLayout({ title, subtitle, footer, width = 'max-w-md', children }) {
  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-dark-surface p-gutter-lg">
      <main className={`flex w-full flex-col gap-gutter-lg ${width}`}>
        <div className="flex flex-col items-center gap-gutter-sm text-center">
          <BrandMark size="lg" />
          <h1 className="font-headline text-headline-lg text-dark-on-surface">{title}</h1>
          <p className="text-body-md text-dark-on-surface-variant">{subtitle}</p>
        </div>
        {children}
        {footer && (
          <p className="text-center text-body-sm text-dark-on-surface-variant">{footer}</p>
        )}
      </main>
    </div>
  )
}
