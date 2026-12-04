import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import type { RulesResponse } from '../types/solar'

interface LocationsPotentialPageProps {
  rules: RulesResponse
  onSelectLocationForCalculator: (loc: string) => void
}

export function LocationsPotentialPage({
  rules,
  onSelectLocationForCalculator,
}: LocationsPotentialPageProps) {
  const baseAnnual = rules.assumptions.baseline_annual_yield_kwh_per_kwp
  const locationRows = Object.entries(rules.assumptions.location_yield_multipliers)
    .map(([city, mult]) => ({
      city: city.charAt(0).toUpperCase() + city.slice(1),
      slug: city,
      multiplier: mult,
      yieldPerKwpAnnual: Math.round(baseAnnual * mult),
      yieldPerKwpMonthly: Math.round((baseAnnual * mult) / 12),
      est3KwAnnual: Math.round(baseAnnual * mult * 3),
    }))
    .sort((a, b) => b.yieldPerKwpAnnual - a.yieldPerKwpAnnual)

  return (
    <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6">
      <div className="border-b border-[#DCDAD2] pb-5">
        <p className="font-mono text-xs font-semibold uppercase tracking-widest text-[#0B4F3A]">
          Odisha District &amp; Circle Reference Solar Yield
        </p>
        <h1 className="mt-1 font-['Space_Grotesk'] text-3xl font-bold text-[#141E1A]">
          Location-Based Solar Potential
        </h1>
        <p className="mt-1 text-sm text-[#4B5563]">
          Baseline reference yield ({baseAnnual} kWh/kWp/yr state baseline) adjusted by Odisha
          circle irradiance factors from <span className="font-mono">solar_assumptions_v1.json</span>.
        </p>
      </div>

      <div className="mt-6 border border-[#DCDAD2] bg-white p-5">
        <h2 className="mb-3 font-['Space_Grotesk'] text-base font-bold">
          Estimated Annual Specific Yield by Odisha Location (kWh / kWp / year)
        </h2>
        <div className="h-72 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={locationRows} margin={{ top: 10, right: 16, left: 0, bottom: 0 }}>
              <CartesianGrid stroke="#E5E4DF" strokeDasharray="3 3" vertical={false} />
              <XAxis dataKey="city" tick={{ fontSize: 11, fill: '#374151' }} />
              <YAxis domain={[1200, 1600]} tick={{ fontSize: 11, fill: '#374151' }} width={56} />
              <Tooltip
                contentStyle={{
                  backgroundColor: '#FFFFFF',
                  border: '1px solid #141E1A',
                  borderRadius: '0px',
                  fontSize: '12px',
                }}
              />
              <Bar dataKey="yieldPerKwpAnnual" name="Annual Yield (kWh/kWp)" fill="#0B4F3A" />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div className="mt-8 overflow-x-auto border border-[#DCDAD2] bg-white">
        <table className="w-full text-left text-xs">
          <thead className="border-b border-[#DCDAD2] bg-[#F7F6F2] font-mono uppercase text-[#4B5563]">
            <tr>
              <th className="px-4 py-3">Location</th>
              <th className="px-4 py-3 text-right">Irradiance Index</th>
              <th className="px-4 py-3 text-right">Est. Monthly / kWp</th>
              <th className="px-4 py-3 text-right">Est. Annual / kWp</th>
              <th className="px-4 py-3 text-right">3 kWp Annual Gen</th>
              <th className="px-4 py-3 text-right">Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#ECEAE3] font-mono tabular-nums">
            {locationRows.map((row) => (
              <tr key={row.slug}>
                <td className="px-4 py-3 font-sans font-semibold text-[#141E1A]">{row.city}</td>
                <td className="px-4 py-3 text-right">{row.multiplier.toFixed(2)}×</td>
                <td className="px-4 py-3 text-right">{row.yieldPerKwpMonthly} kWh</td>
                <td className="px-4 py-3 text-right font-semibold text-[#0B4F3A]">
                  {row.yieldPerKwpAnnual.toLocaleString('en-IN')} kWh
                </td>
                <td className="px-4 py-3 text-right">{row.est3KwAnnual.toLocaleString('en-IN')} kWh</td>
                <td className="px-4 py-3 text-right">
                  <button
                    type="button"
                    onClick={() => onSelectLocationForCalculator(row.slug)}
                    className="border border-[#0B4F3A] px-2.5 py-1 font-sans text-xs font-semibold text-[#0B4F3A] hover:bg-[#0B4F3A] hover:text-white"
                  >
                    Simulate
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
