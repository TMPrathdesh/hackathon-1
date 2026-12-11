import { rupees } from '../lib/format'

/** Kept apart from the chart library so the home page loads without it. */
export function BillBars({ before, after }: { before: number; after: number }) {
  const max = Math.max(before, after, 1)
  return (
    <div className="space-y-2" role="img" aria-label={`Monthly bill falls from ${rupees(before)} to ${rupees(after)}`}>
      {[
        { label: 'Now', value: before, cls: 'bg-madder' },
        { label: 'With solar', value: after, cls: 'bg-sea' },
      ].map((b) => (
        <div key={b.label} className="grid grid-cols-[5.5rem_1fr] items-center gap-3">
          <span className="text-[0.9rem] text-ink-2">{b.label}</span>
          <span className="flex items-center gap-2">
            <span className={`block h-3.5 rounded-full ${b.cls}`} style={{ width: `${Math.max(2, (100 * b.value) / max)}%` }} />
            <span className="figure shrink-0 text-[0.95rem]">{rupees(b.value)}</span>
          </span>
        </div>
      ))}
    </div>
  )
}
