import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ComposedChart,
  Line,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { rupees, rupeesShort, units } from '../lib/format'
import type { CashflowRow, DiscomOverviewResponse } from '../types/solar'

const AXIS = { fontSize: 12, fill: 'var(--color-ink-3)' }

function TooltipBox({ title, rows }: { title: string; rows: Array<[string, string]> }) {
  return (
    <div className="rounded-lg border border-rule bg-white px-3 py-2 text-[0.85rem] text-ink">
      <p className="font-[650]">{title}</p>
      {rows.map(([k, v]) => (
        <p key={k} className="text-ink-2">
          {k}: <span className="figure text-ink">{v}</span>
        </p>
      ))}
    </div>
  )
}

/** Running total of money in or out of your pocket, year by year. Bars turn green once paid back. */
export function CashflowChart({
  netInvestment,
  rows,
  payback,
}: {
  netInvestment: number
  rows: CashflowRow[]
  payback: number | null
}) {
  const data = [
    { year: 0, cum: -netInvestment, net: -netInvestment },
    ...rows.map((r) => ({ year: r.year, cum: r.cumulative_net_cashflow_inr, net: r.net_cashflow_inr })),
  ]
  return (
    <div className="h-72 w-full">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={{ top: 10, right: 8, bottom: 4, left: 8 }}>
          <CartesianGrid vertical={false} stroke="var(--color-rule)" />
          <XAxis dataKey="year" tick={AXIS} tickLine={false} axisLine={false} interval={4} />
          <YAxis
            tick={AXIS}
            tickLine={false}
            axisLine={false}
            width={68}
            tickFormatter={(v: number) => rupeesShort(v).replace(' lakh', 'L')}
          />
          <ReferenceLine y={0} stroke="var(--color-ink)" />
          {payback !== null && (
            <ReferenceLine
              x={Math.ceil(payback)}
              stroke="var(--color-sea)"
              strokeDasharray="4 4"
              label={{ value: 'Paid back', position: 'insideTopLeft', fill: 'var(--color-sea-deep)', fontSize: 12 }}
            />
          )}
          <Tooltip
            cursor={{ fill: 'var(--color-paper)' }}
            content={({ active, payload }) =>
              active && payload?.length ? (
                <TooltipBox
                  title={payload[0].payload.year === 0 ? 'Day you install' : `Year ${payload[0].payload.year}`}
                  rows={[
                    ['Running total', rupees(payload[0].payload.cum)],
                    ['That year', rupees(payload[0].payload.net)],
                  ]}
                />
              ) : null
            }
          />
          <Bar dataKey="cum" radius={[3, 3, 0, 0]} isAnimationActive={false}>
            {data.map((d) => (
              <Cell key={d.year} fill={d.cum >= 0 ? 'var(--color-sea)' : 'var(--color-madder)'} />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  )
}

/** Installed cost split into central subsidy, Odisha subsidy and what you pay. */
export function CostStack({
  installed,
  central,
  state,
  youPay,
}: {
  installed: number
  central: number
  state: number
  youPay: number
}) {
  const parts = [
    { label: 'Central subsidy (PM Surya Ghar)', value: central, cls: 'bg-sun' },
    { label: 'Odisha state subsidy', value: state, cls: 'bg-[#F7C964]' },
    { label: 'You pay', value: youPay, cls: 'bg-ink' },
  ].filter((p) => p.value > 0)
  const total = Math.max(installed, 1)
  return (
    <div>
      <div className="flex h-5 w-full overflow-hidden rounded-full bg-paper" role="img" aria-label={`Installed cost ${rupees(installed)}: ${parts.map((p) => `${p.label} ${rupees(p.value)}`).join(', ')}`}>
        {parts.map((p) => (
          <div key={p.label} className={p.cls} style={{ width: `${(100 * p.value) / total}%` }} />
        ))}
      </div>
      <dl className="mt-4 grid gap-3 sm:grid-cols-3">
        {parts.map((p) => (
          <div key={p.label} className="flex items-start gap-2.5">
            <span className={`mt-1.5 inline-block h-3 w-3 shrink-0 rounded-sm ${p.cls}`} aria-hidden="true" />
            <div>
              <dt className="text-[0.88rem] text-ink-2">{p.label}</dt>
              <dd className="figure text-[1.15rem]">{rupees(p.value)}</dd>
            </div>
          </div>
        ))}
      </dl>
    </div>
  )
}

export function DiscomMonthlyChart({ rows }: { rows: DiscomOverviewResponse['monthly_grid_exchange'] }) {
  return (
    <div className="h-80 w-full">
      <ResponsiveContainer width="100%" height="100%">
        <ComposedChart data={rows} margin={{ top: 10, right: 8, bottom: 4, left: 0 }}>
          <CartesianGrid vertical={false} stroke="var(--color-rule)" />
          <XAxis dataKey="label" tick={AXIS} tickLine={false} axisLine={false} />
          <YAxis tick={AXIS} tickLine={false} axisLine={false} width={40} />
          <Tooltip
            cursor={{ fill: 'var(--color-paper)' }}
            content={({ active, payload }) =>
              active && payload?.length ? (
                <TooltipBox
                  title={payload[0].payload.month}
                  rows={[
                    ['Used on site', `${units(payload[0].payload.self_consumption_mwh, 1)} MWh`],
                    ['Exported to grid', `${units(payload[0].payload.export_mwh, 1)} MWh`],
                    ['Imported from grid', `${units(payload[0].payload.import_mwh, 1)} MWh`],
                  ]}
                />
              ) : null
            }
          />
          <Bar dataKey="self_consumption_mwh" stackId="g" fill="var(--color-sun)" isAnimationActive={false} />
          <Bar dataKey="export_mwh" stackId="g" fill="#F7C964" radius={[3, 3, 0, 0]} isAnimationActive={false} />
          <Line
            dataKey="import_mwh"
            type="monotone"
            stroke="var(--color-madder)"
            strokeWidth={2.5}
            dot={{ r: 3, fill: 'var(--color-madder)' }}
            isAnimationActive={false}
          />
        </ComposedChart>
      </ResponsiveContainer>
    </div>
  )
}

/** Horizontal bars for small ranked lists (yield by city, systems by size). */
export function RankBars({
  rows,
  format,
  highlight,
  tone = 'sun',
}: {
  rows: Array<{ label: string; value: number; note?: string }>
  format: (v: number) => string
  highlight?: string
  tone?: 'sun' | 'ink'
}) {
  const max = Math.max(1, ...rows.map((r) => r.value))
  return (
    <ul className="space-y-2.5">
      {rows.map((r) => (
        <li key={r.label} className="grid grid-cols-[7.5rem_1fr_auto] items-center gap-3 text-[0.95rem]">
          <span className={r.label === highlight ? 'font-[650]' : 'text-ink-2'}>{r.label}</span>
          <span className="h-3 rounded-full bg-paper">
            <span
              className={`block h-3 rounded-full ${tone === 'sun' ? (r.label === highlight ? 'bg-sun-deep' : 'bg-sun') : 'bg-ink'}`}
              style={{ width: `${(100 * r.value) / max}%` }}
            />
          </span>
          <span className="figure text-[0.95rem]">
            {format(r.value)}
            {r.note && <span className="ml-1.5 font-normal text-ink-3">{r.note}</span>}
          </span>
        </li>
      ))}
    </ul>
  )
}
