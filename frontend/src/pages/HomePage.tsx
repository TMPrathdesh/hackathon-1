import { useEffect, useMemo, useRef, useState } from 'react'
import { ApiError, solarApi } from '../api/solarApi'
import { OriginNote } from '../components/Brand'
import { BillBars } from '../components/BillBars'
import { NumberField, Segmented, SelectField } from '../components/Controls'
import { daysUntil, kw, longDate, rupees, years } from '../lib/format'
import { hrefFor } from '../lib/router'
import type { Connection, DataOrigin, InputMode, PlanQuery, RulesResponse, SolarCalculateResponse } from '../types/solar'

const LOADS = [1, 2, 3, 4, 5, 6, 8, 10]

function validate(mode: InputMode, raw: string): string | null {
  const v = Number(raw)
  if (!raw.trim()) return mode === 'bill' ? 'Enter your monthly bill, for example 1500.' : 'Enter your monthly units, for example 250.'
  if (!Number.isFinite(v) || v <= 0) return 'Enter a number above zero.'
  if (mode === 'bill' && v < 150) return 'That looks lower than a typical bill. Check the amount, or switch to units.'
  if (mode === 'bill' && v > 200000) return 'That is a very large bill. Check the amount.'
  if (mode === 'units' && v > 20000) return 'That is a very large monthly use. Check the units.'
  return null
}

export function HomePage({ rules }: { rules: RulesResponse }) {
  const cities = useMemo(
    () =>
      Object.entries(rules.assumptions.location_meta)
        .map(([key, meta]) => ({ value: key, label: meta.label }))
        .sort((a, b) => a.label.localeCompare(b.label)),
    [rules],
  )
  const [city, setCity] = useState('bhubaneswar')
  const [mode, setMode] = useState<InputMode>('bill')
  const [amount, setAmount] = useState('1500')
  const [load, setLoad] = useState(3)
  const [connection, setConnection] = useState<Connection>('Domestic')

  const [result, setResult] = useState<SolarCalculateResponse | null>(null)
  const [origin, setOrigin] = useState<DataOrigin>('live')
  const [loading, setLoading] = useState(false)
  const [apiError, setApiError] = useState<string | null>(null)
  const reqId = useRef(0)

  const error = validate(mode, amount)
  const query: PlanQuery | null = error
    ? null
    : { city, mode, amount: Number(amount), load, connection, phase: load > 5 ? '3-Phase' : '1-Phase' }

  useEffect(() => {
    if (!query) return
    const id = ++reqId.current
    setLoading(true)
    const t = window.setTimeout(async () => {
      try {
        const res = await solarApi.calculate(query)
        if (id !== reqId.current) return
        setResult(res.data)
        setOrigin(res.origin)
        setApiError(null)
      } catch (err) {
        if (id !== reqId.current) return
        setApiError(err instanceof ApiError ? err.message : 'Something went wrong while calculating.')
      } finally {
        if (id === reqId.current) setLoading(false)
      }
    }, 350)
    return () => window.clearTimeout(t)
  }, [city, mode, amount, load, connection])

  const subsidy = rules.verified_rules.subsidy
  const nm = rules.verified_rules.tariffs.net_metering_rules
  const daysLeft = daysUntil(subsidy.scheme_end_date)
  const h = result?.headline
  const planHref = query ? hrefFor({ name: 'plan', query }) : '#/'

  return (
    <div>
      <section className="mx-auto grid max-w-6xl gap-10 px-5 pb-14 pt-10 lg:grid-cols-12 lg:gap-12 lg:pt-16">
        <div className="lg:col-span-7">
          <h1 className="text-[2.5rem] sm:text-[3.4rem]">What will rooftop solar save you?</h1>
          <p className="measure mt-5 text-[1.1rem] text-ink-2">
            Answer three questions from your electricity bill. We size the system, apply the central and Odisha
            subsidies, and work out your new bill with OERC's tariff and net-metering rules.
          </p>

          <form
            className="mt-8 space-y-6 rounded-[var(--radius-panel)] border border-rule bg-white p-6 sm:p-7"
            onSubmit={(e) => {
              e.preventDefault()
              if (query) window.location.hash = planHref
            }}
            aria-label="Quick solar estimate"
          >
            <div className="grid gap-6 sm:grid-cols-2">
              <SelectField label="Where is your home?" value={city} options={cities} onChange={setCity} />
              <Segmented
                label="Connection"
                value={connection}
                onChange={setConnection}
                options={[
                  { value: 'Domestic', label: 'Home' },
                  { value: 'Commercial', label: 'Shop or office' },
                ]}
              />
            </div>

            <div>
              <div className="flex flex-wrap items-end justify-between gap-3">
                <Segmented
                  size="sm"
                  label="What do you know best?"
                  value={mode}
                  onChange={(m) => {
                    setMode(m)
                    setAmount(m === 'bill' ? '1500' : '250')
                  }}
                  options={[
                    { value: 'bill', label: 'My bill in ₹' },
                    { value: 'units', label: 'My units (kWh)' },
                  ]}
                />
              </div>
              <div className="mt-3">
                <NumberField
                  big
                  label={mode === 'bill' ? 'Average monthly electricity bill' : 'Average monthly units used'}
                  prefix={mode === 'bill' ? '₹' : undefined}
                  suffix={mode === 'bill' ? 'a month' : 'units a month'}
                  value={amount}
                  onChange={setAmount}
                  error={error}
                />
              </div>
            </div>

            <Segmented
              size="sm"
              label="Sanctioned load"
              hint="Printed on your bill as sanctioned load or contract demand."
              value={load}
              onChange={setLoad}
              options={LOADS.map((l) => ({ value: l, label: `${l} kW` }))}
            />
          </form>
        </div>

        <aside className="lg:col-span-5" aria-live="polite" aria-busy={loading}>
          <div className="sticky top-24 rounded-[var(--radius-panel)] bg-ink p-7 text-white sm:p-8">
            {!result && !apiError && <p className="text-[#C9D1E3]">Working it out…</p>}
            {apiError && (
              <p className="text-[#FFD7DE]">
                {apiError} Change an answer to try again.
              </p>
            )}
            {result && h && (
              <div className={loading ? 'opacity-60 transition-opacity' : 'transition-opacity'}>
                <p className="text-[#C9D1E3]">
                  {origin === 'sample'
                    ? 'Sample result'
                    : `Best size for your ${connection === 'Domestic' ? 'home' : 'premises'} in ${result.inputs_resolved.location_label}`}
                </p>
                <p className="wide mt-1 text-[3rem] font-[680] leading-none text-sun">{kw(h.capacity_kw)}</p>

                <div className="mt-6 rounded-2xl bg-white p-4 text-ink">
                  <p className="mb-2 text-[0.9rem] font-[560]">Your monthly bill</p>
                  <BillBars before={h.bill_before_inr} after={h.bill_after_inr} />
                </div>

                <dl className="mt-6 space-y-4">
                  <div className="flex items-baseline justify-between gap-4 border-b border-white/15 pb-4">
                    <dt className="text-[#C9D1E3]">
                      You pay
                      <span className="block text-[0.85rem]">after {rupees(result.subsidy.total_subsidy_inr)} in subsidies</span>
                    </dt>
                    <dd className="figure text-[1.6rem]">{rupees(h.net_investment_inr)}</dd>
                  </div>
                  <div className="flex flex-col gap-1 sm:flex-row sm:items-baseline sm:justify-between sm:gap-4">
                    <dt className="text-[#C9D1E3]">Pays for itself in</dt>
                    <dd className="figure text-[1.35rem] sm:text-right">{years(h.payback_period_years)}</dd>
                  </div>
                </dl>

                <a
                  href={planHref}
                  className="mt-7 flex w-full items-center justify-center rounded-full bg-sun px-6 py-3 text-[1.05rem] font-[650] text-ink transition-colors hover:bg-[#FFC233]"
                >
                  See your full plan
                </a>
                {origin === 'sample' && (
                  <div className="mt-4">
                    <OriginNote origin={origin} />
                  </div>
                )}
              </div>
            )}
          </div>
        </aside>
      </section>

      <section aria-label="Rules that shape your numbers" className="border-y border-rule bg-white">
        <dl className="mx-auto grid max-w-6xl divide-y divide-rule px-5 md:grid-cols-3 md:divide-x md:divide-y-0">
          <div className="py-7 md:pr-8">
            <dt className="text-ink-2">Subsidy on a 3 kW home system</dt>
            <dd className="figure mt-1 text-[1.9rem]">
              {rupees(subsidy.cfa_slabs.max_subsidy_inr + subsidy.state_slabs.max_subsidy_inr)}
            </dd>
            <dd className="mt-1 text-[0.95rem] text-ink-2">
              {rupees(subsidy.cfa_slabs.max_subsidy_inr)} from the centre plus {rupees(subsidy.state_slabs.max_subsidy_inr)} from
              Odisha.
            </dd>
          </div>
          <div className="py-7 md:px-8">
            <dt className="text-ink-2">Install by {longDate(subsidy.scheme_end_date)}</dt>
            <dd className="figure mt-1 text-[1.9rem]">{daysLeft} days left</dd>
            <dd className="mt-1 text-[0.95rem] text-ink-2">The current PM Surya Ghar period ends then. An extension is not yet notified.</dd>
          </div>
          <div className="py-7 md:pl-8">
            <dt className="text-ink-2">Unused credit lapses every year</dt>
            <dd className="figure mt-1 text-[1.9rem]">31 March</dd>
            <dd className="mt-1 text-[0.95rem] text-ink-2">
              Extra units carry forward month to month, then reset. Generation above {Math.round(nm.annual_generation_cap_pct_of_consumption * 100)}% of
              your use earns nothing, so bigger is not always better.
            </dd>
          </div>
        </dl>
      </section>

      <section className="mx-auto max-w-6xl px-5 pt-14">
        <p className="measure text-[1.05rem] text-ink-2">
          Work for a DISCOM? See{' '}
          <a className="font-[600] text-ink underline decoration-sun decoration-2 underline-offset-4" href="#/discom">
            rooftop solar across your divisions
          </a>
          . Want to check our working? Every tariff, subsidy rule and model result is on{' '}
          <a className="font-[600] text-ink underline decoration-sun decoration-2 underline-offset-4" href="#/method">
            how we calculate
          </a>
          .
        </p>
      </section>
    </div>
  )
}
