import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import type { MonthlyBreakdownRow, YearlyCashflowRow } from '../types/solar'
import { formatInr } from './KpiSummaryStrip'

const MONTH_NAMES = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']

export function MonthlyGenerationChart({ rows }: { rows: MonthlyBreakdownRow[] }) {
  const data = rows.map((r, i) => ({
    month: MONTH_NAMES[i] ?? r.bill_month,
    Generation: r.solar_generation_kwh,
    SelfConsumed: r.self_consumption_kwh,
    Exported: r.export_units_kwh,
    GridImport: r.import_units_kwh,
  }))

  return (
    <div className="h-72 w-full">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={{ top: 10, right: 16, left: 0, bottom: 0 }}>
          <CartesianGrid stroke="#E5E4DF" strokeDasharray="3 3" vertical={false} />
          <XAxis dataKey="month" tick={{ fontSize: 11, fill: '#374151' }} />
          <YAxis tick={{ fontSize: 11, fill: '#374151' }} unit=" kWh" width={62} />
          <Tooltip
            contentStyle={{
              backgroundColor: '#FFFFFF',
              border: '1px solid #141E1A',
              borderRadius: '0px',
              fontSize: '12px',
            }}
          />
          <Legend wrapperStyle={{ fontSize: '12px' }} />
          <Bar dataKey="SelfConsumed" stackId="solar" name="Self-Consumed" fill="#0B4F3A" />
          <Bar dataKey="Exported" stackId="solar" name="Grid Export" fill="#F5B800" />
          <Bar dataKey="GridImport" name="Grid Import" fill="#64748B" />
        </BarChart>
      </ResponsiveContainer>
    </div>
  )
}

export function MonthlyBillComparisonChart({ rows }: { rows: MonthlyBreakdownRow[] }) {
  const data = rows.map((r, i) => ({
    month: MONTH_NAMES[i] ?? r.bill_month,
    BeforeSolar: r.bill_before_solar_inr,
    AfterSolar: r.bill_after_solar_inr,
  }))

  return (
    <div className="h-72 w-full">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={{ top: 10, right: 16, left: 4, bottom: 0 }}>
          <CartesianGrid stroke="#E5E4DF" strokeDasharray="3 3" vertical={false} />
          <XAxis dataKey="month" tick={{ fontSize: 11, fill: '#374151' }} />
          <YAxis tick={{ fontSize: 11, fill: '#374151' }} tickFormatter={(v) => `₹${v}`} width={62} />
          <Tooltip
            formatter={(val: number) => formatInr(val)}
            contentStyle={{
              backgroundColor: '#FFFFFF',
              border: '1px solid #141E1A',
              borderRadius: '0px',
              fontSize: '12px',
            }}
          />
          <Legend wrapperStyle={{ fontSize: '12px' }} />
          <Bar dataKey="BeforeSolar" name="Bill Before Solar (₹)" fill="#94A3B8" />
          <Bar dataKey="AfterSolar" name="Bill After Solar (₹)" fill="#0B4F3A" />
        </BarChart>
      </ResponsiveContainer>
    </div>
  )
}

export function FinancialProjectionChart({ rows }: { rows: YearlyCashflowRow[] }) {
  return (
    <div className="h-72 w-full">
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={rows} margin={{ top: 10, right: 16, left: 8, bottom: 0 }}>
          <CartesianGrid stroke="#E5E4DF" strokeDasharray="3 3" vertical={false} />
          <XAxis dataKey="year" tick={{ fontSize: 11, fill: '#374151' }} tickFormatter={(y) => `Y${y}`} />
          <YAxis
            tick={{ fontSize: 11, fill: '#374151' }}
            tickFormatter={(v) => `₹${Math.round(v / 1000)}k`}
            width={62}
          />
          <Tooltip
            formatter={(val: number) => formatInr(val)}
            labelFormatter={(y) => `Year ${y}`}
            contentStyle={{
              backgroundColor: '#FFFFFF',
              border: '1px solid #141E1A',
              borderRadius: '0px',
              fontSize: '12px',
            }}
          />
          <Legend wrapperStyle={{ fontSize: '12px' }} />
          <ReferenceLine y={0} stroke="#141E1A" strokeDasharray="4 4" />
          <Line
            type="monotone"
            dataKey="cumulative_net_cashflow_inr"
            name="Cumulative Net Cashflow"
            stroke="#0B4F3A"
            strokeWidth={2.5}
            dot={{ r: 2.5, fill: '#0B4F3A' }}
          />
          <Line
            type="monotone"
            dataKey="gross_bill_savings_inr"
            name="Annual Gross Savings"
            stroke="#D97706"
            strokeWidth={2}
            dot={false}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  )
}
