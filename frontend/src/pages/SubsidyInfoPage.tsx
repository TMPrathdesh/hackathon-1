import type { PageId, RulesResponse } from '../types/solar'
import { formatInr } from '../components/KpiSummaryStrip'

interface SubsidyInfoPageProps {
  rules: RulesResponse
  onNavigate: (page: PageId) => void
}

export function SubsidyInfoPage({ rules, onNavigate }: SubsidyInfoPageProps) {
  const { subsidy, tariffs } = rules.verified_rules
  const cfa = subsidy.cfa_slabs

  const exampleCapacities = [1, 2, 2.5, 3, 5].map((kw) => {
    const t1 = Math.min(kw, cfa.tier1_max_kw) * cfa.tier1_rate_inr_per_kw
    const t2 = Math.max(0, Math.min(kw, cfa.tier2_max_kw) - cfa.tier1_max_kw) * cfa.tier2_rate_inr_per_kw
    return { kw, cfa: Math.min(cfa.max_subsidy_inr, t1 + t2) }
  })

  return (
    <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6">
      <div className="border-b border-[#DCDAD2] pb-5">
        <p className="font-mono text-xs font-semibold uppercase tracking-widest text-[#0B4F3A]">
          Verified Central & Odisha Policy Rules · v{subsidy.version}
        </p>
        <h1 className="mt-1 font-['Space_Grotesk'] text-3xl font-bold text-[#141E1A]">
          {subsidy.scheme_name} &amp; OERC Guidelines
        </h1>
      </div>

      <div className="mt-8 grid grid-cols-1 gap-8 lg:grid-cols-12">
        <div className="space-y-6 lg:col-span-7">
          <section className="border border-[#DCDAD2] bg-white p-5">
            <h2 className="font-['Space_Grotesk'] text-lg font-bold text-[#141E1A]">
              PM Surya Ghar CFA Schedule (Residential Only)
            </h2>
            <table className="mt-4 w-full text-left text-xs">
              <thead className="border-b border-[#DCDAD2] bg-[#F7F6F2] font-mono uppercase text-[#4B5563]">
                <tr>
                  <th className="px-3 py-2">Plant Capacity</th>
                  <th className="px-3 py-2 text-right">Central CFA Subsidy</th>
                  <th className="px-3 py-2 text-right">Odisha State Cash Subsidy</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#ECEAE3] font-mono tabular-nums">
                {exampleCapacities.map((row) => (
                  <tr key={row.kw}>
                    <td className="px-3 py-2.5 font-semibold">{row.kw} kWp</td>
                    <td className="px-3 py-2.5 text-right text-[#0B4F3A] font-semibold">
                      {formatInr(row.cfa)}
                    </td>
                    <td className="px-3 py-2.5 text-right">{formatInr(subsidy.state_additional_subsidy_inr)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <p className="mt-3 text-xs text-[#4B5563]">
              Commercial, industrial, and non-domestic consumers receive ₹0 CFA under PM Surya Ghar.
            </p>
          </section>

          <section className="border border-[#DCDAD2] bg-white p-5">
            <h2 className="font-['Space_Grotesk'] text-lg font-bold text-[#141E1A]">
              OERC Retail Tariff Slabs ({tariffs.effective_from})
            </h2>
            <div className="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-2">
              {Object.entries(tariffs.tariffs).map(([key, plan]) => (
                <div key={key} className="border border-[#DCDAD2] bg-[#F7F6F2] p-4 text-xs">
                  <p className="font-['Space_Grotesk'] text-sm font-bold text-[#141E1A]">
                    {plan.display_name}
                  </p>
                  <p className="mt-1 font-mono text-[#4B5563]">
                    Fixed: ₹{plan.fixed_charge_per_kw_month_inr}/kW/mo · Duty:{' '}
                    {Math.round(plan.electricity_duty_rate * 100)}%
                  </p>
                  <ul className="mt-2 space-y-1 font-mono text-[#141E1A]">
                    {plan.slabs.map((s) => (
                      <li key={`${s.min_kwh}-${s.max_kwh}`} className="flex justify-between">
                        <span>{s.max_kwh ? `${s.min_kwh}–${s.max_kwh} kWh` : `>${s.min_kwh} kWh`}</span>
                        <span>₹{s.rate_inr_per_kwh.toFixed(2)}/u</span>
                      </li>
                    ))}
                  </ul>
                </div>
              ))}
            </div>
          </section>
        </div>

        <aside className="space-y-6 lg:col-span-5">
          <div className="border border-[#0B4F3A] bg-[#F7F6F2] p-5">
            <h2 className="font-['Space_Grotesk'] text-lg font-bold text-[#0B4F3A]">
              Odisha Application Workflow
            </h2>
            <ol className="mt-3 space-y-2.5 text-xs leading-relaxed text-[#141E1A]">
              <li>1. Register at <strong>pmsuryaghar.gov.in</strong> with your Odisha DISCOM consumer number.</li>
              <li>
                2. Feasibility study is waived for systems up to{' '}
                <strong>{tariffs.net_metering_rules.technical_feasibility_waiver_up_to_kw} kW</strong>.
              </li>
              <li>3. Ensure proposed capacity &le; sanctioned load (or apply for load enhancement).</li>
              <li>4. Install via MNRE-empanelled vendor, complete bi-directional net metering inspection.</li>
              <li>5. Receive DBT subsidy directly into your verified bank account.</li>
            </ol>
            <button
              type="button"
              onClick={() => onNavigate('calculator')}
              className="mt-5 w-full bg-[#0B4F3A] px-4 py-2.5 text-xs font-semibold text-white hover:bg-[#073829]"
            >
              Check Your Exact Subsidy in Calculator
            </button>
          </div>
        </aside>
      </div>
    </div>
  )
}
