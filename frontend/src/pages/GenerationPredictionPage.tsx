import type { ScenarioKey, SolarCalculateResponse } from '../types/solar'
import { MonthlyGenerationChart } from '../components/ScenarioCharts'

interface GenerationPredictionPageProps {
  result: SolarCalculateResponse
  scenarioKey: ScenarioKey
  onScenarioChange: (key: ScenarioKey) => void
}

export function GenerationPredictionPage({
  result,
  scenarioKey,
  onScenarioChange,
}: GenerationPredictionPageProps) {
  const scenario = result.scenarios[scenarioKey]

  return (
    <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6">
      <div className="flex flex-wrap items-end justify-between gap-4 border-b border-[#DCDAD2] pb-5">
        <div>
          <p className="font-mono text-xs font-semibold uppercase tracking-widest text-[#0B4F3A]">
            Energy Yield & Self-Consumption Forecast
          </p>
          <h1 className="mt-1 font-['Space_Grotesk'] text-3xl font-bold text-[#141E1A]">
            Solar Generation Prediction
          </h1>
          <p className="mt-1 text-sm text-[#4B5563]">
            Source: <span className="font-mono">{result.inputs_resolved.generation_source}</span> ·{' '}
            {result.inputs_resolved.proposed_capacity_kw} kWp in {result.inputs_resolved.location}
          </p>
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

      <div className="mt-6 grid grid-cols-2 gap-4 sm:grid-cols-4">
        <div className="border border-[#DCDAD2] p-4">
          <p className="font-mono text-[11px] uppercase text-[#4B5563]">Annual Generation</p>
          <p className="mt-1 font-['Space_Grotesk'] text-2xl font-bold text-[#0B4F3A]">
            {scenario.annual_totals.solar_generation_kwh.toLocaleString('en-IN')} kWh
          </p>
        </div>
        <div className="border border-[#DCDAD2] p-4">
          <p className="font-mono text-[11px] uppercase text-[#4B5563]">Self-Consumed</p>
          <p className="mt-1 font-['Space_Grotesk'] text-2xl font-bold text-[#141E1A]">
            {scenario.annual_totals.self_consumption_kwh.toLocaleString('en-IN')} kWh
          </p>
        </div>
        <div className="border border-[#DCDAD2] p-4">
          <p className="font-mono text-[11px] uppercase text-[#4B5563]">Grid Export</p>
          <p className="mt-1 font-['Space_Grotesk'] text-2xl font-bold text-[#B45309]">
            {scenario.annual_totals.grid_export_kwh.toLocaleString('en-IN')} kWh
          </p>
        </div>
        <div className="border border-[#DCDAD2] p-4">
          <p className="font-mono text-[11px] uppercase text-[#4B5563]">Remaining Grid Import</p>
          <p className="mt-1 font-['Space_Grotesk'] text-2xl font-bold text-[#374151]">
            {scenario.annual_totals.grid_import_kwh.toLocaleString('en-IN')} kWh
          </p>
        </div>
      </div>

      <div className="mt-6 border border-[#DCDAD2] bg-white p-5">
        <h2 className="mb-3 font-['Space_Grotesk'] text-lg font-bold">
          12-Month Generation vs Self-Consumption & Grid Exchange
        </h2>
        <MonthlyGenerationChart rows={scenario.monthly_breakdown} />
      </div>

      <div className="mt-8 grid grid-cols-1 gap-8 lg:grid-cols-12">
        <div className="overflow-x-auto border border-[#DCDAD2] bg-white lg:col-span-8">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-[#DCDAD2] bg-[#F7F6F2] font-mono uppercase text-[#4B5563]">
              <tr>
                <th className="px-3 py-2.5">Month</th>
                <th className="px-3 py-2.5 text-right">Generation</th>
                <th className="px-3 py-2.5 text-right">Self-Use</th>
                <th className="px-3 py-2.5 text-right">Export</th>
                <th className="px-3 py-2.5 text-right">Import</th>
                <th className="px-3 py-2.5 text-right">Carried Credit</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#ECEAE3] font-mono tabular-nums">
              {scenario.monthly_breakdown.map((r) => (
                <tr key={r.bill_month}>
                  <td className="px-3 py-2 font-semibold">{r.bill_month}</td>
                  <td className="px-3 py-2 text-right">{r.solar_generation_kwh} kWh</td>
                  <td className="px-3 py-2 text-right">{r.self_consumption_kwh} kWh</td>
                  <td className="px-3 py-2 text-right">{r.export_units_kwh} kWh</td>
                  <td className="px-3 py-2 text-right">{r.import_units_kwh} kWh</td>
                  <td className="px-3 py-2 text-right">{r.carried_credit_kwh} kWh</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <aside className="border border-[#DCDAD2] bg-[#F7F6F2] p-5 lg:col-span-4">
          <h2 className="font-['Space_Grotesk'] text-base font-bold text-[#141E1A]">
            Model Feature Drivers (SHAP)
          </h2>
          {result.shap_drivers.length > 0 ? (
            <ul className="mt-3 space-y-2.5 text-xs">
              {result.shap_drivers.map((d) => (
                <li key={d.feature} className="border-b border-[#DCDAD2] pb-2">
                  <div className="flex justify-between font-mono">
                    <span className="font-semibold text-[#141E1A]">{d.feature}</span>
                    <span className={d.shap_impact >= 0 ? 'text-[#0B4F3A]' : 'text-[#B91C1C]'}>
                      {d.shap_impact >= 0 ? '+' : ''}
                      {d.shap_impact} kWh
                    </span>
                  </div>
                  <span className="text-[#4B5563]">Input value: {d.value}</span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="mt-2 text-xs text-[#4B5563]">
              SHAP drivers appear automatically once `simulation_pipeline.joblib` is trained on
              `rooftop_solar_monthly`.
            </p>
          )}
        </aside>
      </div>
    </div>
  )
}
