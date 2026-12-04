import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import type { DiscomOverviewResponse } from '../types/solar'

interface DiscomAnalyticsPageProps {
  discom: DiscomOverviewResponse
}

export function DiscomAnalyticsPage({ discom }: DiscomAnalyticsPageProps) {
  return (
    <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6">
      <div className="border-b border-[#DCDAD2] pb-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <p className="font-mono text-xs font-semibold uppercase tracking-widest text-[#0B4F3A]">
            Utility Grid Planning · TPCODL / TPWODL / TPNODL / TPSODL
          </p>
          <span
            className={`border px-2.5 py-1 font-mono text-[11px] font-semibold uppercase ${
              discom.mode === 'live_dataset'
                ? 'border-[#0B4F3A] bg-[#0B4F3A] text-white'
                : 'border-[#141E1A] bg-[#F5B800] text-[#141E1A]'
            }`}
          >
            {discom.mode === 'live_dataset' ? 'Live Dataset Mode' : 'Demo Mode Sample'}
          </span>
        </div>
        <h1 className="mt-1 font-['Space_Grotesk'] text-3xl font-bold text-[#141E1A]">
          DISCOM Rooftop Solar Analytics
        </h1>
        {discom.demo_notice && (
          <p className="mt-2 border-l-2 border-[#F5B800] bg-[#F7F6F2] px-3 py-2 text-xs text-[#374151]">
            {discom.demo_notice}
          </p>
        )}
      </div>

      <div className="mt-6 grid grid-cols-2 border-y border-[#DCDAD2] bg-white sm:grid-cols-5">
        <div className="p-4">
          <p className="font-mono text-[11px] uppercase text-[#4B5563]">Solar Consumers</p>
          <p className="mt-1 font-['Space_Grotesk'] text-2xl font-bold text-[#141E1A]">
            {discom.summary.total_solar_consumers.toLocaleString('en-IN')}
          </p>
        </div>
        <div className="border-l border-[#DCDAD2] p-4">
          <p className="font-mono text-[11px] uppercase text-[#4B5563]">Installed Capacity</p>
          <p className="mt-1 font-['Space_Grotesk'] text-2xl font-bold text-[#0B4F3A]">
            {discom.summary.total_installed_capacity_kwp.toLocaleString('en-IN')} kWp
          </p>
        </div>
        <div className="border-l border-[#DCDAD2] p-4">
          <p className="font-mono text-[11px] uppercase text-[#4B5563]">Annual Solar Gen</p>
          <p className="mt-1 font-['Space_Grotesk'] text-2xl font-bold text-[#141E1A]">
            {discom.summary.annual_solar_generation_mwh.toLocaleString('en-IN')} MWh
          </p>
        </div>
        <div className="border-l border-[#DCDAD2] p-4">
          <p className="font-mono text-[11px] uppercase text-[#4B5563]">Daytime Grid Export</p>
          <p className="mt-1 font-['Space_Grotesk'] text-2xl font-bold text-[#B45309]">
            {discom.summary.annual_grid_export_mwh.toLocaleString('en-IN')} MWh
          </p>
        </div>
        <div className="border-l border-[#DCDAD2] p-4">
          <p className="font-mono text-[11px] uppercase text-[#4B5563]">Est. Peak Offset</p>
          <p className="mt-1 font-['Space_Grotesk'] text-2xl font-bold text-[#0B4F3A]">
            {discom.summary.estimated_daytime_peak_offset_mw} MW
          </p>
        </div>
      </div>

      <div className="mt-8 grid grid-cols-1 gap-8 lg:grid-cols-2">
        <section className="border border-[#DCDAD2] bg-white p-5">
          <h2 className="mb-3 font-['Space_Grotesk'] text-base font-bold">
            Monthly Aggregate Generation vs Grid Exchange (MWh)
          </h2>
          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={discom.monthly_grid_exchange}>
                <CartesianGrid stroke="#E5E4DF" strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="month" tick={{ fontSize: 11, fill: '#374151' }} />
                <YAxis tick={{ fontSize: 11, fill: '#374151' }} width={52} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: '#FFFFFF',
                    border: '1px solid #141E1A',
                    borderRadius: '0px',
                    fontSize: '12px',
                  }}
                />
                <Legend wrapperStyle={{ fontSize: '12px' }} />
                <Bar dataKey="generation_mwh" name="Solar Gen (MWh)" fill="#0B4F3A" />
                <Bar dataKey="export_mwh" name="Export to Feeder (MWh)" fill="#F5B800" />
                <Bar dataKey="import_mwh" name="Grid Import (MWh)" fill="#64748B" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </section>

        <section className="overflow-x-auto border border-[#DCDAD2] bg-white p-5">
          <h2 className="mb-3 font-['Space_Grotesk'] text-base font-bold">
            Division-Level Rooftop Solar Footprint
          </h2>
          <table className="w-full text-left text-xs">
            <thead className="border-y border-[#DCDAD2] bg-[#F7F6F2] font-mono uppercase text-[#4B5563]">
              <tr>
                <th className="px-3 py-2">Division / Circle</th>
                <th className="px-3 py-2 text-right">Consumers</th>
                <th className="px-3 py-2 text-right">Capacity</th>
                <th className="px-3 py-2 text-right">Avg Yield</th>
                <th className="px-3 py-2 text-right">Export</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#ECEAE3] font-mono tabular-nums">
              {discom.by_division.map((d) => (
                <tr key={d.division}>
                  <td className="px-3 py-2.5 font-sans font-semibold text-[#141E1A]">{d.division}</td>
                  <td className="px-3 py-2.5 text-right">{d.consumers}</td>
                  <td className="px-3 py-2.5 text-right">{d.capacity_kwp} kWp</td>
                  <td className="px-3 py-2.5 text-right text-[#0B4F3A]">{d.avg_yield_kwh_kwp} kWh/kWp</td>
                  <td className="px-3 py-2.5 text-right">{d.export_mwh} MWh</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      </div>
    </div>
  )
}
