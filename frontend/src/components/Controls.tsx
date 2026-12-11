import { useId, type ReactNode } from 'react'

interface SegmentedProps<T extends string | number> {
  label: string
  hint?: ReactNode
  value: T
  options: Array<{ value: T; label: string }>
  onChange: (value: T) => void
  size?: 'md' | 'sm'
}

/** A row of mutually exclusive choices, built as a radio group for keyboard and screen readers. */
export function Segmented<T extends string | number>({
  label,
  hint,
  value,
  options,
  onChange,
  size = 'md',
}: SegmentedProps<T>) {
  const name = useId()
  return (
    <fieldset>
      <legend className="text-[0.95rem] font-[560]">{label}</legend>
      {hint && <p className="text-[0.85rem] text-ink-3">{hint}</p>}
      <div className="mt-2 flex flex-wrap gap-1.5">
        {options.map((opt) => {
          const checked = opt.value === value
          return (
            <label
              key={String(opt.value)}
              className={`cursor-pointer rounded-full border transition-colors has-[:focus-visible]:ring-4 has-[:focus-visible]:ring-sun has-[:focus-visible]:ring-offset-2 ${
                size === 'sm' ? 'px-3 py-1 text-[0.9rem]' : 'px-4 py-1.5'
              } ${checked ? 'border-ink bg-ink text-white' : 'border-rule-strong bg-white text-ink hover:border-ink'}`}
            >
              <input
                type="radio"
                name={name}
                className="sr-only"
                checked={checked}
                onChange={() => onChange(opt.value)}
              />
              {opt.label}
            </label>
          )
        })}
      </div>
    </fieldset>
  )
}

interface SelectFieldProps {
  label: string
  value: string
  options: Array<{ value: string; label: string }>
  onChange: (value: string) => void
  hint?: string
}

export function SelectField({ label, value, options, onChange, hint }: SelectFieldProps) {
  const id = useId()
  return (
    <div>
      <label htmlFor={id} className="text-[0.95rem] font-[560]">
        {label}
      </label>
      {hint && <p className="text-[0.85rem] text-ink-3">{hint}</p>}
      <select
        id={id}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="mt-2 w-full appearance-none rounded-[var(--radius-field)] border border-rule-strong bg-white bg-[length:14px] bg-[right_14px_center] bg-no-repeat px-4 py-2.5 pr-10 text-[1.02rem] hover:border-ink"
        style={{
          backgroundImage:
            "url(\"data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 12 8'%3E%3Cpath d='M1 1l5 5 5-5' fill='none' stroke='%2318264A' stroke-width='1.6'/%3E%3C/svg%3E\")",
        }}
      >
        {options.map((o) => (
          <option key={o.value} value={o.value}>
            {o.label}
          </option>
        ))}
      </select>
    </div>
  )
}

interface NumberFieldProps {
  label: ReactNode
  value: string
  onChange: (value: string) => void
  prefix?: string
  suffix?: string
  hint?: ReactNode
  error?: string | null
  placeholder?: string
  big?: boolean
}

export function NumberField({ label, value, onChange, prefix, suffix, hint, error, placeholder, big }: NumberFieldProps) {
  const id = useId()
  const hintId = `${id}-hint`
  return (
    <div>
      <label htmlFor={id} className="text-[0.95rem] font-[560]">
        {label}
      </label>
      {hint && (
        <p id={hintId} className="text-[0.85rem] text-ink-3">
          {hint}
        </p>
      )}
      <div
        className={`mt-2 flex items-baseline rounded-[var(--radius-field)] border bg-white px-4 focus-within:border-ink focus-within:outline focus-within:outline-3 focus-within:outline-sun ${
          error ? 'border-madder' : 'border-rule-strong hover:border-ink'
        } ${big ? 'py-2' : 'py-2.5'}`}
      >
        {prefix && <span className={`mr-1 text-ink-3 ${big ? 'text-2xl' : ''}`}>{prefix}</span>}
        <input
          id={id}
          inputMode="decimal"
          type="number"
          min={0}
          value={value}
          placeholder={placeholder}
          aria-invalid={Boolean(error)}
          aria-describedby={hint ? hintId : undefined}
          onChange={(e) => onChange(e.target.value)}
          className={`figure w-full min-w-0 bg-transparent outline-none placeholder:text-ink-3/60 ${big ? 'text-[2rem] leading-tight' : 'text-[1.02rem]'}`}
        />
        {suffix && <span className="ml-2 shrink-0 text-ink-3">{suffix}</span>}
      </div>
      {error && (
        <p role="alert" className="mt-1.5 text-[0.88rem] text-madder">
          {error}
        </p>
      )}
    </div>
  )
}
