import { ShieldCheck } from 'lucide-react'

const SIZES = {
  md: { box: 'h-8 w-8', icon: 20 },
  lg: { box: 'h-11 w-11', icon: 24 },
}

export default function BrandMark({ size = 'lg' }) {
  const { box, icon } = SIZES[size]
  return (
    <span
      className={`flex items-center justify-center rounded bg-dark-primary text-dark-on-primary ${box}`}
    >
      <ShieldCheck size={icon} aria-hidden="true" />
    </span>
  )
}
