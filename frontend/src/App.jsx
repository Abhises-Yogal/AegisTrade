import { ShieldCheck } from 'lucide-react'

export default function App() {
  return (
    <main className="flex min-h-screen flex-col items-center justify-center gap-gutter-md p-gutter-lg">
      <span className="flex h-11 w-11 items-center justify-center rounded bg-dark-primary text-dark-on-primary">
        <ShieldCheck size={24} aria-hidden="true" />
      </span>
      <h1 className="font-headline text-headline-lg text-dark-on-surface">AegisTrade</h1>
      <p className="text-body-md text-dark-on-surface-variant">
        Secure paper trading. Interface under construction.
      </p>
    </main>
  )
}
