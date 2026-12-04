import type { ScenarioKey, SolarCalculateResponse } from '../types/solar'
import { formatInr } from '../components/KpiSummaryStrip'

interface ConsumerReportsPageProps {
  result: SolarCalculateResponse
  scenarioKey: ScenarioKey
  isDemoMode: boolean
}

export function ConsumerReportsPage({
  result,
  scenarioKey,
  isDemoMode,
}: ConsumerReportsPageProps) {
  const scenario = result.scenarios[scenarioKey]

  const handleDownloadJson = () => {
    const blob = new Blob([JSON.stringify(result, null, 2)], { type: 'application/json' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `suryasetu-report-${result.inputs_resolved.location.toLowerCase()}.json`
    a.click()
    URL.revokeObjectURL(url)
  }

  return (
    <div className="mx-auto max-w-5xl px-4 py-8 sm:px-6">
      <div className="no-print mb-6 flex flex-wrap items-center justify-between gap-3 border-b border-[#DCDAD2] pb-4">
        <div>
          <p className="font-mono text-xs font-semibold uppercase tracking-widest text-[#0B4F3A]">
            Consumer Assessment Sheet
          </p>
          <h1 className="mt-1 font-['Space_Grotesk'] text-3xl font-bold text-[#141E1A]">
            Consumer Solar Report
          </h1>
        </div>
        <div className="flex gap-2">
          <button
            type="button"
            onClick={() => window.print()}
            className="bg-[#0B4F3A] px-4 py-2 text-xs font-semibold text-white hover:bg-[#073829]"
          >
            Print / Save PDF
          </button>
          <button
            type="button"
            onClick={handleDownloadJson}
            className="border border-[#141E1A] bg-white px-4 py-2 text-xs font-semibold text-[#141E1A] hover:bg-[#F7F6F2]"
          >
            Export JSON
          </button>
        </div>
      </div>

      <article className="border border-[#141E1A] bg-white p-8">
        <header className="flex flex-wrap items-start justify-between gap-4 border-b border-[#DCDAD2] pb-6">
          <div>
            <p className="font-mono text-xs font-bold uppercase text-[#0B4F3A]">
              SuryaSetu · Odisha Rooftop Solar Intelligence
            </p>
            <h2 className="mt-1 font-['Space_Grotesk'] text-2xl font-bold text-[#141E1A]">
              {result.inputs_resolved.proposed_capacity_kw} kWp Net-Metering Feasibility Report
            </h2>
            <p className="mt-1 text-xs text-[#4B5563]">
              Location: {result.inputs_resolved.location} · Tariff:{' '}
              {result.inputs_resolved.tariff_display_name} · Scenario: {scenario.label}
              {isDemoMode ? ' · [DEMO MODE SAMPLE]' : ''}
            </p>
          </div>
          <div className="text-right font-mono text-xs text-[#4B5563]">
            <p>Tariff v{result.verified_rules.tariff_config_version}</p>
            <p>Subsidy v{result.verified_rules.subsidy_config_version}</p>
          </div>
        </header>

        <section className="mt-6 grid grid-cols-2 gap-4 border-b border-[#DCDAD2] pb-6 sm:grid-cols-4">
          <div>
            <p className="font-mono text-[11px] uppercase text-[#4B5563]">Annual Generation</p>
            <p className="mt-1 font-mono text-lg font-bold text-[#0B4F3A]">
              {scenario.annual_totals.solar_generation_kwh.toLocaleString('en-IN')} kWh
            </p>
          </div>
          <div>
            <p className="font-mono text-[11px] uppercase text-[#4B5563]">Monthly Savings</p>
            <p className="mt-1 font-mono text-lg font-bold text-[#141E1A]">
              {formatInr(scenario.monthly_averages.monthly_savings_inr)}
            </p>
          </div>
          <div>
            <p className="font-mono text-[11px] uppercase text-[#4B5563]">Net Investment</p>
            <p className="mt-1 font-mono text-lg font-bold text-[#141E1A]">
              {formatInr(scenario.financials.net_investment_inr)}
            </p>
          </div>
          <div>
            <p className="font-mono text-[11px] uppercase text-[#4B5563]">Payback / 25-Yr Net</p>
            <p className="mt-1 font-mono text-lg font-bold text-[#0B4F3A]">
              {scenario.financials.payback_period_years ?? '>25'} yrs ·{' '}
              {formatInr(scenario.financials.projection_25_year.cumulative_net_profit_inr)}
            </p>
          </div>
        </section>

        <section className="mt-6">
          <h3 className="font-['Space_Grotesk'] text-base font-bold text-[#141E1A]">
            12-Month Net-Metering Energy &amp; Billing Ledger
          </h3>
          <div className="mt-3 overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-y border-[#DCDAD2] bg-[#F7F6F2] font-mono uppercase text-[#4B5563]">
                <tr>
                  <th className="px-2 py-2">Month</th>
                  <th className="px-2 py-2 text-right">Solar Gen</th>
                  <th className="px-2 py-2 text-right">Import</th>
                  <th className="px-2 py-2 text-right">Export</th>
                  <th className="px-2 py-2 text-right">Before Solar</th>
                  <th className="px-2 py-2 text-right">After Solar</th>
                  <th className="px-2 py-2 text-right">Savings</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#ECEAE3] font-mono tabular-nums">
                {scenario.monthly_breakdown.map((row) => (
                  <tr key={row.bill_month}>
                    <td className="px-2 py-1.5">{row.bill_month}</td>
                    <td className="px-2 py-1.5 text-right">{row.solar_generation_kwh} kWh</td>
                    <td className="px-2 py-1.5 text-right">{row.import_units_kwh} kWh</td>
                    <td className="px-2 py-1.5 text-right">{row.export_units_kwh} kWh</td>
                    <td className="px-2 py-1.5 text-right">{formatInr(row.bill_before_solar_inr)}</td>
                    <td className="px-2 py-1.5 text-right">{formatInr(row.bill_after_solar_inr)}</td>
                    <td className="px-2 py-1.5 text-right font-semibold text-[#0B4F3A]">
                      {formatInr(row.monthly_savings_inr)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>

        <footer className="mt-6 border-t border-[#DCDAD2] pt-4 text-[11px] text-[#4B5563]">
          <p>
            <strong>Verified Rules:</strong> {result.verified_rules.tariff_sources.join(' · ')}
          </p>
          <p className="mt-1">
            <strong>Assumptions:</strong> {result.assumptions.note}
          </p>
        </footer>
      </article>
    </div>
  )
}
