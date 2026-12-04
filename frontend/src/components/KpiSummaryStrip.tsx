import type { ScenarioResult, SolarCalculateResponse } from '../types/solar'

export function formatInr(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) return 'N/A'
  return new Intl.NumberFormat('en-IN', {
    style: 'currency',
    currency: 'INR',
    maximumFractionDigits: 0,
  }).format(value)
}

interface KpiSummaryStripProps {
  result: SolarCalculateResponse
  scenario: ScenarioResult
}

export function KpiSummaryStrip({ result, scenario }: KpiSummaryStripProps) {
  const items = [
    {
      label: 'Est. Monthly Generation',
      value: `${scenario.monthly_averages.solar_generation_kwh.toLocaleString('en-IN')} kWh`,
      sub: `${scenario.annual_totals.solar_generation_kwh.toLocaleString('en-IN')} kWh / year`,
      highlight: false,
    },
    {
      label: 'Monthly Savings',
      value: formatInr(scenario.monthly_averages.monthly_savings_inr),
      sub: `Bill: ${formatInr(scenario.monthly_averages.bill_before_solar_inr)} → ${formatInr(scenario.monthly_averages.bill_after_solar_inr)}`,
      highlight: true,
    },
    {
      label: 'Annual Savings (Yr 1)',
      value: formatInr(scenario.annual_totals.annual_savings_inr),
      sub: `25-yr net: ${formatInr(scenario.financials.projection_25_year.cumulative_net_profit_inr)}`,
      highlight: false,
    },
    {
      label: 'Net Investment',
      value: formatInr(scenario.financials.net_investment_inr),
      sub: `Cost ${formatInr(scenario.financials.installation_cost_inr)} − Subsidy ${formatInr(result.subsidy.total_subsidy_inr)}`,
      highlight: false,
    },
    {
      label: 'Eligible Subsidy',
      value: formatInr(result.subsidy.total_subsidy_inr),
      sub: result.subsidy.eligible ? 'PM Surya Ghar CFA' : 'Ineligible (Non-Domestic)',
      highlight: false,
    },
    {
      label: 'Payback Period',
      value:
        scenario.financials.payback_period_years !== null
          ? `${scenario.financials.payback_period_years} yrs`
          : '> 25 yrs',
      sub: `${scenario.label} Scenario`,
      highlight: true,
    },
  ]

  return (
    <div className="grid grid-cols-2 border-y border-[#DCDAD2] bg-white sm:grid-cols-3 lg:grid-cols-6">
      {items.map((item, idx) => (
        <div
          key={item.label}
          className={`p-4 ${idx > 0 ? 'border-t border-[#DCDAD2] sm:border-t-0 sm:border-l' : ''} ${
            item.highlight ? 'bg-[#F7F6F2]' : 'bg-white'
          }`}
        >
          <p className="font-mono text-[11px] uppercase tracking-wider text-[#4B5563]">
            {item.label}
          </p>
          <p className="mt-1.5 font-['Space_Grotesk'] text-xl font-bold tabular-nums text-[#0B4F3A] sm:text-2xl">
            {item.value}
          </p>
          <p className="mt-1 font-mono text-[11px] text-[#374151]">{item.sub}</p>
        </div>
      ))}
    </div>
  )
}
