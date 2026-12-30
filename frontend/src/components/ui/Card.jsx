export default function Card({ title, aside, children, className = '' }) {
  return (
    <article
      className={`flex flex-col gap-gutter-md rounded border border-dark-outline-variant bg-dark-surface-container-lowest p-gutter-lg ${className}`}
    >
      {(title || aside) && (
        <div className="flex items-center justify-between border-b border-dark-outline-variant pb-3">
          <h2 className="font-label text-label-md text-dark-on-surface">{title}</h2>
          {aside}
        </div>
      )}
      {children}
    </article>
  )
}
