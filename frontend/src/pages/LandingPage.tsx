import type { PageId, RulesResponse } from '../types/solar'
import { SolarGridAbstractArt } from '../components/GeometricArt'

interface LandingPageProps {
  rules: RulesResponse
  onNavigate: (page: PageId) => void
  onStartDemo: () => void
}

const CAPABILITY_ROWS = [
  {
    index: '01',
    title: 'Deterministic OERC Tariff & Net-Metering Engine',
    detail:
      'Computes exact FY 2025–26 Domestic LT and General Purpose LT telescopic slabs, ₹20/₹30 kW fixed charges, 4% Odisha electricity duty, and monthly carry-forward credits without LLM guesswork.',
  },
  {
    index: '02',
    title: 'PM Surya Ghar CFA Eligibility Guardrails',
    detail:
      'Applies official MNRE slabs (₹30,000/kW up to 2 kW, ₹18,000/kW for the 3rd kW, ₹78,000 cap) strictly to residential connections while blocking ineligible commercial subsidies.',
  },
  {
    index: '03',
    title: 'Dual-Mode ML Solar Yield & Self-Consumption Forecasting',
    detail:
      'Separates hidden-test audit reconstruction from prospective consumer simulation—delivering honest P10/Expected/P90 ranges without relying on post-solar meter readings.',
  },
  {
    index: '04',
    title: '25-Year Scenario Cashflows & DISCOM Grid Visibility',
    detail:
      'Compares Conservative, Expected, and Optimistic payback horizons alongside feeder-level daytime export and peak-offset insights for Odisha utilities.',
  },
]

export function LandingPage({ rules, onNavigate, onStartDemo }: LandingPageProps) {
  return (
    <div className="bg-white">
      {/* Architectural Hero */}
      <section className="bg-drafting-grid border-b border-[#DCDAD2]">
        <div className="mx-auto grid max-w-7xl grid-cols-1 items-center gap-10 px-4 py-12 sm:px-6 lg:grid-cols-12 lg:py-16">
          <div className="lg:col-span-7">
            <p className="font-mono text-xs font-semibold uppercase tracking-widest text-[#0B4F3A]">
              Odisha Rooftop Solar Intelligence · {rules.verified_rules.tariffs.jurisdiction}
            </p>
            <h1 className="mt-4 font-['Space_Grotesk'] text-4xl font-bold leading-[1.08] text-[#141E1A] sm:text-5xl">
              Honest rooftop solar math for Odisha homes and utilities.
            </h1>
            <p className="mt-5 max-w-2xl text-base leading-relaxed text-[#374151]">
              SuryaSetu replaces opaque vendor quotes with verified OERC net-metering tariffs,
              official PM Surya Ghar CFA rules, and multi-scenario 25-year financial projections.
            </p>

            <div className="mt-8 flex flex-wrap items-center gap-3">
              <button
                type="button"
                onClick={() => onNavigate('calculator')}
                className="bg-[#0B4F3A] px-6 py-3 text-sm font-semibold text-white transition-colors hover:bg-[#073829] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#0B4F3A]"
              >
                Launch Step-by-Step Calculator
              </button>
              <button
                type="button"
                onClick={onStartDemo}
                className="border border-[#141E1A] bg-[#F5B800] px-5 py-3 text-sm font-semibold text-[#141E1A] transition-colors hover:bg-[#eab308]"
              >
                Explore Demo Dashboard
              </button>
              <button
                type="button"
                onClick={() => onNavigate('discom')}
                className="border border-[#141E1A] bg-white px-5 py-3 text-sm font-semibold text-[#141E1A] hover:bg-[#F7F6F2]"
              >
                DISCOM Grid View
              </button>
            </div>

            <dl className="mt-10 grid grid-cols-3 gap-6 border-t border-[#DCDAD2] pt-6">
              <div>
                <dt className="font-mono text-[11px] uppercase text-[#4B5563]">Tariff Engine</dt>
                <dd className="mt-1 font-['Space_Grotesk'] text-lg font-bold text-[#141E1A]">
                  OERC v{rules.verified_rules.tariffs.version}
                </dd>
              </div>
              <div>
                <dt className="font-mono text-[11px] uppercase text-[#4B5563]">Max Residential CFA</dt>
                <dd className="mt-1 font-['Space_Grotesk'] text-lg font-bold text-[#0B4F3A]">
                  ₹78,000
                </dd>
              </div>
              <div>
                <dt className="font-mono text-[11px] uppercase text-[#4B5563]">Feasibility Waiver</dt>
                <dd className="mt-1 font-['Space_Grotesk'] text-lg font-bold text-[#141E1A]">
                  Up to 10 kW
                </dd>
              </div>
            </dl>
          </div>

          <div className="lg:col-span-5">
            <SolarGridAbstractArt />
          </div>
        </div>
      </section>

      {/* Rule-separated editorial capability list (no cloned 3-col icon cards) */}
      <section className="mx-auto max-w-7xl px-4 py-14 sm:px-6">
        <div className="grid grid-cols-1 gap-8 lg:grid-cols-12">
          <div className="lg:col-span-4">
            <p className="font-mono text-xs font-semibold uppercase tracking-widest text-[#0B4F3A]">
              System Architecture
            </p>
            <h2 className="mt-2 font-['Space_Grotesk'] text-2xl font-bold text-[#141E1A]">
              Built for regulatory precision, not guesswork.
            </h2>
            <p className="mt-3 text-sm leading-relaxed text-[#4B5563]">
              Every bill, subsidy amount, and payback curve separates statutory OERC/MNRE rules
              from transparent market assumptions.
            </p>
          </div>

          <div className="divide-y divide-[#DCDAD2] border-y border-[#DCDAD2] lg:col-span-8">
            {CAPABILITY_ROWS.map((row) => (
              <div key={row.index} className="grid grid-cols-1 gap-3 py-5 sm:grid-cols-12 sm:items-baseline">
                <span className="font-mono text-xs font-semibold text-[#0B4F3A] sm:col-span-1">
                  {row.index}
                </span>
                <h3 className="font-['Space_Grotesk'] text-base font-semibold text-[#141E1A] sm:col-span-4">
                  {row.title}
                </h3>
                <p className="text-sm leading-relaxed text-[#374151] sm:col-span-7">{row.detail}</p>
              </div>
            ))}
          </div>
        </div>
      </section>
    </div>
  )
}
