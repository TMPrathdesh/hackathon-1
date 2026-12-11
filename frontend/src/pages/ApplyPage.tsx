import { daysUntil, kw, longDate, rupees } from '../lib/format'
import type { RulesResponse } from '../types/solar'

const STEPS: Array<{ title: string; body: string }> = [
  {
    title: 'Register on the national portal',
    body: 'Go to pmsuryaghar.gov.in, choose Odisha and your DISCOM, and enter the consumer number from your electricity bill with your mobile number and email.',
  },
  {
    title: 'Apply for rooftop solar',
    body: 'Log in with your consumer number and mobile, and fill in the rooftop solar form with the size you want. Your sanctioned load must be at least that size.',
  },
  {
    title: 'Get approval from your DISCOM',
    body: 'Your DISCOM checks the connection and approves the application on the portal. If your load is too low, ask for a load enhancement first.',
  },
  {
    title: 'Choose a registered vendor and install',
    body: 'Pick a vendor registered for your DISCOM on the portal. To get the subsidy the panels must be made in India (DCR modules). Get a written quote before you sign.',
  },
  {
    title: 'Submit details and request the net meter',
    body: 'After installation, upload the plant details on the portal and apply for net metering.',
  },
  {
    title: 'Inspection and commissioning',
    body: 'Your DISCOM installs the net meter and inspects the system. A commissioning certificate is then issued on the portal.',
  },
  {
    title: 'Receive your subsidy',
    body: 'Add your bank account on the portal. The central subsidy is paid straight to your account, and the Odisha top-up is released under the state scheme.',
  },
]

export function ApplyPage({ rules }: { rules: RulesResponse }) {
  const s = rules.verified_rules.subsidy
  const days = daysUntil(s.scheme_end_date)
  const sizes = [1, 2, 3]
  const tier = (cap: number, sl: typeof s.cfa_slabs) =>
    Math.min(
      sl.max_subsidy_inr,
      Math.min(cap, sl.tier1_max_kw) * sl.tier1_rate_inr_per_kw +
        Math.max(0, Math.min(cap, sl.tier2_max_kw) - sl.tier1_max_kw) * sl.tier2_rate_inr_per_kw,
    )

  return (
    <div className="mx-auto max-w-6xl px-5 pt-10">
      <section className="grid gap-10 lg:grid-cols-12">
        <div className="lg:col-span-7">
          <h1 className="text-[2.5rem] sm:text-[3.2rem]">Subsidy and how to apply</h1>
          <p className="measure mt-5 text-[1.1rem] text-ink-2">
            Homes in Odisha get two subsidies on rooftop solar: central assistance under {s.scheme_name}, and a state top-up
            under the {s.state_slabs.programme_name}. You apply for both through one national portal.
          </p>
          <a
            href="https://pmsuryaghar.gov.in"
            target="_blank"
            rel="noreferrer"
            className="mt-7 inline-flex rounded-full bg-ink px-6 py-3 text-[1.05rem] font-[650] text-white hover:bg-ink-2"
          >
            Open pmsuryaghar.gov.in
          </a>
        </div>
        <aside className="lg:col-span-5">
          <div className="rounded-[var(--radius-panel)] border-2 border-sun bg-white p-6">
            <p className="text-ink-2">Install and submit by</p>
            <p className="wide mt-1 text-[2rem] font-[680] leading-tight">{longDate(s.scheme_end_date)}</p>
            <p className="figure mt-2 text-[1.2rem] text-sun-deep">{days} days from today</p>
            <p className="mt-3 text-[0.95rem] text-ink-2">{s.scheme_end_note}</p>
          </div>
        </aside>
      </section>

      <section aria-labelledby="amounts" className="mt-16">
        <h2 id="amounts" className="text-[1.8rem]">
          How much you get
        </h2>
        <div className="mt-6 overflow-x-auto rounded-[var(--radius-panel)] border border-rule bg-white">
          <table className="w-full min-w-[560px] text-right">
            <thead className="text-[0.9rem] text-ink-2">
              <tr className="border-b border-rule">
                <th scope="col" className="px-5 py-3 text-left font-[560]">System size</th>
                <th scope="col" className="px-4 py-3 font-[560]">Central (PM Surya Ghar)</th>
                <th scope="col" className="px-4 py-3 font-[560]">Odisha top-up</th>
                <th scope="col" className="px-5 py-3 font-[560]">Total</th>
              </tr>
            </thead>
            <tbody className="figure">
              {sizes.map((cap) => {
                const c = tier(cap, s.cfa_slabs)
                const st = tier(cap, s.state_slabs)
                return (
                  <tr key={cap} className="border-b border-rule last:border-0">
                    <th scope="row" className="px-5 py-3 text-left font-[600]">
                      {kw(cap)}
                    </th>
                    <td className="px-4 py-3">{rupees(c)}</td>
                    <td className="px-4 py-3">{rupees(st)}</td>
                    <td className="px-5 py-3 text-[1.1rem]">{rupees(c + st)}</td>
                  </tr>
                )
              })}
              <tr>
                <th scope="row" className="px-5 py-3 text-left font-[600]">
                  Above 3 kW
                </th>
                <td className="px-4 py-3">{rupees(s.cfa_slabs.max_subsidy_inr)}</td>
                <td className="px-4 py-3">{rupees(s.state_slabs.max_subsidy_inr)}</td>
                <td className="px-5 py-3 text-[1.1rem]">{rupees(s.cfa_slabs.max_subsidy_inr + s.state_slabs.max_subsidy_inr)}</td>
              </tr>
            </tbody>
          </table>
        </div>
        <p className="mt-3 text-[0.92rem] text-ink-2">
          Residential connections only. Shops, offices and other non-domestic connections do not get either subsidy.
        </p>
      </section>

      <section aria-labelledby="steps" className="mt-16 grid gap-10 lg:grid-cols-12">
        <div className="lg:col-span-4">
          <h2 id="steps" className="text-[1.8rem]">
            Seven steps from application to subsidy
          </h2>
          <p className="mt-3 text-ink-2">Steps can change. Check the portal for the latest process before you start.</p>
          <div className="mt-6 rounded-[var(--radius-panel)] bg-sun-soft p-5">
            <p className="font-[600]">Keep these ready</p>
            <ul className="mt-2 list-disc space-y-1 pl-5 text-[0.95rem] text-ink-2">
              <li>Your latest electricity bill, for the consumer number and sanctioned load</li>
              <li>A mobile number and an email address</li>
              <li>Your bank account details</li>
              <li>A shadow-free roof, about 100 sq ft for every kW</li>
            </ul>
          </div>
        </div>
        <ol className="space-y-0 lg:col-span-8">
          {STEPS.map((step, i) => (
            <li key={step.title} className="grid grid-cols-[3rem_1fr] gap-4 border-t border-rule py-5 first:border-t-0 first:pt-0">
              <span className="figure flex h-10 w-10 items-center justify-center rounded-full bg-ink text-[1.05rem] text-sun" aria-hidden="true">
                {i + 1}
              </span>
              <div>
                <h3 className="text-[1.2rem]">{step.title}</h3>
                <p className="measure mt-1 text-ink-2">{step.body}</p>
              </div>
            </li>
          ))}
        </ol>
      </section>

      <section aria-labelledby="ula" className="mt-16 rounded-[var(--radius-panel)] border border-rule bg-white p-6 sm:p-8">
        <h2 id="ula" className="text-[1.5rem]">
          On a 1 kW connection? There is a cheaper route.
        </h2>
        <p className="measure mt-3 text-ink-2">
          Odisha's DISCOMs run a {kw(s.ula_option.capacity_kw)} scheme for domestic connections with sanctioned load up to{' '}
          {kw(s.ula_option.eligible_max_sanctioned_load_kw)}. You pay a one-time {rupees(s.ula_option.consumer_upfront_inr)}, and the
          subsidies cover the rest. {s.ula_option.note} Ask your DISCOM about the utility-led aggregation (ULA) scheme.
        </p>
      </section>

      <section className="mt-10">
        <details className="text-[0.92rem] text-ink-2">
          <summary className="cursor-pointer font-[560] text-ink">Sources for these amounts</summary>
          <ul className="mt-3 list-disc space-y-1.5 pl-5">
            {s.sources.map((src) => (
              <li key={src}>{src}</li>
            ))}
          </ul>
        </details>
      </section>
    </div>
  )
}
