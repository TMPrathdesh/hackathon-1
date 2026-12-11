import { useEffect, useState } from 'react'
import { ApiError, solarApi } from '../api/solarApi'
import { Notice, OriginNote } from '../components/Brand'
import { BillBars } from '../components/BillBars'
import { CashflowChart, CostStack } from '../components/Charts'
import { Segmented } from '../components/Controls'
import { SunWheel } from '../components/SunWheel'
import { kw, longDate, pct, rupees, rupeesShort, titleCase, units, years } from '../lib/format'
import { hrefFor, navigate } from '../lib/router'
import type { DataOrigin, PlanQuery, ScenarioKey, SolarCalculateResponse } from '../types/solar'

const SCENARIO_HELP: Record<ScenarioKey, string> = {
  conservative: 'Less sun, an 8% dearer install, and no tariff rises for 25 years',
  expected: 'Typical sun and prices, with tariffs rising 2% a year',
  optimistic: 'More sun, a 6% cheaper install, and tariffs rising 4% a year',
}

const FEATURE_LABELS: Record<string, string> = {
  demand_to_prior_generation_ratio: 'How your use compares with expected solar',
  demand_to_capacity_ratio: 'Your use per kW of panels',
  demand_per_load: 'Your use per kW of sanctioned load',
  pre_solar_monthly_kwh: 'Your monthly use',
  prior_kwh_per_kwp: 'Sunshine expected for your city that month',
  prior_generation_kwh: 'Expected generation from physics',
  installed_capacity: 'System size',
  sanctioned_load: 'Sanctioned load',
  capacity_to_load_ratio: 'System size compared with load',
  month_num: 'Month',
  month_sin: 'Time of year',
  month_cos: 'Time of year',
  location: 'City',
  tariff: 'Tariff',
  phase: 'Supply phase',
  season: 'Season',
}

function describeInputs(q: PlanQuery, res: SolarCalculateResponse): string[] {
  return [
    res.inputs_resolved.location_label,
    q.mode === 'bill' ? `${rupees(q.amount)} a month` : `${units(q.amount)} units a month`,
    `${q.load} kW sanctioned load`,
    q.connection === 'Domestic' ? 'Home' : 'Shop or office',
  ]
}

export function PlanPage({ query }: { query: PlanQuery }) {
  const [res, setRes] = useState<SolarCalculateResponse | null>(null)
  const [origin, setOrigin] = useState<DataOrigin>('live')
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)
  const [scenario, setScenario] = useState<ScenarioKey>('expected')
  const [copied, setCopied] = useState(false)

  const key = hrefFor({ name: 'plan', query })
  useEffect(() => {
    let cancelled = false
    setLoading(true)
    solarApi
      .calculate(query)
      .then((r) => {
        if (cancelled) return
        setRes(r.data)
        setOrigin(r.origin)
        setError(null)
      })
      .catch((err) => {
        if (!cancelled) setError(err instanceof ApiError ? err.message : 'Something went wrong while calculating.')
      })
      .finally(() => !cancelled && setLoading(false))
    return () => {
      cancelled = true
    }
  }, [key])

  if (error) {
    return (
      <div className="mx-auto max-w-3xl px-5 py-16">
        <Notice tone="warn" title="We could not work out this plan">
          {error}{' '}
          <a className="underline" href="#/">
            Change your answers
          </a>
          .
        </Notice>
      </div>
    )
  }
  if (!res) {
    return <p className="mx-auto max-w-6xl px-5 py-16 text-ink-2">Working out your plan…</p>
  }

  const sc = res.scenarios[scenario]
  const f = sc.financials
  const m = sc.monthly_averages
  const t = sc.annual_totals
  const chosen = res.inputs_resolved.proposed_capacity_kw
  const recommended = res.recommendation.capacity_kw
  const isRecommended = chosen === recommended
  const maxNpv = Math.max(1, ...res.sizing_options.map((o) => o.npv_inr))
  const selectSize = (size: number) => navigate({ name: 'plan', query: { ...query, size } })

  return (
    <div className={loading ? 'opacity-70 transition-opacity' : 'transition-opacity'}>
      <div className="border-b border-rule bg-white">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-5 py-3">
          <ul className="flex flex-wrap gap-2 text-[0.92rem]" aria-label="Your answers">
            {describeInputs(query, res).map((d) => (
              <li key={d} className="rounded-full border border-rule px-3 py-1 text-ink-2">
                {d}
              </li>
            ))}
          </ul>
          <div className="no-print flex flex-nowrap gap-2 overflow-x-auto text-[0.92rem] sm:text-[0.95rem]">
            <a href="#/" className="shrink-0 whitespace-nowrap rounded-full border border-rule-strong px-4 py-1.5 hover:border-ink">
              Change answers
            </a>
            <button
              type="button"
              onClick={async () => {
                try {
                  await navigator.clipboard.writeText(window.location.href)
                  setCopied(true)
                  window.setTimeout(() => setCopied(false), 2000)
                } catch {
                  setCopied(false)
                }
              }}
              className="shrink-0 whitespace-nowrap rounded-full border border-rule-strong px-4 py-1.5 hover:border-ink"
            >
              {copied ? 'Link copied' : 'Copy link'}
            </button>
            <button
              type="button"
              onClick={() => window.print()}
              className="shrink-0 whitespace-nowrap rounded-full bg-ink px-4 py-1.5 text-white hover:bg-ink-2"
            >
              Print or save PDF
            </button>
          </div>
        </div>
      </div>

      <div className="mx-auto max-w-6xl space-y-20 px-5 pt-10 print:space-y-10 print:pt-4">
        <div className="hidden print:block">
          <p className="text-[1.3rem] font-[680]">SuryaSetu rooftop solar plan</p>
          <p className="text-ink-2">
            Printed {new Date().toLocaleDateString('en-IN', { day: 'numeric', month: 'long', year: 'numeric' })}. Open the
            link below to see this plan again: {window.location.href}
          </p>
        </div>
        <OriginNote origin={origin} />

        {/* Recommendation and the solar year */}
        <section className="grid gap-10 lg:grid-cols-12 lg:items-start">
          <div className="lg:col-span-6">
            <p className="text-ink-2">{isRecommended ? 'Recommended for you' : 'The size you chose'}</p>
            <h1 className="mt-1 text-[2.6rem] sm:text-[3.2rem]">{kw(chosen)} rooftop system</h1>
            <p className="measure mt-4 text-[1.05rem] text-ink-2">
              {isRecommended ? (
                res.recommendation.reason
              ) : (
                <>
                  We recommend {kw(recommended)}. {res.recommendation.reason}{' '}
                  <button type="button" onClick={() => selectSize(recommended)} className="no-print font-[600] text-ink underline decoration-sun decoration-2 underline-offset-4">
                    Show {kw(recommended)} instead
                  </button>
                </>
              )}
            </p>

            <div className="no-print mt-7">
              <Segmented
                size="sm"
                label="Which kind of year?"
                hint={SCENARIO_HELP[scenario]}
                value={scenario}
                onChange={setScenario}
                options={[
                  { value: 'conservative', label: 'Cautious' },
                  { value: 'expected', label: 'Expected' },
                  { value: 'optimistic', label: 'Hopeful' },
                ]}
              />
            </div>

            <div className="mt-7 rounded-[var(--radius-panel)] border border-rule bg-white p-6">
              <p className="mb-3 font-[560]">Your average monthly bill</p>
              <BillBars before={m.bill_before_solar_inr} after={m.bill_after_solar_inr} />
              <p className="mt-3 text-[0.92rem] text-ink-2">
                You save about <span className="figure text-ink">{rupees(m.monthly_savings_inr)}</span> a month, or{' '}
                <span className="figure text-ink">{rupees(t.annual_savings_inr)}</span> in the first year.
              </p>
            </div>

            <dl className="mt-7 grid grid-cols-2 gap-x-8 gap-y-6">
              <div>
                <dt className="text-ink-2">You pay</dt>
                <dd className="figure text-[1.5rem] sm:text-[1.9rem]">{rupees(f.net_investment_inr)}</dd>
                <dd className="text-[0.9rem] text-ink-3">
                  {res.subsidy.eligible ? `after ${rupees(res.subsidy.total_subsidy_inr)} in subsidies` : 'no subsidy for this connection'}
                </dd>
              </div>
              <div>
                <dt className="text-ink-2">Pays for itself in</dt>
                <dd className="figure text-[1.5rem] sm:text-[1.9rem]">{years(f.payback_period_years)}</dd>
              </div>
              <div>
                <dt className="text-ink-2">Money saved over 25 years</dt>
                <dd className="figure text-[1.5rem] sm:text-[1.9rem]">{rupeesShort(f.projection_25_year.cumulative_net_profit_inr)}</dd>
                <dd className="text-[0.9rem] text-ink-3">after upkeep and one inverter replacement</dd>
              </div>
              <div>
                <dt className="text-ink-2">Carbon dioxide avoided</dt>
                <dd className="figure text-[1.5rem] sm:text-[1.9rem]">{units(sc.environment.co2_avoided_tonnes_25y)} tonnes</dd>
                <dd className="text-[0.9rem] text-ink-3">over 25 years</dd>
              </div>
            </dl>
          </div>

          <div className="lg:col-span-6">
            <div className="rounded-[var(--radius-panel)] border border-rule bg-white p-5 sm:p-7">
              <h2 className="text-[1.35rem]">Your solar year</h2>
              <p className="mt-1 text-[0.95rem] text-ink-2">
                {res.inputs_resolved.settlement_period}. OERC settles net-metering credit over this April to March year.
              </p>
              <div className="mt-4">
                <SunWheel
                  key={`${chosen}-${scenario}`}
                  months={sc.monthly_breakdown}
                  capacityKw={chosen}
                  lapsedKwh={t.year_end_lapsed_credit_kwh}
                />
              </div>
            </div>
          </div>
        </section>

        {/* Size comparison */}
        <section aria-labelledby="sizes">
          <h2 id="sizes" className="text-[1.8rem]">
            Compare sizes
          </h2>
          <p className="measure mt-2 text-ink-2">
            A bigger system costs more but only pays off while you can use the units. Choose a size to see its full plan.
            Sizes above your sanctioned load or roof are left out.
          </p>
          <div className="mt-6 overflow-x-auto rounded-[var(--radius-panel)] border border-rule bg-white">
            <table className="w-full min-w-[720px] text-left print:min-w-0 print:text-[0.85rem]">
              <thead className="text-[0.88rem] text-ink-2">
                <tr className="border-b border-rule">
                  <th scope="col" className="px-5 py-3 font-[560]">Size</th>
                  <th scope="col" className="px-3 py-3 font-[560]">You pay</th>
                  <th scope="col" className="px-3 py-3 font-[560]">Saves in year 1</th>
                  <th scope="col" className="px-3 py-3 font-[560]">Pays back</th>
                  <th scope="col" className="px-3 py-3 font-[560]">Solar vs your use</th>
                  <th scope="col" className="w-[26%] px-3 py-3 font-[560]">25-year value today</th>
                </tr>
              </thead>
              <tbody>
                {res.sizing_options
                  .filter((o) => o.within_sanctioned_load && o.within_roof)
                  .map((o) => {
                    const selected = o.capacity_kw === chosen
                    return (
                      <tr
                        key={o.capacity_kw}
                        className={`border-b border-rule last:border-0 ${selected ? 'bg-sun-soft' : 'hover:bg-paper'}`}
                      >
                        <th scope="row" className="px-5 py-3.5 font-normal">
                          <button
                            type="button"
                            onClick={() => selectSize(o.capacity_kw)}
                            aria-pressed={selected}
                            className="figure text-[1.1rem] underline-offset-4 hover:underline"
                          >
                            {kw(o.capacity_kw)}
                          </button>
                          {o.is_recommended && <span className="ml-2 text-[0.85rem] font-[600] text-sun-deep">Recommended</span>}
                        </th>
                        <td className="figure px-3 py-3.5">{rupees(o.net_investment_inr)}</td>
                        <td className="figure px-3 py-3.5">{rupees(o.annual_savings_inr)}</td>
                        <td className="px-3 py-3.5">{years(o.payback_period_years)}</td>
                        <td className="px-3 py-3.5">
                          <span className={`figure ${o.generation_to_consumption_pct > 90.5 ? 'text-madder' : ''}`}>
                            {pct(o.generation_to_consumption_pct)}
                          </span>
                          {o.lapsed_credit_kwh > 1 && (
                            <span className="block text-[0.82rem] text-madder">{units(o.lapsed_credit_kwh)} units lapse</span>
                          )}
                        </td>
                        <td className="px-3 py-3.5">
                          <span className="flex items-center gap-2">
                            <span className="h-2.5 flex-1 rounded-full bg-paper">
                              <span
                                className={`block h-2.5 rounded-full ${o.is_recommended ? 'bg-sun' : 'bg-ink-3'}`}
                                style={{ width: `${Math.max(2, (100 * Math.max(0, o.npv_inr)) / maxNpv)}%` }}
                              />
                            </span>
                            <span className="figure w-20 text-right text-[0.95rem]">{rupeesShort(o.npv_inr)}</span>
                          </span>
                        </td>
                      </tr>
                    )
                  })}
              </tbody>
            </table>
          </div>
          <p className="mt-3 text-[0.88rem] text-ink-3">
            25-year value today is the net present value of all savings minus all costs, discounted at{' '}
            {Math.round(res.assumptions.discount_rate * 100)}% a year. Expected case.
          </p>
        </section>

        {/* Money */}
        <section aria-labelledby="money" className="grid gap-10 lg:grid-cols-12">
          <div className="lg:col-span-5">
            <h2 id="money" className="text-[1.8rem]">
              Where the money comes from
            </h2>
            <p className="mt-2 text-ink-2">
              A {kw(chosen)} system costs about <span className="figure text-ink">{rupees(f.installation_cost_inr)}</span> installed
              ({rupees(f.assumed_cost_per_kwp_inr)} per kW). {res.subsidy.eligibility_reason}
            </p>
            <div className="mt-6">
              <CostStack
                installed={f.installation_cost_inr}
                central={res.subsidy.central_cfa_inr}
                state={res.subsidy.state_subsidy_inr}
                youPay={f.net_investment_inr}
              />
            </div>
            <dl className="mt-8 grid grid-cols-2 gap-5 border-t border-rule pt-6 text-[0.95rem]">
              <div>
                <dt className="text-ink-2">Return on your money</dt>
                <dd className="figure text-[1.25rem]">{f.irr_pct !== null ? `${f.irr_pct.toFixed(0)}% a year` : '–'}</dd>
              </div>
              <div>
                <dt className="text-ink-2">Cost of each solar unit</dt>
                <dd className="figure text-[1.25rem]">{f.lcoe_inr_per_kwh !== null ? `₹${f.lcoe_inr_per_kwh.toFixed(2)}` : '–'}</dd>
              </div>
            </dl>
          </div>
          <div className="lg:col-span-7">
            <div className="rounded-[var(--radius-panel)] border border-rule bg-white p-5 sm:p-6">
              <h3 className="text-[1.2rem]">Running total over 25 years</h3>
              <p className="mt-1 text-[0.92rem] text-ink-2">
                Red while you are still paying it back, green once solar has paid for itself. {sc.label} case.
              </p>
              <div className="mt-4">
                <CashflowChart netInvestment={f.net_investment_inr} rows={f.yearly_cashflows} payback={f.payback_period_years} />
              </div>
            </div>
          </div>
        </section>

        {/* Month by month */}
        <section aria-labelledby="months">
          <h2 id="months" className="text-[1.8rem]">
            Month by month
          </h2>
          <p className="measure mt-2 text-ink-2">
            Under net metering your meter runs both ways. Units you send to the grid cancel units you take, and any extra
            becomes credit for the next month until 31 March.
          </p>
          <div className="mt-6 overflow-x-auto rounded-[var(--radius-panel)] border border-rule bg-white">
            <table className="w-full min-w-[760px] text-right text-[0.95rem] print:min-w-0 print:text-[0.85rem]">
              <thead className="text-[0.86rem] text-ink-2">
                <tr className="border-b border-rule">
                  <th scope="col" className="px-5 py-3 text-left font-[560]">Month</th>
                  <th scope="col" className="px-3 py-3 font-[560]">Solar made</th>
                  <th scope="col" className="px-3 py-3 font-[560]">You used</th>
                  <th scope="col" className="px-3 py-3 font-[560]">Sent to grid</th>
                  <th scope="col" className="px-3 py-3 font-[560]">Taken from grid</th>
                  <th scope="col" className="px-3 py-3 font-[560]">Credit carried</th>
                  <th scope="col" className="px-3 py-3 font-[560]">Bill now</th>
                  <th scope="col" className="px-5 py-3 font-[560]">Bill with solar</th>
                </tr>
              </thead>
              <tbody className="figure font-[480]">
                {sc.monthly_breakdown.map((r) => (
                  <tr key={r.bill_month} className="border-b border-rule last:border-0">
                    <th scope="row" className="px-5 py-2.5 text-left font-[560]">
                      {r.month_label} {r.bill_month.slice(0, 4)}
                    </th>
                    <td className="px-3 py-2.5">{units(r.solar_generation_kwh)}</td>
                    <td className="px-3 py-2.5">{units(r.gross_consumption_kwh)}</td>
                    <td className="px-3 py-2.5">{units(r.export_units_kwh)}</td>
                    <td className="px-3 py-2.5">{units(r.import_units_kwh)}</td>
                    <td className={`px-3 py-2.5 ${r.carried_credit_kwh > 0.5 ? 'text-sea-deep' : 'text-ink-3'}`}>
                      {units(r.carried_credit_kwh)}
                    </td>
                    <td className="px-3 py-2.5 text-ink-2">{rupees(r.bill_before_solar_inr)}</td>
                    <td className="px-5 py-2.5">{rupees(r.bill_after_solar_inr)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="mt-3 text-[0.92rem] text-ink-2">
            All figures in units (kWh) and rupees. Bills include the fixed charge and 4% electricity duty.{' '}
            {t.year_end_lapsed_credit_kwh > 1
              ? `${units(t.year_end_lapsed_credit_kwh)} units of credit are left on 31 March and lapse unpaid.`
              : 'No credit is wasted at the end of the year.'}
          </p>
        </section>

        {/* Before you decide */}
        <section aria-labelledby="decide" className="grid gap-10 lg:grid-cols-12">
          <div className="lg:col-span-5">
            <h2 id="decide" className="text-[1.8rem]">
              Before you decide
            </h2>
            <div className="mt-5 space-y-3">
              {res.warnings.map((w) => (
                <Notice key={w} tone="warn">
                  {w}
                </Notice>
              ))}
              {res.notices.map((n) => (
                <Notice key={n}>{n}</Notice>
              ))}
              {res.ula_option.eligible && (
                <Notice title={`Cheaper route: ${res.ula_option.name}`}>
                  Your connection qualifies for a {kw(res.ula_option.capacity_kw)} system for a one-time{' '}
                  {rupees(res.ula_option.consumer_upfront_inr)}. It would save about {rupees(res.ula_option.annual_savings_inr ?? 0)} in
                  the first year. {res.ula_option.note}
                </Notice>
              )}
            </div>
          </div>
          <div className="lg:col-span-7">
            <div className="rounded-[var(--radius-panel)] border border-rule bg-white p-6">
              <h3 className="text-[1.2rem]">How this estimate was made</h3>
              {res.model_info.is_synthetic_training_data && (
                <div className="mt-4">
                  <Notice tone="synthetic" title="Practice model">
                    Solar generation here comes from a model trained on synthetic data, not real Odisha bills. Retrain it on the
                    hackathon dataset before relying on it.
                  </Notice>
                </div>
              )}
              <dl className="mt-4 space-y-3 text-[0.95rem]">
                <div>
                  <dt className="font-[560]">Solar generation</dt>
                  <dd className="text-ink-2">{res.model_info.generation_source_label}</dd>
                </div>
                <div>
                  <dt className="font-[560]">Tariff</dt>
                  <dd className="text-ink-2">
                    {res.inputs_resolved.tariff_display_name}, OERC rates effective {longDate(res.verified_rules.tariff_effective_from)}.
                    {res.inputs_resolved.consumption_input_mode === 'inverted_from_oerc_bill' &&
                      ` Your bill of ${rupees(query.amount)} works out to ${units(res.inputs_resolved.monthly_consumption_kwh)} units a month.`}
                  </dd>
                </div>
                <div>
                  <dt className="font-[560]">Seasons</dt>
                  <dd className="text-ink-2">
                    The monthly use you gave is treated as a yearly average and spread with a summer peak for cooling, so April to
                    June use more than December.
                  </dd>
                </div>
                {res.inputs_resolved.discom && (
                  <div>
                    <dt className="font-[560]">Your DISCOM</dt>
                    <dd className="text-ink-2">{res.inputs_resolved.discom}</dd>
                  </div>
                )}
              </dl>
              {res.shap_drivers.length > 0 && (
                <div className="mt-5 border-t border-rule pt-4">
                  <p className="font-[560]">
                    What moved the {res.model_info.shap_target === 'self_consumption_ratio' ? 'share of solar you use yourself' : 'solar estimate'} most
                  </p>
                  <ul className="mt-2 space-y-1.5 text-[0.92rem] text-ink-2">
                    {res.shap_drivers.slice(0, 4).map((d) => (
                      <li key={d.feature} className="flex justify-between gap-4">
                        <span>{FEATURE_LABELS[d.feature] ?? titleCase(d.feature.replace(/_/g, ' '))}</span>
                        <span className={`figure ${d.shap_impact >= 0 ? 'text-sea-deep' : 'text-madder'}`}>
                          {d.shap_impact >= 0 ? 'raises it' : 'lowers it'}
                        </span>
                      </li>
                    ))}
                  </ul>
                </div>
              )}
              <details className="mt-5 border-t border-rule pt-4 text-[0.92rem] text-ink-2">
                <summary className="cursor-pointer font-[560] text-ink">Sources and assumptions</summary>
                <ul className="mt-3 list-disc space-y-1.5 pl-5">
                  {[...res.verified_rules.tariff_sources, ...res.verified_rules.subsidy_sources, ...res.assumptions.sources].map((s) => (
                    <li key={s}>{s}</li>
                  ))}
                </ul>
              </details>
            </div>
          </div>
        </section>

        {/* Next step */}
        <section className="rounded-[var(--radius-panel)] bg-ink px-6 py-10 text-white sm:px-10">
          <div className="grid items-center gap-6 md:grid-cols-12">
            <div className="md:col-span-8">
              <h2 className="text-[1.8rem]">Ready to apply?</h2>
              <p className="mt-2 text-[#C9D1E3]">
                Apply on the national PM Surya Ghar portal with your consumer number. Install before{' '}
                {longDate(res.subsidy.scheme_end_date)} to claim {res.subsidy.eligible ? rupees(res.subsidy.total_subsidy_inr) : 'the subsidy'} under the
                current scheme.
              </p>
            </div>
            <div className="no-print md:col-span-4 md:text-right">
              <a
                href="#/apply"
                className="inline-flex rounded-full bg-sun px-6 py-3 text-[1.05rem] font-[650] text-ink hover:bg-[#FFC233]"
              >
                See the application steps
              </a>
            </div>
          </div>
        </section>
      </div>
    </div>
  )
}
