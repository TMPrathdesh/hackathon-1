const inr0 = new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 0 })
const num0 = new Intl.NumberFormat('en-IN', { maximumFractionDigits: 0 })
const num1 = new Intl.NumberFormat('en-IN', { maximumFractionDigits: 1 })

/** ₹1,38,000 (Indian digit grouping, no decimals). */
export function rupees(value: number | null | undefined): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return '–'
  return inr0.format(Math.round(value))
}

/** ₹3.5 lakh / ₹1.2 crore for large sums in prose. */
export function rupeesShort(value: number | null | undefined): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return '–'
  const abs = Math.abs(value)
  const sign = value < 0 ? '−' : ''
  if (abs >= 1e7) return `${sign}₹${num1.format(abs / 1e7)} crore`
  if (abs >= 1e5) return `${sign}₹${num1.format(abs / 1e5)} lakh`
  return `${sign}${rupees(abs)}`
}

export function units(value: number | null | undefined, digits = 0): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return '–'
  return digits ? num1.format(value) : num0.format(Math.round(value))
}

export function kw(value: number): string {
  return `${Number.isInteger(value) ? value : value.toFixed(1)} kW`
}

/** "2 years 3 months" from a fractional year count. */
export function years(value: number | null | undefined): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return 'not within 25 years'
  if (value <= 0) return 'immediately'
  const whole = Math.floor(value)
  const months = Math.round((value - whole) * 12)
  const y = months === 12 ? whole + 1 : whole
  const m = months === 12 ? 0 : months
  const parts: string[] = []
  if (y > 0) parts.push(`${y} year${y === 1 ? '' : 's'}`)
  if (m > 0) parts.push(`${m} month${m === 1 ? '' : 's'}`)
  return parts.join(' ') || 'under a month'
}

export function pct(value: number | null | undefined, digits = 0): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return '–'
  return `${value.toFixed(digits)}%`
}

export function titleCase(text: string): string {
  return text.replace(/\b\w/g, (c) => c.toUpperCase())
}

export function longDate(iso: string): string {
  const d = new Date(`${iso}T00:00:00`)
  if (Number.isNaN(d.getTime())) return iso
  return d.toLocaleDateString('en-IN', { day: 'numeric', month: 'long', year: 'numeric' })
}

export function daysUntil(iso: string, now = new Date()): number {
  const target = new Date(`${iso}T23:59:59`)
  return Math.max(0, Math.ceil((target.getTime() - now.getTime()) / 86400000))
}
