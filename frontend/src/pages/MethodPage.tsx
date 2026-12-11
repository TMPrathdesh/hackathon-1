import { useEffect, useState } from 'react'
import { solarApi } from '../api/solarApi'
import { Notice } from '../components/Brand'
import { RankBars } from '../components/Charts'
import { longDate, pct, rupees, units } from '../lib/format'
import type { LocationsResponse, Metrics, ModelCard, RulesResponse, TariffPlan } from '../types/solar'

const MODEL_NAMES: Record<string, string> = {
  baseline: 'location and month average',
  lightgbm: 'LightGBM',
  lightgbm_regularized: 'LightGBM (regularised)',
  random_forest: 'random forest',
  gradient_boosting: 'gradient boosting',
  catboost: 'CatBoost',
}

function modelName(raw: string): string {
  if (raw.startsWith('ensemble(')) {
    return `average of ${raw
      .slice(9, -1)
      .split('+')
      .map((n) => MODEL_NAMES[n] ?? n)
      .join(' and ')}`
  }
  return MODEL_NAMES[raw] ?? raw
}

function SlabTable({ plan }: { plan: TariffPlan }) {
  return (
    <div className="rounded-[var(--radius-panel)] border border-rule bg-white p-5">
      <h3 className="text-[1.15rem]">{plan.display_name}</h3>
      <table className="mt-3 w-full text-[0.95rem]">
        <thead className="text-left text-[0.86rem] text-ink-2">
          <tr className="border-b border-rule">
            <th scope="col" className="py-2 font-[560]">Units in the month</th>
            <th scope="col" className="py-2 text-right font-[560]">Rate per unit</th>
          </tr>
        </thead>
        <tbody className="figure font-[480]">
          {plan.slabs.map((s) => (
            <tr key={s.min_kwh} className="border-b border-rule last:border-0">
              <td className="py-2">{s.max_kwh === null ? `Above ${s.min_kwh}` : `${s.min_kwh === 0 ? 0 : s.min_kwh + 1} to ${s.max_kwh}`}</td>
              <td className="py-2 text-right">₹{s.rate_inr_per_kwh.toFixed(2)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="mt-3 text-[0.9rem] text-ink-2">
        Plus ₹{plan.fixed_charge_per_kw_month_inr} per kW of load each month and {Math.round(plan.electricity_duty_rate * 100)}% electricity duty on
        the energy charge.
      </p>
    </div>
  )
}

function MetricRow({
  label,
  model,
  base,
  chosen,
}: {
  label: string
  model: Metrics
  base: Metrics
  chosen: string
}) {
  return (
    <tr className="border-b border-rule last:border-0">
      <th scope="row" className="py-2.5 pr-3 text-left font-[560]">
        {label}
        <span className="block text-[0.85rem] font-normal text-ink-3">Chosen: {modelName(chosen)}</span>
      </th>
      <td className="figure py-2.5 text-right">{pct(model.wape, 1)}</td>
      <td className="figure py-2.5 text-right text-ink-2">{pct(base.wape, 1)}</td>
      <td className="figure py-2.5 text-right text-ink-2">{units(model.mae, 1)}</td>
    </tr>
  )
}

function ModelSection({ card }: { card: ModelCard | null }) {
  if (!card) {
    return (
      <Notice title="No trained model yet">
        The calculator is using the public solar baseline. Run <code>uv run python -m scripts.bootstrap_demo</code> for a practice
        model, or train on Dataset S5 (see the README).
      </Notice>
    )
  }
  const a = card.audit_pipeline
  const b = card.simulation_pipeline
  return (
    <div className="space-y-5">
      {card.is_synthetic && (
        <Notice tone="synthetic" title="Trained on synthetic data">
          {card.warning}
        </Notice>
      )}
      <div className="overflow-x-auto rounded-[var(--radius-panel)] border border-rule bg-white p-5">
        <table className="w-full min-w-[520px] text-[0.95rem]">
          <thead className="text-[0.86rem] text-ink-2">
            <tr className="border-b border-rule">
              <th scope="col" className="py-2 text-left font-[560]">What it predicts</th>
              <th scope="col" className="py-2 text-right font-[560]">Error (WAPE)</th>
              <th scope="col" className="py-2 text-right font-[560]">Simple average (WAPE)</th>
              <th scope="col" className="py-2 text-right font-[560]">Typical miss (units)</th>
            </tr>
          </thead>
          <tbody>
            <MetricRow
              label="Monthly generation of existing solar homes"
              chosen={a.solar_generation_model}
              model={a.solar_generation_test && a.solar_generation_baseline_test ? a.solar_generation_test : a.solar_generation_val}
              base={a.solar_generation_test && a.solar_generation_baseline_test ? a.solar_generation_baseline_test : a.solar_generation_baseline_val}
            />
            <MetricRow
              label="Monthly generation for a new home"
              chosen={b.specific_yield_model}
              model={b.generation_test && b.generation_baseline_test ? b.generation_test : b.generation_val}
              base={b.generation_test && b.generation_baseline_test ? b.generation_baseline_test : b.generation_baseline_val}
            />
          </tbody>
        </table>
        <p className="mt-3 text-[0.88rem] text-ink-3">
          Lower is better. Measured on held-out consumers the models never saw during training or selection
          ({card.split_strategy.replace(/_/g, ' ')}). Trained {longDate(card.trained_at.slice(0, 10))}.
        </p>
      </div>
      <dl className="grid gap-4 text-[0.95rem] sm:grid-cols-2">
        <div>
          <dt className="font-[560]">Existing homes (audit pipeline)</dt>
          <dd className="text-ink-2">
            Uses each home's import and export readings to reconstruct what its panels generated: {modelName(a.solar_generation_model)}.
            {a.conservation_reconciliation && ' Predictions are adjusted so generation minus use equals export minus import.'} This
            pipeline produces the Stage 2 submission file.
          </dd>
        </div>
        <div>
          <dt className="font-[560]">New homes (simulation pipeline)</dt>
          <dd className="text-ink-2">
            A home without solar has no export readings, so this pipeline uses only city, month, size, load and use. Chosen model:{' '}
            {modelName(b.specific_yield_model)}. It also gives the low and high estimates behind the cautious and hopeful cases.
          </dd>
        </div>
      </dl>
    </div>
  )
}

export function MethodPage({ rules }: { rules: RulesResponse }) {
  const [card, setCard] = useState<ModelCard | null>(null)
  const [locations, setLocations] = useState<LocationsResponse | null>(null)

  useEffect(() => {
    solarApi.modelCard().then((r) => setCard(r.data.model_card)).catch(() => setCard(null))
    solarApi.locations().then((r) => setLocations(r.data)).catch(() => setLocations(null))
  }, [])

  const t = rules.verified_rules.tariffs
  const nm = t.net_metering_rules
  const a = rules.assumptions
  const costs = a.turnkey_cost_per_kwp_inr

  return (
    <div className="mx-auto max-w-6xl px-5 pt-10">
      <h1 className="text-[2.5rem] sm:text-[3.2rem]">How we calculate</h1>
      <p className="measure mt-5 text-[1.1rem] text-ink-2">
        Bills and subsidies follow published rules exactly, with no AI guessing. Machine learning is used for one thing only:
        estimating how much your panels will generate and how much of it you use yourself.
      </p>
      <nav aria-label="On this page" className="mt-6 flex flex-wrap gap-2 text-[0.95rem]">
        {[
          ['#tariff', 'Tariff and net metering'],
          ['#model', 'Generation model'],
          ['#cities', 'Sunshine by city'],
          ['#assumptions', 'Assumptions'],
          ['#privacy', 'Your data'],
        ].map(([href, label]) => (
          <a
            key={href}
            href={href}
            onClick={(e) => {
              e.preventDefault()
              document.querySelector(href)?.scrollIntoView({ behavior: 'smooth' })
            }}
            className="rounded-full border border-rule-strong px-3 py-1 hover:border-ink"
          >
            {label}
          </a>
        ))}
      </nav>

      <section id="tariff" className="mt-14 scroll-mt-24">
        <h2 className="text-[1.8rem]">Tariff and net metering</h2>
        <p className="measure mt-2 text-ink-2">
          OERC retail tariff for {t.jurisdiction}, effective {longDate(t.effective_from)} (version {t.version}). Rates are charged
          slab by slab, so only the units above each threshold pay the higher rate.
        </p>
        <div className="mt-6 grid gap-5 md:grid-cols-2">
          {Object.values(t.tariffs).map((plan) => (
            <SlabTable key={plan.display_name} plan={plan} />
          ))}
        </div>
        <ul className="measure mt-6 list-disc space-y-1.5 pl-5 text-ink-2">
          <li>Each settlement year runs from April to March. Extra units carry forward month to month inside that year.</li>
          <li>Credit left on 31 March lapses unpaid{nm.year_end_surplus_compensation_inr_per_kwh > 0 ? '' : ' under the current order'}. Generation above {Math.round(nm.annual_generation_cap_pct_of_consumption * 100)}% of your use is treated as free energy.</li>
          <li>A system cannot be larger than your sanctioned load, and is limited to {nm.max_capacity_kw} kW.</li>
          <li>A draft OERC regulation (August 2026) would pay for year-end surplus at a feed-in tariff. It is not applied here until it is notified.</li>
        </ul>
      </section>

      <section id="model" className="mt-16 scroll-mt-24">
        <h2 className="text-[1.8rem]">Generation model</h2>
        <p className="measure mt-2 text-ink-2">
          Gradient-boosted trees (LightGBM, CatBoost and others) compete against a simple average for each target, and the one with
          the lowest error on unseen consumers wins, measured by WAPE, the hackathon's scoring metric. Each model is given a physics
          prior: the sunshine expected for that city and month.
        </p>
        <div className="mt-6">
          <ModelSection card={card} />
        </div>
      </section>

      <section id="cities" className="mt-16 scroll-mt-24">
        <h2 className="text-[1.8rem]">Sunshine by city</h2>
        <p className="measure mt-2 text-ink-2">Expected units a year from each kW of panels. {locations?.yield_source}.</p>
        <div className="mt-6 rounded-[var(--radius-panel)] border border-rule bg-white p-6">
          {locations ? (
            <RankBars
              rows={locations.locations.map((l) => ({ label: l.label, value: l.annual_yield_kwh_per_kwp, note: l.discom ?? undefined }))}
              format={(v) => units(v)}
            />
          ) : (
            <p className="text-ink-2">Loading…</p>
          )}
        </div>
      </section>

      <section id="assumptions" className="mt-16 scroll-mt-24">
        <h2 className="text-[1.8rem]">Assumptions</h2>
        <div className="mt-6 grid gap-5 md:grid-cols-2">
          <div className="rounded-[var(--radius-panel)] border border-rule bg-white p-5">
            <h3 className="text-[1.15rem]">Installed cost per kW</h3>
            <dl className="mt-3 space-y-1.5 text-[0.95rem]">
              {[
                ['Up to 2 kW', costs.up_to_2kw],
                ['2 to 3 kW', costs['2_to_3kw']],
                ['3 to 5 kW', costs['3_to_5kw']],
                ['Above 5 kW', costs.above_5kw],
              ].map(([label, v]) => (
                <div key={label as string} className="flex justify-between border-b border-rule pb-1.5 last:border-0">
                  <dt className="text-ink-2">{label}</dt>
                  <dd className="figure">{rupees(v as number)}</dd>
                </div>
              ))}
            </dl>
          </div>
          <div className="rounded-[var(--radius-panel)] border border-rule bg-white p-5">
            <h3 className="text-[1.15rem]">The three kinds of year</h3>
            <table className="mt-3 w-full text-[0.93rem]">
              <thead className="text-left text-[0.85rem] text-ink-2">
                <tr className="border-b border-rule">
                  <th scope="col" className="py-1.5 font-[560]" />
                  <th scope="col" className="py-1.5 text-right font-[560]">Cautious</th>
                  <th scope="col" className="py-1.5 text-right font-[560]">Expected</th>
                  <th scope="col" className="py-1.5 text-right font-[560]">Hopeful</th>
                </tr>
              </thead>
              <tbody className="figure font-[480]">
                {[
                  ['Sunshine', 'yield_multiplier', (v: number) => pct((v - 1) * 100)],
                  ['Install cost', 'cost_multiplier', (v: number) => pct((v - 1) * 100)],
                  ['Tariff rise a year', 'annual_tariff_escalation_rate', (v: number) => pct(v * 100)],
                  ['Panel wear a year', 'annual_degradation_rate', (v: number) => pct(v * 100, 1)],
                ].map(([label, key, fmt]) => (
                  <tr key={label as string} className="border-b border-rule last:border-0">
                    <th scope="row" className="py-1.5 text-left font-[480] text-ink-2">{label as string}</th>
                    {(['conservative', 'expected', 'optimistic'] as const).map((s) => (
                      <td key={s} className="py-1.5 text-right">
                        {(fmt as (v: number) => string)(Number(a.scenarios[s][key as string]))}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
        <ul className="measure mt-6 list-disc space-y-1.5 pl-5 text-[0.95rem] text-ink-2">
          {a.sources.map((s) => (
            <li key={s}>{s}</li>
          ))}
          <li>
            Future money is discounted at {Math.round(a.finance.discount_rate * 100)}% a year. Carbon dioxide uses{' '}
            {a.finance.grid_emission_factor_kg_per_kwh} kg per unit. {a.finance.grid_emission_factor_source}
          </li>
        </ul>
      </section>

      <section id="privacy" className="mt-16 scroll-mt-24">
        <h2 className="text-[1.8rem]">Your data</h2>
        <ul className="measure mt-3 list-disc space-y-1.5 pl-5 text-ink-2">
          <li>The calculator asks for no name, phone number or consumer number. What you type is used to answer and then discarded.</li>
          <li>The hackathon's consumer dataset is masked, never stored in the code repository, and never sent to outside AI tools.</li>
          <li>Every number on a plan can be traced to a published rule or a stated assumption on this page.</li>
        </ul>
      </section>
    </div>
  )
}
