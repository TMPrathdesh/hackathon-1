import type { RulesResponse } from '../types/solar'

export function MethodologyPage({ rules }: { rules: RulesResponse }) {
  return (
    <div className="mx-auto max-w-5xl px-4 py-8 sm:px-6">
      <div className="border-b border-[#DCDAD2] pb-5">
        <p className="font-mono text-xs font-semibold uppercase tracking-widest text-[#0B4F3A]">
          Engineering &amp; Regulatory Methodology
        </p>
        <h1 className="mt-1 font-['Space_Grotesk'] text-3xl font-bold text-[#141E1A]">
          About SuryaSetu &amp; Modeling Architecture
        </h1>
      </div>

      <div className="mt-8 space-y-8 text-sm leading-relaxed text-[#374151]">
        <section className="border-b border-[#DCDAD2] pb-6">
          <h2 className="font-['Space_Grotesk'] text-xl font-bold text-[#141E1A]">
            1. Dual-Mode Machine Learning Architecture
          </h2>
          <p className="mt-2">
            SuryaSetu separates offline evaluation from live consumer advisory so no post-solar
            leakage occurs:
          </p>
          <ul className="mt-3 list-disc space-y-1.5 pl-5">
            <li>
              <strong>Pipeline A (Audit Prediction):</strong> Evaluates held-out consumer-months
              using the portal test features (including import and export meter readings) and tests
              the metering conservation identity{' '}
              <code className="bg-[#F7F6F2] px-1.5 py-0.5 font-mono text-xs">
                Solar Gen − Gross Cons = Export − Import
              </code>
              .
            </li>
            <li>
              <strong>Pipeline B (Prospective Simulation):</strong> Predicts monthly specific yield
              (kWh/kWp with P10/P50/P90 uncertainty bounds) and self-consumption ratio strictly from
              pre-solar consumption, location, tariff, phase, sanctioned load, and candidate
              capacity.
            </li>
          </ul>
        </section>

        <section className="border-b border-[#DCDAD2] pb-6">
          <h2 className="font-['Space_Grotesk'] text-xl font-bold text-[#141E1A]">
            2. Deterministic Billing &amp; Subsidy Engine
          </h2>
          <p className="mt-2">
            All OERC tariff slab billing, ₹-to-kWh bill inversion, monthly net-metering credit
            carry-forward, and PM Surya Ghar CFA calculations execute deterministically in FastAPI
            using versioned JSON policy files—never via an LLM.
          </p>
        </section>

        <section className="grid grid-cols-1 gap-6 md:grid-cols-2">
          <div className="border border-[#DCDAD2] bg-[#F7F6F2] p-5">
            <h3 className="font-mono text-xs font-bold uppercase text-[#0B4F3A]">
              Verified Statutory Sources
            </h3>
            <ul className="mt-2 list-disc space-y-1 pl-4 text-xs">
              {rules.verified_rules.tariffs.sources.map((s) => (
                <li key={s}>{s}</li>
              ))}
              {rules.verified_rules.subsidy.sources.map((s) => (
                <li key={s}>{s}</li>
              ))}
            </ul>
          </div>

          <div className="border border-[#DCDAD2] bg-white p-5">
            <h3 className="font-mono text-xs font-bold uppercase text-[#4B5563]">
              Explicit Assumptions &amp; Limitations
            </h3>
            <p className="mt-2 text-xs">{rules.assumptions.note}</p>
            <ul className="mt-2 list-disc space-y-1 pl-4 text-xs">
              {rules.assumptions.sources.map((s) => (
                <li key={s}>{s}</li>
              ))}
              <li>Roof tilt, azimuth, shading, and inverter sizing losses are not directly measured.</li>
            </ul>
          </div>
        </section>
      </div>
    </div>
  )
}
