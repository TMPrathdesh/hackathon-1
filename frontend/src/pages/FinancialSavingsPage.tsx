import type { ScenarioKey, SolarCalculateResponse } from '../types/solar'
import { formatInr } from '../components/KpiSummaryStrip'
import {
  FinancialProjectionChart,
  MonthlyBillComparisonChart,
} from '../components/ScenarioCharts'

interface FinancialSavingsPageProps {
  result: SolarCalculateResponse
  scenarioKey: ScenarioKey
  onScenarioChange: (key: ScenarioKey) => void
}

export function FinancialSavingsPage({
  result,
  scenarioKey,
  onScenarioChange,
}: FinancialSavingsPageProps) {
  const scenario = result.scenarios[scenarioKey]

  return (
    <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6">
      <div className="flex flex-wrap items-end justify-between gap-4 border-b border-[#DCDAD2] pb-5">
        <div>
          <p className="font-mono text-xs font-semibold uppercase tracking-widest text-[#0B4F3A]">
            10-Year & 25-Year Financial Modeling
          </p>
          <h1 className="mt-1 font-['Space_Grotesk'] text-3xl font-bold text-[#141E1A]">
            Financial Savings Analysis
          </h1>
        </div>
        <div className="flex gap-2">
          {(['conservative', 'expected', 'optimistic'] as ScenarioKey[]).map((key) => (
            <button
              key={key}
              type="button"
              onClick={() => onScenarioChange(key)}
              className={`border px-3 py-1.5 text-xs font-semibold capitalize ${
                scenarioKey === key
                  ? 'border-[#0B4F3A] bg-[#0B4F3A] text-white'
                  : 'border-[#DCDAD2] bg-white text-[#141E1A]'
              }`}
            >
              {key}
            </button>
          ))}
        </div>
      </div>

      {/* Scenario Comparison Table */}
      <div className="mt-6 overflow-x-auto border border-[#DCDAD2] bg-white">
        <table className="w-full text-left text-xs">
          <thead className="border-b border-[#DCDAD2] bg-[#F7F6F2] font-mono uppercase text-[#4B5563]">
            <tr>
              <th className="px-4 py-3">Scenario</th>
              <th className="px-4 py-3 text-right">Turnkey Cost</th>
              <th className="px-4 py-3 text-right">Eligible Subsidy</th>
              <th className="px-4 py-3 text-right">Net Investment</th>
              <th className="px-4 py-3 text-right">Yr 1 Savings</th>
              <th className="px-4 py-3 text-right">Payback</th>
              <th className="px-4 py-3 text-right">25-Yr IRR</th>
              <th className="px-4 py-3 text-right">Solar LCOE</th>
              <th className="px-4 py-3 text-right">10-Yr Net Profit</th>
              <th className="px-4 py-3 text-right">25-Yr Net Profit</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#ECEAE3] font-mono tabular-nums">
            {(['conservative', 'expected', 'optimistic'] as ScenarioKey[]).map((key) => {
              const sc = result.scenarios[key]
              const active = key === scenarioKey
              return (
                <tr key={key} className={active ? 'bg-[#F7F6F2] font-semibold' : ''}>
                  <td className="px-4 py-3 font-sans">{sc.label}</td>
                  <td className="px-4 py-3 text-right">{formatInr(sc.financials.installation_cost_inr)}</td>
                  <td className="px-4 py-3 text-right text-[#0B4F3A]">
                    {formatInr(sc.financials.eligible_subsidy_inr)}
                  </td>
                  <td className="px-4 py-3 text-right">{formatInr(sc.financials.net_investment_inr)}</td>
                  <td className="px-4 py-3 text-right">{formatInr(sc.annual_totals.annual_savings_inr)}</td>
                  <td className="px-4 py-3 text-right">
                    {sc.financials.payback_period_years !== null
                      ? `${sc.financials.payback_period_years} yrs`
                      : '>25 yrs'}
                  </td>
                  <td className="px-4 py-3 text-right">
                    {sc.financials.irr_pct !== null ? `${sc.financials.irr_pct}%` : 'N/A'}
                  </td>
                  <td className="px-4 py-3 text-right">
                    {sc.financials.lcoe_inr_per_kwh !== null
                      ? `₹${sc.financials.lcoe_inr_per_kwh}/u`
                      : 'N/A'}
                  </td>
                  <td className="px-4 py-3 text-right">
                    {formatInr(sc.financials.projection_10_year.cumulative_net_profit_inr)}
                  </td>
                  <td className="px-4 py-3 text-right text-[#0B4F3A]">
                    {formatInr(sc.financials.projection_25_year.cumulative_net_profit_inr)}
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>

      <div className="mt-6 grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="border border-[#DCDAD2] bg-white p-5">
          <h2 className="mb-3 font-['Space_Grotesk'] text-base font-bold">
            25-Year Cumulative Cashflow ({scenario.label})
          </h2>
          <FinancialProjectionChart rows={scenario.financials.yearly_cashflows} />
        </div>
        <div className="border border-[#DCDAD2] bg-white p-5">
          <h2 className="mb-3 font-['Space_Grotesk'] text-base font-bold">
            Monthly Bill Before vs After Solar ({scenario.label})
          </h2>
          <MonthlyBillComparisonChart rows={scenario.monthly_breakdown} />
        </div>
      </div>

      <div className="mt-8 overflow-x-auto border border-[#DCDAD2] bg-white">
        <table className="w-full text-left text-xs">
          <thead className="border-b border-[#DCDAD2] bg-[#F7F6F2] font-mono uppercase text-[#4B5563]">
            <tr>
              <th className="px-3 py-2.5">Year</th>
              <th className="px-3 py-2.5 text-right">Gen (kWh)</th>
              <th className="px-3 py-2.5 text-right">Gross Savings</th>
              <th className="px-3 py-2.5 text-right">O&amp;M</th>
              <th className="px-3 py-2.5 text-right">Inverter</th>
              <th className="px-3 py-2.5 text-right">Net Cashflow</th>
              <th className="px-3 py-2.5 text-right">Cumulative</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#ECEAE3] font-mono tabular-nums">
            {scenario.financials.yearly_cashflows.map((row) => (
              <tr key={row.year}>
                <td className="px-3 py-2 font-semibold">Year {row.year}</td>
                <td className="px-3 py-2 text-right">{row.generation_kwh.toLocaleString('en-IN')}</td>
                <td className="px-3 py-2 text-right">{formatInr(row.gross_bill_savings_inr)}</td>
                <td className="px-3 py-2 text-right">{formatInr(row.om_cost_inr)}</td>
                <td className="px-3 py-2 text-right">{formatInr(row.inverter_replacement_inr)}</td>
                <td className="px-3 py-2 text-right">{formatInr(row.net_cashflow_inr)}</td>
                <td
                  className={`px-3 py-2 text-right font-semibold ${
                    row.cumulative_net_cashflow_inr >= 0 ? 'text-[#0B4F3A]' : 'text-[#B91C1C]'
                  }`}
                >
                  {formatInr(row.cumulative_net_cashflow_inr)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
