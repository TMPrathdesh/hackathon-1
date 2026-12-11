import type { ReactNode } from 'react'
import { hrefFor } from '../lib/router'
import type { DataOrigin, Route } from '../types/solar'

/** Eight-spoke wheel mark, after the sun wheels of the Konark temple. */
export function WheelMark({ size = 34 }: { size?: number }) {
  const spokes = Array.from({ length: 8 }, (_, i) => (i * Math.PI) / 4)
  return (
    <svg width={size} height={size} viewBox="0 0 40 40" aria-hidden="true">
      <circle cx="20" cy="20" r="18.5" fill="var(--color-ink)" />
      <circle cx="20" cy="20" r="15" fill="none" stroke="var(--color-sun)" strokeWidth="1.6" />
      {spokes.map((a, i) => (
        <line
          key={a}
          x1={20 + Math.cos(a) * 5.5}
          y1={20 + Math.sin(a) * 5.5}
          x2={20 + Math.cos(a) * 15}
          y2={20 + Math.sin(a) * 15}
          stroke="var(--color-sun)"
          strokeWidth={i % 2 === 0 ? 2.4 : 1.2}
          strokeLinecap="round"
        />
      ))}
      <circle cx="20" cy="20" r="4.5" fill="var(--color-sun)" />
    </svg>
  )
}

const NAV: Array<{ route: Route; label: string; short: string }> = [
  { route: { name: 'home' }, label: 'Calculator', short: 'Calculator' },
  { route: { name: 'apply' }, label: 'Subsidy and how to apply', short: 'Subsidy' },
  { route: { name: 'discom' }, label: 'For DISCOMs', short: 'DISCOMs' },
  { route: { name: 'method' }, label: 'How we calculate', short: 'Method' },
]

export function Header({ current }: { current: Route['name'] }) {
  return (
    <header className="no-print border-b border-rule bg-white/90 backdrop-blur supports-[backdrop-filter]:bg-white/75 sticky top-0 z-30">
      <div className="mx-auto flex max-w-6xl flex-wrap items-center gap-x-8 gap-y-2 px-5 py-3">
        <a href="#/" className="flex items-center gap-3 rounded-lg" aria-label="SuryaSetu home">
          <WheelMark />
          <span className="flex flex-col leading-none">
            <span className="wide text-[1.15rem] font-[680] tracking-tight">SuryaSetu</span>
            <span className="mt-1 text-[0.78rem] text-ink-2" lang="or">
              ସୂର୍ଯ୍ୟସେତୁ
            </span>
          </span>
        </a>
        <nav
          aria-label="Main"
          className="-mx-2 flex w-full flex-nowrap items-center gap-1 overflow-x-auto text-[0.95rem] md:w-auto md:flex-1"
        >
          {NAV.map((item) => {
            const active =
              item.route.name === current || (item.route.name === 'home' && current === 'plan')
            return (
              <a
                key={item.label}
                href={hrefFor(item.route)}
                aria-current={active ? 'page' : undefined}
                className={`shrink-0 whitespace-nowrap rounded-full px-3 py-1.5 transition-colors ${
                  active ? 'bg-ink text-white' : 'text-ink-2 hover:bg-paper hover:text-ink'
                }`}
              >
                <span className="md:hidden">{item.short}</span>
                <span className="hidden md:inline">{item.label}</span>
              </a>
            )
          })}
        </nav>
      </div>
    </header>
  )
}

export function Footer() {
  return (
    <footer className="no-print mt-24 border-t border-rule bg-white">
      <div className="mx-auto grid max-w-6xl gap-8 px-5 py-10 text-[0.92rem] text-ink-2 md:grid-cols-3">
        <div className="flex items-start gap-3">
          <span className="shrink-0">
            <WheelMark size={28} />
          </span>
          <p>
            SuryaSetu is an independent planning tool built for the Odisha Energy Innovation Hackathon 2027.
            It is not an official OERC, MNRE or DISCOM service.
          </p>
        </div>
        <p>
          Figures follow the OERC FY 2026-27 retail tariff, the OERC net-metering order, PM Surya Ghar central
          assistance and the Odisha state top-up. Your DISCOM's sanction and vendor quote are final.
        </p>
        <p>
          We do not save what you type. Calculations run on the SuryaSetu server and are thrown away after the
          answer is sent back.
        </p>
      </div>
    </footer>
  )
}

export function OriginNote({ origin, children }: { origin: DataOrigin; children?: ReactNode }) {
  if (origin === 'live') return null
  return (
    <div role="status" className="no-print rounded-[var(--radius-field)] border border-sun bg-sun-soft px-4 py-3 text-[0.95rem] text-sun-deep">
      <strong className="font-[650]">Showing a saved sample.</strong>{' '}
      {children ??
        'The calculator service is not running, so these numbers are a stored example for a Bhubaneswar home, not your inputs. Start the backend to calculate live.'}
    </div>
  )
}

export function Notice({
  tone = 'info',
  title,
  children,
}: {
  tone?: 'info' | 'warn' | 'synthetic'
  title?: string
  children: ReactNode
}) {
  const styles = {
    info: 'border-rule bg-white text-ink-2',
    warn: 'border-madder/40 bg-madder-soft text-madder',
    synthetic: 'border-ink bg-ink text-white',
  }[tone]
  return (
    <div className={`rounded-[var(--radius-field)] border px-4 py-3 text-[0.95rem] ${styles}`}>
      {title && <p className="font-[650]">{title}</p>}
      <div className={title ? 'mt-0.5' : ''}>{children}</div>
    </div>
  )
}
