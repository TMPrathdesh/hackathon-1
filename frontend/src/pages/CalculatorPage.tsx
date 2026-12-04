import { useEffect, useState } from 'react'
import type {
  PageId,
  RulesResponse,
  ScenarioKey,
  SolarCalculateRequest,
  SolarCalculateResponse,
} from '../types/solar'
import { KpiSummaryStrip } from '../components/KpiSummaryStrip'
import {
  FinancialProjectionChart,
  MonthlyBillComparisonChart,
  MonthlyGenerationChart,
} from '../components/ScenarioCharts'

interface CalculatorPageProps {
  rules: RulesResponse
  result: SolarCalculateResponse
  scenarioKey: ScenarioKey
  onScenarioChange: (key: ScenarioKey) => void
  onSubmitCalculation: (payload: SolarCalculateRequest) => Promise<void>
  onNavigate: (page: PageId) => void
  initialLocation?: string
  isCalculating: boolean
  apiError: string | null
}

const STEPS = [
  { num: 1, title: 'Property & Tariff' },
  { num: 2, title: 'Usage & Load' },
  { num: 3, title: 'Capacity & Roof' },
  { num: 4, title: 'Results & Scenarios' },
]

export function CalculatorPage({
  rules,
  result,
  scenarioKey,
  onScenarioChange,
  onSubmitCalculation,
  onNavigate,
  initialLocation,
  isCalculating,
  apiError,
}: CalculatorPageProps) {
  const [step, setStep] = useState<number>(1)
  const [location, setLocation] = useState<string>(initialLocation || 'bhubaneswar')
  const [consumerCategory, setConsumerCategory] = useState<'Domestic' | 'Commercial'>('Domestic')
  const [usageMode, setUsageMode] = useState<'kwh' | 'bill'>('kwh')
  const [monthlyKwh, setMonthlyKwh] = useState<string>('300')
  const [monthlyBill, setMonthlyBill] = useState<string>('1537')
  const [sanctionedLoad, setSanctionedLoad] = useState<string>('3')
  const [phase, setPhase] = useState<'1-Phase' | '3-Phase'>('1-Phase')
  const [proposedCapacity, setProposedCapacity] = useState<string>('3')
  const [roofArea, setRoofArea] = useState<string>('350')
  const [digitalRebate, setDigitalRebate] = useState<boolean>(false)
  const [ebillRebate, setEbillRebate] = useState<boolean>(false)

  useEffect(() => {
    if (initialLocation) {
      setLocation(initialLocation)
    }
  }, [initialLocation])

  const scenario = result.scenarios[scenarioKey]

  const applyRecommendedCapacity = () => {
    const loadVal = Math.max(0.5, Number(sanctionedLoad) || 2)
    const estMonthlyKwh =
      usageMode === 'kwh' ? Math.max(10, Number(monthlyKwh) || 250) : Math.max(50, Number(monthlyBill) || 1200) / 5.2
    const avgMonthlyYield = rules.assumptions.baseline_annual_yield_kwh_per_kwp / 12
    const rawCap = Math.min(loadVal, estMonthlyKwh / Math.max(avgMonthlyYield, 1))
    const roofNum = Number(roofArea)
    const bounded =
      roofArea.trim() !== '' && roofNum > 0
        ? Math.min(rawCap, roofNum / rules.assumptions.roof_area_sqft_per_kwp)
        : rawCap
    const stepped = Math.max(1, Math.round(bounded * 2) / 2)
    setProposedCapacity(String(Math.min(stepped, loadVal)))
  }

  const handleCalculate = async () => {
    const payload: SolarCalculateRequest = {
      location,
      consumer_category: consumerCategory,
      tariff_code: consumerCategory === 'Domestic' ? 'domestic_lt' : 'general_purpose_lt',
      sanctioned_load_kw: Math.max(0.5, Number(sanctionedLoad) || 2),
      phase,
      proposed_capacity_kw: Math.max(0.5, Number(proposedCapacity) || 2),
      apply_digital_rebate: digitalRebate,
      apply_ebill_rebate: ebillRebate,
    }
    if (usageMode === 'kwh') {
      payload.monthly_consumption_kwh = Math.max(10, Number(monthlyKwh) || 250)
    } else {
      payload.monthly_bill_inr = Math.max(50, Number(monthlyBill) || 1200)
    }
    const parsedRoof = Number(roofArea)
    if (roofArea.trim() !== '' && parsedRoof > 0) {
      payload.available_roof_area_sqft = parsedRoof
    }
    await onSubmitCalculation(payload)
    setStep(4)
  }

  return (
    <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6">
      <div className="border-b border-[#DCDAD2] pb-5">
        <p className="font-mono text-xs font-semibold uppercase tracking-widest text-[#0B4F3A]">
          Step-by-Step Solar Feasibility Engine
        </p>
        <h1 className="mt-1 font-['Space_Grotesk'] text-3xl font-bold text-[#141E1A]">
          Odisha Rooftop Solar Calculator
        </h1>
        <p className="mt-1 text-sm text-[#4B5563]">
          Powered by FastAPI deterministic OERC tariff slabs and PM Surya Ghar rules.
        </p>
      </div>

      {/* Stepper bar */}
      <div className="mt-6 grid grid-cols-2 gap-2 sm:grid-cols-4" role="tablist" aria-label="Calculator steps">
        {STEPS.map((s) => {
          const active = step === s.num
          const done = step > s.num
          return (
            <button
              key={s.num}
              type="button"
              role="tab"
              aria-selected={active}
              onClick={() => setStep(s.num)}
              className={`flex items-center gap-2.5 border px-3 py-2.5 text-left text-xs font-semibold transition-colors ${
                active
                  ? 'border-[#0B4F3A] bg-[#0B4F3A] text-white'
                  : done
                    ? 'border-[#0B4F3A] bg-[#F7F6F2] text-[#0B4F3A]'
                    : 'border-[#DCDAD2] bg-white text-[#4B5563] hover:text-[#141E1A]'
              }`}
            >
              <span className="font-mono text-[11px]">0{s.num}</span>
              <span>{s.title}</span>
            </button>
          )
        })}
      </div>

      {apiError && (
        <div role="alert" className="mt-4 border border-[#B91C1C] bg-[#FEF2F2] p-3 text-xs text-[#991B1B]">
          <strong>API Notice:</strong> {apiError}
        </div>
      )}

      {/* Step 1: Property & Tariff */}
      {step === 1 && (
        <div className="mt-6 grid grid-cols-1 gap-8 border border-[#DCDAD2] bg-white p-6 lg:grid-cols-12">
          <div className="space-y-5 lg:col-span-7">
            <div>
              <label htmlFor="calc-location" className="block text-sm font-semibold text-[#141E1A]">
                Odisha Location / Circle
              </label>
              <select
                id="calc-location"
                value={location}
                onChange={(e) => setLocation(e.target.value)}
                className="mt-1.5 w-full border border-[#141E1A] bg-white px-3 py-2.5 text-sm capitalize"
              >
                {rules.supported_locations.map((loc) => (
                  <option key={loc} value={loc}>
                    {loc}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <span className="block text-sm font-semibold text-[#141E1A]">
                Consumer Category & OERC Tariff Plan
              </span>
              <div className="mt-2 grid grid-cols-1 gap-3 sm:grid-cols-2">
                {(['Domestic', 'Commercial'] as const).map((cat) => {
                  const selected = consumerCategory === cat
                  return (
                    <button
                      key={cat}
                      type="button"
                      onClick={() => setConsumerCategory(cat)}
                      className={`border p-4 text-left ${
                        selected
                          ? 'border-[#0B4F3A] bg-[#F7F6F2]'
                          : 'border-[#DCDAD2] bg-white hover:border-[#141E1A]'
                      }`}
                    >
                      <span className="block font-['Space_Grotesk'] text-base font-bold text-[#141E1A]">
                        {cat === 'Domestic' ? 'Domestic LT (Residential)' : 'General Purpose LT (Commercial)'}
                      </span>
                      <span className="mt-1 block text-xs text-[#4B5563]">
                        {cat === 'Domestic'
                          ? 'Slabs ₹2.90–₹6.10/kWh · Eligible for PM Surya Ghar CFA'
                          : 'Slabs ₹5.90–₹7.60/kWh · No residential CFA subsidy'}
                      </span>
                    </button>
                  )
                })}
              </div>
            </div>

            <div className="pt-2">
              <button
                type="button"
                onClick={() => setStep(2)}
                className="bg-[#0B4F3A] px-6 py-2.5 text-sm font-semibold text-white hover:bg-[#073829]"
              >
                Continue to Usage & Load →
              </button>
            </div>
          </div>

          <aside className="border-t border-[#DCDAD2] pt-5 text-xs text-[#374151] lg:col-span-5 lg:border-t-0 lg:border-l lg:pt-0 lg:pl-6">
            <p className="font-mono font-semibold uppercase text-[#0B4F3A]">Verified OERC Rule</p>
            <p className="mt-2 leading-relaxed">
              Odisha DISCOMs (TPCODL, TPWODL, TPNODL, TPSODL) follow unified OERC telescopic retail
              slabs plus 4% electricity duty on energy charges.
            </p>
            <p className="mt-3 leading-relaxed">
              PM Surya Ghar Central Financial Assistance applies strictly to{' '}
              <strong>Domestic</strong> residential connections.
            </p>
          </aside>
        </div>
      )}

      {/* Step 2: Usage & Load */}
      {step === 2 && (
        <div className="mt-6 grid grid-cols-1 gap-8 border border-[#DCDAD2] bg-white p-6 lg:grid-cols-12">
          <div className="space-y-5 lg:col-span-7">
            <div>
              <span className="block text-sm font-semibold text-[#141E1A]">
                How would you like to enter electricity usage?
              </span>
              <div className="mt-2 inline-flex border border-[#141E1A]">
                <button
                  type="button"
                  onClick={() => setUsageMode('kwh')}
                  className={`px-4 py-2 text-xs font-semibold ${
                    usageMode === 'kwh' ? 'bg-[#0B4F3A] text-white' : 'bg-white text-[#141E1A]'
                  }`}
                >
                  Monthly Units (kWh)
                </button>
                <button
                  type="button"
                  onClick={() => setUsageMode('bill')}
                  className={`px-4 py-2 text-xs font-semibold ${
                    usageMode === 'bill' ? 'bg-[#0B4F3A] text-white' : 'bg-white text-[#141E1A]'
                  }`}
                >
                  Monthly Bill (₹)
                </button>
              </div>
            </div>

            {usageMode === 'kwh' ? (
              <div>
                <label htmlFor="calc-kwh" className="block text-sm font-semibold text-[#141E1A]">
                  Average Monthly Consumption (kWh / units)
                </label>
                <input
                  id="calc-kwh"
                  type="number"
                  min={10}
                  max={50000}
                  value={monthlyKwh}
                  onChange={(e) => setMonthlyKwh(e.target.value)}
                  className="mt-1.5 w-full border border-[#141E1A] px-3 py-2.5 font-mono text-sm"
                />
              </div>
            ) : (
              <div>
                <label htmlFor="calc-bill" className="block text-sm font-semibold text-[#141E1A]">
                  Average Monthly Electricity Bill (₹)
                </label>
                <input
                  id="calc-bill"
                  type="number"
                  min={50}
                  max={500000}
                  value={monthlyBill}
                  onChange={(e) => setMonthlyBill(e.target.value)}
                  className="mt-1.5 w-full border border-[#141E1A] px-3 py-2.5 font-mono text-sm"
                />
                <p className="mt-1 text-xs text-[#4B5563]">
                  FastAPI deterministically inverts your ₹ bill into exact kWh using OERC slabs.
                </p>
              </div>
            )}

            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div>
                <label htmlFor="calc-load" className="block text-sm font-semibold text-[#141E1A]">
                  Sanctioned Load (kW)
                </label>
                <input
                  id="calc-load"
                  type="number"
                  step="0.5"
                  min={1}
                  max={500}
                  value={sanctionedLoad}
                  onChange={(e) => setSanctionedLoad(e.target.value)}
                  className="mt-1.5 w-full border border-[#141E1A] px-3 py-2.5 font-mono text-sm"
                />
              </div>

              <div>
                <label htmlFor="calc-phase" className="block text-sm font-semibold text-[#141E1A]">
                  Connection Phase
                </label>
                <select
                  id="calc-phase"
                  value={phase}
                  onChange={(e) => setPhase(e.target.value as '1-Phase' | '3-Phase')}
                  className="mt-1.5 w-full border border-[#141E1A] bg-white px-3 py-2.5 text-sm"
                >
                  <option value="1-Phase">1-Phase (Typical &le; 5 kW)</option>
                  <option value="3-Phase">3-Phase</option>
                </select>
              </div>
            </div>

            <div className="flex flex-wrap gap-6 pt-1 text-xs text-[#374151]">
              <label className="flex items-center gap-2">
                <input
                  type="checkbox"
                  checked={digitalRebate}
                  onChange={(e) => setDigitalRebate(e.target.checked)}
                />
                Apply 4% Digital/Prepaid Rebate
              </label>
              <label className="flex items-center gap-2">
                <input
                  type="checkbox"
                  checked={ebillRebate}
                  onChange={(e) => setEbillRebate(e.target.checked)}
                />
                Apply ₹10 E-Bill Rebate
              </label>
            </div>

            <div className="flex gap-3 pt-2">
              <button
                type="button"
                onClick={() => setStep(1)}
                className="border border-[#DCDAD2] px-4 py-2.5 text-sm font-semibold text-[#141E1A]"
              >
                ← Back
              </button>
              <button
                type="button"
                onClick={() => setStep(3)}
                className="bg-[#0B4F3A] px-6 py-2.5 text-sm font-semibold text-white hover:bg-[#073829]"
              >
                Continue to Sizing & Roof →
              </button>
            </div>
          </div>

          <aside className="border-t border-[#DCDAD2] pt-5 text-xs text-[#374151] lg:col-span-5 lg:border-t-0 lg:border-l lg:pt-0 lg:pl-6">
            <p className="font-mono font-semibold uppercase text-[#0B4F3A]">Sanctioned Load Rule</p>
            <p className="mt-2 leading-relaxed">
              Under OERC net-metering guidelines, proposed solar capacity cannot exceed your
              sanctioned load (or 500 kW). Single-phase connections typically cap at 5 kW.
            </p>
          </aside>
        </div>
      )}

      {/* Step 3: Capacity & Roof */}
      {step === 3 && (
        <div className="mt-6 grid grid-cols-1 gap-8 border border-[#DCDAD2] bg-white p-6 lg:grid-cols-12">
          <div className="space-y-5 lg:col-span-7">
            <div>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <label htmlFor="calc-cap" className="block text-sm font-semibold text-[#141E1A]">
                  Proposed Solar Capacity (kWp)
                </label>
                <button
                  type="button"
                  onClick={applyRecommendedCapacity}
                  className="border border-[#0B4F3A] bg-[#F7F6F2] px-2.5 py-1 font-mono text-[11px] font-semibold text-[#0B4F3A] hover:bg-[#0B4F3A] hover:text-white"
                >
                  Auto-Match to Usage &amp; Load
                </button>
              </div>
              <div className="mt-2 flex items-center gap-4">
                <input
                  id="calc-cap"
                  type="range"
                  min={1}
                  max={20}
                  step={0.5}
                  value={Number(proposedCapacity) || 3}
                  onChange={(e) => setProposedCapacity(e.target.value)}
                  className="w-full accent-[#0B4F3A]"
                />
                <input
                  type="number"
                  min={0.5}
                  max={500}
                  step={0.5}
                  aria-label="Proposed capacity numeric kWp"
                  value={proposedCapacity}
                  onChange={(e) => setProposedCapacity(e.target.value)}
                  className="w-24 border border-[#141E1A] px-3 py-2 font-mono text-sm"
                />
              </div>
            </div>

            <div>
              <label htmlFor="calc-roof" className="block text-sm font-semibold text-[#141E1A]">
                Available Shadow-Free Roof Area (sq ft, optional)
              </label>
              <input
                id="calc-roof"
                type="number"
                min={0}
                placeholder="e.g. 350 (leave blank if unknown)"
                value={roofArea}
                onChange={(e) => setRoofArea(e.target.value)}
                className="mt-1.5 w-full border border-[#141E1A] px-3 py-2.5 font-mono text-sm"
              />
              <p className="mt-1 text-xs text-[#4B5563]">
                Assumes ~{rules.assumptions.roof_area_sqft_per_kwp} sq ft per kWp of rooftop PV array.
              </p>
            </div>

            <div className="flex gap-3 pt-2">
              <button
                type="button"
                onClick={() => setStep(2)}
                className="border border-[#DCDAD2] px-4 py-2.5 text-sm font-semibold text-[#141E1A]"
              >
                ← Back
              </button>
              <button
                type="button"
                disabled={isCalculating}
                onClick={handleCalculate}
                className="bg-[#0B4F3A] px-6 py-2.5 text-sm font-semibold text-white hover:bg-[#073829] disabled:opacity-60"
              >
                {isCalculating ? 'Calculating via FastAPI…' : 'Run Solar & Financial Analysis'}
              </button>
            </div>
          </div>

          <aside className="border-t border-[#DCDAD2] pt-5 text-xs text-[#374151] lg:col-span-5 lg:border-t-0 lg:border-l lg:pt-0 lg:pl-6">
            <p className="font-mono font-semibold uppercase text-[#0B4F3A]">Scenario Modeling</p>
            <p className="mt-2 leading-relaxed">
              The backend evaluates <strong>Conservative</strong>, <strong>Expected</strong>, and{' '}
              <strong>Optimistic</strong> cases simultaneously—incorporating panel degradation,
              tariff escalation, O&amp;M, and inverter replacement over 25 years.
            </p>
          </aside>
        </div>
      )}

      {/* Step 4: Results */}
      {step === 4 && (
        <div className="mt-6 space-y-6">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2">
              {(['conservative', 'expected', 'optimistic'] as ScenarioKey[]).map((key) => (
                <button
                  key={key}
                  type="button"
                  onClick={() => onScenarioChange(key)}
                  className={`border px-3.5 py-1.5 text-xs font-semibold capitalize ${
                    scenarioKey === key
                      ? 'border-[#0B4F3A] bg-[#0B4F3A] text-white'
                      : 'border-[#DCDAD2] bg-white text-[#141E1A]'
                  }`}
                >
                  {key}
                </button>
              ))}
            </div>
            <div className="flex gap-2">
              <button
                type="button"
                onClick={() => setStep(1)}
                className="border border-[#DCDAD2] bg-white px-3 py-1.5 text-xs font-semibold"
              >
                Modify Inputs
              </button>
              <button
                type="button"
                onClick={() => onNavigate('reports')}
                className="border border-[#141E1A] bg-[#F5B800] px-3 py-1.5 text-xs font-semibold text-[#141E1A]"
              >
                Print / Export Report
              </button>
            </div>
          </div>

          <KpiSummaryStrip result={result} scenario={scenario} />

          {result.warnings.length > 0 && (
            <div className="border border-[#B45309] bg-[#FEF3C7] p-4 text-xs text-[#78350F]">
              <strong>Regulatory / Sizing Warnings:</strong>
              <ul className="mt-1 list-disc space-y-1 pl-5">
                {result.warnings.map((w) => (
                  <li key={w}>{w}</li>
                ))}
              </ul>
            </div>
          )}

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <div className="border border-[#DCDAD2] bg-white p-5">
              <h2 className="mb-3 font-['Space_Grotesk'] text-base font-bold">
                Monthly Generation, Export & Import (kWh)
              </h2>
              <MonthlyGenerationChart rows={scenario.monthly_breakdown} />
            </div>
            <div className="border border-[#DCDAD2] bg-white p-5">
              <h2 className="mb-3 font-['Space_Grotesk'] text-base font-bold">
                Monthly Electricity Bill Before vs After Solar (₹)
              </h2>
              <MonthlyBillComparisonChart rows={scenario.monthly_breakdown} />
            </div>
          </div>

          <div className="border border-[#DCDAD2] bg-white p-5">
            <h2 className="mb-3 font-['Space_Grotesk'] text-base font-bold">
              25-Year Cumulative Net Cashflow Projection (₹)
            </h2>
            <FinancialProjectionChart rows={scenario.financials.yearly_cashflows} />
          </div>

          <div className="grid grid-cols-1 gap-6 border-t border-[#DCDAD2] pt-6 text-xs md:grid-cols-2">
            <div>
              <h3 className="font-mono font-semibold uppercase text-[#0B4F3A]">
                Verified Statutory Rules Applied
              </h3>
              <ul className="mt-2 list-disc space-y-1 pl-4 text-[#374151]">
                {result.verified_rules.tariff_sources.map((s) => (
                  <li key={s}>{s}</li>
                ))}
                {result.verified_rules.subsidy_sources.map((s) => (
                  <li key={s}>{s}</li>
                ))}
              </ul>
            </div>
            <div>
              <h3 className="font-mono font-semibold uppercase text-[#4B5563]">
                Explicit Modeling & Cost Assumptions
              </h3>
              <p className="mt-2 text-[#374151]">{result.assumptions.note}</p>
              <ul className="mt-1 list-disc space-y-1 pl-4 text-[#374151]">
                {result.assumptions.sources.map((s) => (
                  <li key={s}>{s}</li>
                ))}
              </ul>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
