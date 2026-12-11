import { useMemo, useState } from 'react'
import { kw, rupees, units } from '../lib/format'
import type { MonthlyRow } from '../types/solar'

const CX = 200
const CY = 200
const HUB = 58
const RING_IN = 62
const RING_OUT = 72
const R0 = 80
const RMAX = 166
const LABEL_R = 183
const GAP_DEG = 4.5

function polar(r: number, deg: number): [number, number] {
  const rad = (deg * Math.PI) / 180
  return [CX + r * Math.cos(rad), CY + r * Math.sin(rad)]
}

function sector(r1: number, r2: number, a0: number, a1: number): string {
  const [x0, y0] = polar(r2, a0)
  const [x1, y1] = polar(r2, a1)
  const [x2, y2] = polar(r1, a1)
  const [x3, y3] = polar(r1, a0)
  const large = a1 - a0 > 180 ? 1 : 0
  return `M${x0},${y0} A${r2},${r2} 0 ${large} 1 ${x1},${y1} L${x2},${y2} A${r1},${r1} 0 ${large} 0 ${x3},${y3} Z`
}

function arc(r: number, a0: number, a1: number): string {
  const [x0, y0] = polar(r, a0)
  const [x1, y1] = polar(r, a1)
  return `M${x0},${y0} A${r},${r} 0 0 1 ${x1},${y1}`
}

interface SunWheelProps {
  months: MonthlyRow[]
  capacityKw: number
  lapsedKwh: number
}

/**
 * The OERC settlement year as a wheel: twelve spokes from April (top, clockwise) to March.
 * Spoke length is solar generation, the dark arc on each spoke is the household's use, and the
 * inner ring shows credit banked with the DISCOM. The seam at the top is 31 March, when leftover
 * credit lapses.
 */
export function SunWheel({ months, capacityKw, lapsedKwh }: SunWheelProps) {
  const [active, setActive] = useState<number | null>(null)

  const { maxVal, maxCredit, annualGen } = useMemo(() => {
    const vals = months.flatMap((m) => [m.solar_generation_kwh, m.gross_consumption_kwh])
    return {
      maxVal: Math.max(1, ...vals),
      maxCredit: Math.max(1, ...months.map((m) => m.carried_credit_kwh)),
      annualGen: months.reduce((s, m) => s + m.solar_generation_kwh, 0),
    }
  }, [months])

  const radius = (v: number) => R0 + (Math.max(0, v) / maxVal) * (RMAX - R0)
  const focus = active !== null ? months[active] : null

  const summary = `Solar year from ${months[0]?.month_label} to ${months[months.length - 1]?.month_label}. ${units(
    annualGen,
  )} units generated in total.${lapsedKwh > 1 ? ` About ${units(lapsedKwh)} units of credit lapse on 31 March.` : ''}`

  return (
    <figure className="w-full">
      <svg viewBox="0 0 400 400" role="img" aria-label={summary} className="mx-auto block w-full max-w-[440px]">
        <circle cx={CX} cy={CY} r={RMAX + 4} fill="none" stroke="var(--color-rule)" strokeWidth="1" />
        <circle cx={CX} cy={CY} r={R0 - 2} fill="none" stroke="var(--color-rule)" strokeWidth="1" />

        {months.map((m, i) => {
          const a0 = -90 + i * 30 + GAP_DEG / 2
          const a1 = -90 + (i + 1) * 30 - GAP_DEG / 2
          const mid = (a0 + a1) / 2
          const rGen = radius(m.solar_generation_kwh)
          const rUse = radius(m.gross_consumption_kwh)
          const credit = m.carried_credit_kwh
          const [lx, ly] = polar(LABEL_R, mid)
          const isActive = active === i
          const dim = active !== null && !isActive
          return (
            <g
              key={m.bill_month}
              tabIndex={0}
              role="button"
              aria-label={`${m.month_label}: solar ${units(m.solar_generation_kwh)} units, use ${units(
                m.gross_consumption_kwh,
              )} units, bill after solar ${rupees(m.bill_after_solar_inr)}, credit carried ${units(credit)} units`}
              onMouseEnter={() => setActive(i)}
              onMouseLeave={() => setActive(null)}
              onFocus={() => setActive(i)}
              onBlur={() => setActive(null)}
              className="cursor-pointer outline-none"
              style={{ opacity: dim ? 0.35 : 1, transition: 'opacity 160ms' }}
            >
              <path d={sector(R0, RMAX + 4, a0, a1)} fill="transparent" />
              <path
                className="spoke"
                style={{ animationDelay: `${i * 45}ms` }}
                d={sector(R0, rGen, a0, a1)}
                fill="var(--color-sun)"
                stroke={isActive ? 'var(--color-ink)' : 'none'}
                strokeWidth="1.5"
              />
              <path
                className="spoke"
                style={{ animationDelay: `${i * 45 + 120}ms` }}
                d={arc(rUse, a0 - 0.6, a1 + 0.6)}
                fill="none"
                stroke="var(--color-ink)"
                strokeWidth="3.5"
                strokeLinecap="butt"
              />
              <path
                d={sector(RING_IN, RING_OUT, a0, a1)}
                fill={credit > 0.5 ? 'var(--color-sea)' : 'var(--color-rule)'}
                opacity={credit > 0.5 ? 0.25 + 0.75 * (credit / maxCredit) : 1}
              />
              <text
                x={lx}
                y={ly}
                textAnchor="middle"
                dominantBaseline="central"
                fontSize="13"
                fontWeight={isActive ? 700 : 500}
                fill={isActive ? 'var(--color-ink)' : 'var(--color-ink-2)'}
              >
                {m.month_label}
              </text>
            </g>
          )
        })}

        {/* 31 March seam: credit resets */}
        <line x1={CX} y1={CY - RING_IN + 2} x2={CX} y2={CY - RMAX - 10} stroke="var(--color-madder)" strokeWidth="2" strokeDasharray="3 3" />
        <path d={`M${CX - 6},${CY - RMAX - 22} L${CX + 6},${CY - RMAX - 22} L${CX},${CY - RMAX - 12} Z`} fill="var(--color-madder)" />

        <circle cx={CX} cy={CY} r={HUB} fill="var(--color-ink)" />
        {focus ? (
          <>
            <text x={CX} y={CY - 14} textAnchor="middle" fontSize="15" fontWeight="650" fill="var(--color-sun)">
              {focus.month_label}
            </text>
            <text x={CX} y={CY + 6} textAnchor="middle" fontSize="13" fill="#fff">
              {units(focus.solar_generation_kwh)} made
            </text>
            <text x={CX} y={CY + 23} textAnchor="middle" fontSize="13" fill="#C9D1E3">
              {units(focus.gross_consumption_kwh)} used
            </text>
          </>
        ) : (
          <>
            <text x={CX} y={CY - 6} textAnchor="middle" fontSize="24" fontWeight="700" fill="#fff" style={{ fontStretch: '110%' }}>
              {kw(capacityKw)}
            </text>
            <text x={CX} y={CY + 16} textAnchor="middle" fontSize="12.5" fill="#C9D1E3">
              {units(annualGen)} units a year
            </text>
          </>
        )}
      </svg>

      <figcaption className="mt-3 grid gap-x-5 gap-y-1.5 text-[0.88rem] text-ink-2 sm:grid-cols-2">
        <span className="flex items-center gap-2">
          <span className="inline-block h-3 w-3 rounded-sm bg-sun" aria-hidden="true" /> Solar generated each month
        </span>
        <span className="flex items-center gap-2">
          <span className="inline-block h-[3px] w-4 bg-ink" aria-hidden="true" /> What your home uses
        </span>
        <span className="flex items-center gap-2">
          <span className="inline-block h-3 w-3 rounded-sm bg-sea" aria-hidden="true" /> Credit banked with your DISCOM
        </span>
        <span className="flex items-center gap-2">
          <span className="inline-block h-0 w-0 border-x-[6px] border-t-[9px] border-x-transparent border-t-madder" aria-hidden="true" />
          31 March: unused credit lapses
        </span>
      </figcaption>
      <p className="no-print mt-3 min-h-[3rem] text-[0.95rem] text-ink-2" aria-live="polite">
        {focus
          ? `${focus.month_label}: your bill goes from ${rupees(focus.bill_before_solar_inr)} to ${rupees(
              focus.bill_after_solar_inr,
            )}. ${
              focus.carried_credit_kwh > 0.5
                ? `${units(focus.carried_credit_kwh)} units of credit roll into next month.`
                : 'No credit left over this month.'
            }`
          : 'Point at or tab to a month to see its bill.'}
      </p>
    </figure>
  )
}
