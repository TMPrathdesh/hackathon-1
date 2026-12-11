import { useEffect, useState } from 'react'
import { solarApi } from '../api/solarApi'
import { Notice, OriginNote } from '../components/Brand'
import { DiscomMonthlyChart, RankBars } from '../components/Charts'
import { pct, units } from '../lib/format'
import type { DataOrigin, DiscomOverviewResponse } from '../types/solar'

export function DiscomPage() {
  const [data, setData] = useState<DiscomOverviewResponse | null>(null)
  const [origin, setOrigin] = useState<DataOrigin>('live')
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    solarApi
      .discom()
      .then((r) => {
        setData(r.data)
        setOrigin(r.origin)
      })
      .catch(() => setError('The DISCOM analytics could not be loaded.'))
  }, [])

  if (error) return <div className="mx-auto max-w-3xl px-5 py-16"><Notice tone="warn">{error}</Notice></div>
  if (!data) return <p className="mx-auto max-w-6xl px-5 py-16 text-ink-2">Loading DISCOM analytics…</p>

  const s = data.summary
  const kpis = [
    { label: 'Solar consumers', value: units(s.total_solar_consumers) },
    { label: 'Installed capacity', value: `${units(s.total_installed_capacity_kwp / 1000, 1)} MW` },
    { label: 'Solar generated', value: `${units(s.annual_solar_generation_mwh)} MWh` },
    { label: 'Sent back to the grid', value: pct(s.export_share_pct), note: `${units(s.annual_grid_export_mwh)} MWh` },
    { label: 'Bills where export beat import', value: pct(s.net_exporter_bill_share_pct) },
    { label: 'Midday peak offset', value: `${units(s.estimated_daytime_peak_offset_mw, 1)} MW`, note: 'at 72% of nameplate' },
  ]

  return (
    <div className="mx-auto max-w-6xl px-5 pt-10">
      <h1 className="text-[2.5rem] sm:text-[3.2rem]">Rooftop solar across your divisions</h1>
      <p className="measure mt-5 text-[1.1rem] text-ink-2">
        Where solar homes are, how much they generate, and how much flows back into the network each month. Built from monthly
        net-metering bills.
      </p>

      <div className="mt-6 space-y-3">
        <OriginNote origin={origin}>
          The analytics service is not running, so this is a stored copy of the synthetic-data view.
        </OriginNote>
        {data.mode === 'synthetic_dataset' && data.data_notice && (
          <Notice tone="synthetic" title="Synthetic data">
            {data.data_notice} Put Dataset S5 in backend/data/raw/ to see real figures.
          </Notice>
        )}
        {data.mode === 'demo' && data.demo_notice && <Notice title="Illustrative numbers">{data.demo_notice}</Notice>}
        {data.mode === 'live_dataset' && data.data_notice && <Notice>{data.data_notice}</Notice>}
      </div>

      <dl className="mt-10 grid grid-cols-2 gap-px overflow-hidden rounded-[var(--radius-panel)] border border-rule bg-rule md:grid-cols-3">
        {kpis.map((k) => (
          <div key={k.label} className="bg-white p-5">
            <dt className="text-[0.92rem] text-ink-2">{k.label}</dt>
            <dd className="figure mt-1 text-[1.7rem]">{k.value}</dd>
            {k.note && <dd className="text-[0.85rem] text-ink-3">{k.note}</dd>}
          </div>
        ))}
      </dl>

      <section aria-labelledby="monthly" className="mt-14 rounded-[var(--radius-panel)] border border-rule bg-white p-5 sm:p-7">
        <h2 id="monthly" className="text-[1.5rem]">
          Solar and grid exchange by month
        </h2>
        <p className="mt-1 text-[0.92rem] text-ink-2">All values in MWh.</p>
        <ul className="mt-3 flex flex-wrap gap-x-6 gap-y-1 text-[0.9rem] text-ink-2">
          <li className="flex items-center gap-2"><span className="h-3 w-3 rounded-sm bg-sun" aria-hidden="true" />Solar used on site</li>
          <li className="flex items-center gap-2"><span className="h-3 w-3 rounded-sm bg-[#F7C964]" aria-hidden="true" />Solar exported to the grid</li>
          <li className="flex items-center gap-2"><span className="h-[3px] w-4 bg-madder" aria-hidden="true" />Imported from the grid</li>
        </ul>
        <div className="mt-4">
          <DiscomMonthlyChart rows={data.monthly_grid_exchange} />
        </div>
      </section>

      <section className="mt-14 grid gap-10 lg:grid-cols-12">
        <div className="lg:col-span-7">
          <h2 className="text-[1.5rem]">By location</h2>
          <div className="mt-5 overflow-x-auto rounded-[var(--radius-panel)] border border-rule bg-white">
            <table className="w-full min-w-[560px] text-right text-[0.95rem]">
              <thead className="text-[0.88rem] text-ink-2">
                <tr className="border-b border-rule">
                  <th scope="col" className="px-5 py-3 text-left font-[560]">Location</th>
                  <th scope="col" className="px-3 py-3 font-[560]">Consumers</th>
                  <th scope="col" className="px-3 py-3 font-[560]">Capacity</th>
                  <th scope="col" className="px-3 py-3 font-[560]">Units per kW a month</th>
                  <th scope="col" className="px-5 py-3 font-[560]">Exported</th>
                </tr>
              </thead>
              <tbody className="figure font-[480]">
                {data.by_division.map((d) => (
                  <tr key={d.division} className="border-b border-rule last:border-0">
                    <th scope="row" className="px-5 py-2.5 text-left font-[560]">{d.division}</th>
                    <td className="px-3 py-2.5">{units(d.consumers)}</td>
                    <td className="px-3 py-2.5">{units(d.capacity_kwp)} kW</td>
                    <td className="px-3 py-2.5">{units(d.avg_yield_kwh_kwp, 1)}</td>
                    <td className="px-5 py-2.5">{pct(d.export_share_pct)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
        <div className="lg:col-span-5">
          <h2 className="text-[1.5rem]">Systems by size</h2>
          <div className="mt-5 rounded-[var(--radius-panel)] border border-rule bg-white p-6">
            <RankBars
              tone="ink"
              rows={data.capacity_distribution.map((c) => ({ label: c.bucket, value: c.consumers }))}
              format={(v) => units(v)}
            />
            <p className="mt-5 text-[0.92rem] text-ink-2">
              Average generation is {units(s.avg_specific_yield_kwh_per_kwp_month, 1)} units per kW each month. Locations well below
              that are worth a shading or maintenance check.
            </p>
          </div>
        </div>
      </section>
    </div>
  )
}
