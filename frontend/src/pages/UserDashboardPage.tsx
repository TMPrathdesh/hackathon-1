import type { PageId, ScenarioKey, SolarCalculateResponse } from '../types/solar'
import { formatInr, KpiSummaryStrip } from '../components/KpiSummaryStrip'
import {
  FinancialProjectionChart,
  MonthlyGenerationChart,
} from '../components/ScenarioCharts'

interface UserDashboardPageProps {
  result: SolarCalculateResponse
  scenarioKey: ScenarioKey
  onScenarioChange: (key: ScenarioKey) => void
  onNavigate: (page: PageId) => void
}

export function UserDashboardPage({
  result,
  scenarioKey,
  onScenarioChange,
  onNavigate,
}: UserDashboardPageProps) {
  const scenario = result.scenarios[scenarioKey]

  return (
    <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6">
      <div className="flex flex-wrap items-end justify-between gap-4 pb-6">
        <div>
          <p className="font-mono text-xs font-semibold uppercase tracking-widest text-[#0B4F3A]">
            Consumer Workspace · {result.inputs_resolved.location}
          </p>
          <h1 className="mt-1 font-['Space_Grotesk'] text-3xl font-bold text-[#141E1A]">
            {result.inputs_resolved.proposed_capacity_kw} kWp Rooftop Solar Assessment
          </h1>
          <p className="mt-1 text-sm text-[#4B5563]">
            {result.inputs_resolved.tariff_display_name} · Sanctioned Load{' '}
            {result.inputs_resolved.sanctioned_load_kw} kW ({result.inputs_resolved.phase}) · Base
            Consumption {result.inputs_resolved.monthly_consumption_kwh} kWh/mo
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {(['conservative', 'expected', 'optimistic'] as ScenarioKey[]).map((key) => (
            <button
              key={key}
              type="button"
              onClick={() => onScenarioChange(key)}
              className={`border px-3 py-1.5 text-xs font-semibold capitalize ${
                scenarioKey === key
                  ? 'border-[#0B4F3A] bg-[#0B4F3A] text-white'
                  : 'border-[#DCDAD2] bg-white text-[#141E1A] hover:bg-[#F7F6F2]'
              }`}
            >
              {key}
            </button>
          ))}
          <button
            type="button"
            onClick={() => onNavigate('calculator')}
            className="border border-[#141E1A] bg-[#F5B800] px-3 py-1.5 text-xs font-semibold text-[#141E1A]"
          >
            Edit Inputs
          </button>
        </div>
      </div>

      <KpiSummaryStrip result={result} scenario={scenario} />

      {result.warnings.length > 0 && (
        <div className="mt-6 border border-[#B45309] bg-[#FEF3C7] p-4 text-sm text-[#78350F]">
          <p className="font-semibold">Regulatory & Site Checks</p>
          <ul className="mt-1 list-disc space-y-1 pl-5">
            {result.warnings.map((w) => (
              <li key={w}>{w}</li>
            ))}
          </ul>
        </div>
      )}

      <div className="mt-8 grid grid-cols-1 gap-8 lg:grid-cols-2">
        <section className="border border-[#DCDAD2] bg-white p-5">
          <div className="mb-4 flex items-baseline justify-between">
            <h2 className="font-['Space_Grotesk'] text-lg font-bold text-[#141E1A]">
              Monthly Solar Balance (kWh)
            </h2>
            <button
              type="button"
              onClick={() => onNavigate('generation')}
              className="font-mono text-xs font-semibold text-[#0B4F3A] hover:underline"
            >
              View Generation Analysis →
            </button>
          </div>
          <MonthlyGenerationChart rows={scenario.monthly_breakdown} />
        </section>

        <section className="border border-[#DCDAD2] bg-white p-5">
          <div className="mb-4 flex items-baseline justify-between">
            <h2 className="font-['Space_Grotesk'] text-lg font-bold text-[#141E1A]">
              25-Year Cumulative Net Cashflow (₹)
            </h2>
            <button
              type="button"
              onClick={() => onNavigate('financials')}
              className="font-mono text-xs font-semibold text-[#0B4F3A] hover:underline"
            >
              View 10/25-Yr Ledger →
            </button>
          </div>
          <FinancialProjectionChart rows={scenario.financials.yearly_cashflows} />
        </section>
      </div>

      <div className="mt-8 grid grid-cols-1 gap-8 border-t border-[#DCDAD2] pt-8 lg:grid-cols-12">
        <div className="lg:col-span-6">
          <h2 className="font-['Space_Grotesk'] text-lg font-bold text-[#141E1A]">
            Sizing & Regulatory Summary
          </h2>
          <dl className="mt-4 divide-y divide-[#DCDAD2] border-y border-[#DCDAD2] text-sm">
            <div className="flex justify-between py-2.5">
              <dt className="text-[#4B5563]">Recommended Capacity</dt>
              <dd className="font-mono font-semibold text-[#141E1A]">
                {result.inputs_resolved.recommended_capacity_kw} kWp
              </dd>
            </div>
            <div className="flex justify-between py-2.5">
              <dt className="text-[#4B5563]">Technical Feasibility Waiver (&le;10 kW)</dt>
              <dd className="font-mono font-semibold text-[#0B4F3A]">
                {result.verified_rules.technical_feasibility_study_waived ? 'Waived (Auto-Approved)' : 'Study Required'}
              </dd>
            </div>
            <div className="flex justify-between py-2.5">
              <dt className="text-[#4B5563]">10-Year Net Profit / ROI</dt>
              <dd className="font-mono font-semibold text-[#141E1A]">
                {formatInr(scenario.financials.projection_10_year.cumulative_net_profit_inr)} (
                {scenario.financials.projection_10_year.roi_pct ?? 'N/A'}%)
              </dd>
            </div>
            <div className="flex justify-between py-2.5">
              <dt className="text-[#4B5563]">Generation Source</dt>
              <dd className="font-mono text-xs text-[#374151]">
                {result.inputs_resolved.generation_source}
              </dd>
            </div>
          </dl>
        </div>

        <div className="lg:col-span-6">
          <h2 className="font-['Space_Grotesk'] text-lg font-bold text-[#141E1A]">
            Next Steps on Odisha Portal
          </h2>
          <ol className="mt-4 space-y-2.5 text-sm text-[#374151]">
            <li className="border-l-2 border-[#0B4F3A] pl-3">
              1. Register consumer number on <strong>pmsuryaghar.gov.in</strong> selecting your Odisha DISCOM.
            </li>
            <li className="border-l-2 border-[#F5B800] pl-3">
              2. Select an MNRE-empanelled vendor and verify turnkey pricing near{' '}
              <span className="font-mono">{formatInr(scenario.financials.assumed_cost_per_kwp_inr)}/kWp</span>.
            </li>
            <li className="border-l-2 border-[#0B4F3A] pl-3">
              3. Complete net-meter inspection and submit bank details for{' '}
              <span className="font-mono">{formatInr(result.subsidy.total_subsidy_inr)}</span> DBT credit.
            </li>
          </ol>
          <div className="mt-4 flex gap-3">
            <button
              type="button"
              onClick={() => onNavigate('reports')}
              className="bg-[#0B4F3A] px-4 py-2 text-xs font-semibold text-white hover:bg-[#073829]"
            >
              Export Consumer Report
            </button>
            <button
              type="button"
              onClick={() => onNavigate('subsidy')}
              className="border border-[#DCDAD2] bg-white px-4 py-2 text-xs font-semibold text-[#141E1A] hover:bg-[#F7F6F2]"
            >
              Subsidy Guidelines
            </button>
          </div>
        </div>
      </div>
    </div>
  )
}
