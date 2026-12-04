import type {
  DiscomOverviewResponse,
  HealthResponse,
  RulesResponse,
  ScenarioKey,
  ScenarioResult,
  SolarCalculateRequest,
  SolarCalculateResponse,
} from '../types/solar'

async function fetchJson<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, init)
  if (!res.ok) {
    let detail = `HTTP ${res.status}`
    try {
      const body = await res.json()
      if (body?.detail) {
        detail = typeof body.detail === 'string' ? body.detail : JSON.stringify(body.detail)
      }
    } catch {
      // keep HTTP status string
    }
    throw new Error(detail)
  }
  return res.json() as Promise<T>
}

export const solarApi = {
  getHealth: () => fetchJson<HealthResponse>('/health'),
  getRules: () => fetchJson<RulesResponse>('/api/v1/solar/rules'),
  getDiscomOverview: () => fetchJson<DiscomOverviewResponse>('/api/v1/solar/discom-overview'),
  calculateSolar: (payload: SolarCalculateRequest) =>
    fetchJson<SolarCalculateResponse>('/api/v1/solar/calculate', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
}

// Clearly labeled illustrative Demo Mode payload (used ONLY when user activates Demo Mode or backend is offline)
function makeDemoScenario(
  label: string,
  genMult: number,
  costTotal: number,
  subsidy: number,
  monthlySavings: number,
  payback: number,
): ScenarioResult {
  const weights = [0.082, 0.085, 0.101, 0.103, 0.104, 0.075, 0.064, 0.066, 0.073, 0.084, 0.083, 0.08]
  const annualGen = Math.round(4320 * genMult)
  const netInv = Math.max(0, costTotal - subsidy)
  const monthlyRows = weights.map((w, idx) => {
    const gen = Math.round(annualGen * w)
    const selfCons = Math.round(gen * 0.42)
    const exp = Math.max(0, gen - selfCons)
    const imp = Math.max(0, 300 - selfCons)
    return {
      bill_month: `2026-${String(idx + 1).padStart(2, '0')}`,
      month_index: idx + 1,
      solar_generation_kwh: gen,
      gross_consumption_kwh: 300,
      self_consumption_kwh: selfCons,
      import_units_kwh: imp,
      export_units_kwh: exp,
      bill_before_solar_inr: 1536.8,
      bill_after_solar_inr: Math.max(60, Math.round(1536.8 - monthlySavings)),
      monthly_savings_inr: monthlySavings,
      net_billed_units_kwh: Math.max(0, imp - exp),
      carried_credit_kwh: 0,
    }
  })

  let cum = -netInv
  const cashflows = Array.from({ length: 25 }, (_, i) => {
    const year = i + 1
    const grossSav = Math.round(monthlySavings * 12 * Math.pow(1.03, i) * Math.pow(0.995, i))
    const om = Math.round(2250 * Math.pow(1.03, i))
    const inv = year === 13 ? 19500 : 0
    const net = grossSav - om - inv
    cum += net
    return {
      year,
      generation_kwh: Math.round(annualGen * Math.pow(0.995, i)),
      gross_bill_savings_inr: grossSav,
      om_cost_inr: om,
      inverter_replacement_inr: inv,
      net_cashflow_inr: net,
      cumulative_net_cashflow_inr: cum,
    }
  })

  return {
    label,
    monthly_averages: {
      solar_generation_kwh: Math.round(annualGen / 12),
      self_consumption_kwh: Math.round((annualGen / 12) * 0.42),
      grid_import_kwh: Math.round(300 - (annualGen / 12) * 0.42),
      grid_export_kwh: Math.round((annualGen / 12) * 0.58),
      bill_before_solar_inr: 1536.8,
      bill_after_solar_inr: Math.max(60, Math.round(1536.8 - monthlySavings)),
      monthly_savings_inr: monthlySavings,
    },
    annual_totals: {
      solar_generation_kwh: annualGen,
      self_consumption_kwh: Math.round(annualGen * 0.42),
      grid_import_kwh: Math.round(3600 - annualGen * 0.42),
      grid_export_kwh: Math.round(annualGen * 0.58),
      bill_before_solar_inr: 18441.6,
      bill_after_solar_inr: Math.max(720, Math.round(18441.6 - monthlySavings * 12)),
      annual_savings_inr: monthlySavings * 12,
      year_end_lapsed_credit_kwh: 0,
    },
    financials: {
      installation_cost_inr: costTotal,
      assumed_cost_per_kwp_inr: Math.round(costTotal / 3),
      eligible_subsidy_inr: subsidy,
      net_investment_inr: netInv,
      payback_period_years: payback,
      irr_pct: label === 'Conservative' ? 14.1 : label === 'Optimistic' ? 25.4 : 20.3,
      lcoe_inr_per_kwh: label === 'Conservative' ? 2.15 : label === 'Optimistic' ? 1.48 : 1.79,
      projection_10_year: {
        horizon_years: 10,
        total_generation_kwh: cashflows.slice(0, 10).reduce((a, b) => a + b.generation_kwh, 0),
        gross_bill_savings_inr: cashflows.slice(0, 10).reduce((a, b) => a + b.gross_bill_savings_inr, 0),
        total_om_and_replacement_inr: cashflows.slice(0, 10).reduce((a, b) => a + b.om_cost_inr, 0),
        cumulative_net_profit_inr: cashflows[9].cumulative_net_cashflow_inr,
        roi_pct: Math.round((cashflows[9].cumulative_net_cashflow_inr / netInv) * 100),
      },
      projection_25_year: {
        horizon_years: 25,
        total_generation_kwh: cashflows.reduce((a, b) => a + b.generation_kwh, 0),
        gross_bill_savings_inr: cashflows.reduce((a, b) => a + b.gross_bill_savings_inr, 0),
        total_om_and_replacement_inr: cashflows.reduce((a, b) => a + b.om_cost_inr + b.inverter_replacement_inr, 0),
        cumulative_net_profit_inr: cashflows[24].cumulative_net_cashflow_inr,
        roi_pct: Math.round((cashflows[24].cumulative_net_cashflow_inr / netInv) * 100),
      },
      yearly_cashflows: cashflows,
    },
    monthly_breakdown: monthlyRows,
    scenario_assumptions: { label },
  }
}

export const DEMO_CALCULATION_RESULT: SolarCalculateResponse = {
  inputs_resolved: {
    location: 'Bhubaneswar',
    consumer_category: 'domestic',
    tariff_plan_key: 'domestic_lt',
    tariff_display_name: 'Domestic LT (Residential)',
    sanctioned_load_kw: 3,
    phase: '1-Phase',
    proposed_capacity_kw: 3,
    available_roof_area_sqft: 350,
    roof_area_max_capacity_kw: 3.5,
    recommended_capacity_kw: 2.5,
    monthly_consumption_kwh: 300,
    consumption_input_mode: 'direct_kwh',
    generation_source: 'demo_mode_sample',
  },
  subsidy: {
    eligible: true,
    scheme_name: 'PM Surya Ghar: Muft Bijli Yojana',
    eligibility_reason:
      'Sample Demo: Residential connection eligible for ₹30,000/kW up to 2 kW + ₹18,000/kW for 3rd kW (capped at ₹78,000).',
    central_cfa_inr: 78000,
    state_subsidy_inr: 0,
    total_subsidy_inr: 78000,
    breakdown: { tier1_inr: 60000, tier2_inr: 18000, cap_inr: 78000 },
  },
  scenarios: {
    conservative: makeDemoScenario('Conservative', 0.88, 184680, 78000, 1290, 7.6),
    expected: makeDemoScenario('Expected', 1.0, 171000, 78000, 1465, 5.4),
    optimistic: makeDemoScenario('Optimistic', 1.1, 160740, 78000, 1474, 4.5),
  } as Record<ScenarioKey, ScenarioResult>,
  warnings: [],
  shap_drivers: [
    { feature: 'installed_capacity', value: '3.0', shap_impact: 142.5 },
    { feature: 'location', value: 'Bhubaneswar', shap_impact: 14.2 },
    { feature: 'month_num', value: '5', shap_impact: 22.8 },
  ],
  verified_rules: {
    tariff_config_version: '2025.26.1',
    tariff_effective_from: '2025-04-01',
    tariff_sources: ['OERC Retail Supply Tariff Order FY 2025-26'],
    subsidy_config_version: '2025.1',
    subsidy_sources: ['MNRE PM Surya Ghar CFA Guidelines'],
    technical_feasibility_study_waived: true,
  },
  assumptions: {
    assumptions_config_version: '1.0.0',
    note: 'Demo Mode sample scenario shown because user enabled Demo Mode or backend is offline.',
    sources: ['Odisha reference solar irradiance & turnkey market ranges'],
    roof_area_sqft_per_kwp: 100,
    generation_source: 'demo_mode_sample',
  },
}

export const DEMO_RULES_FALLBACK: RulesResponse = {
  verified_rules: {
    tariffs: {
      version: '2025.26.1',
      effective_from: '2025-04-01',
      jurisdiction: 'Odisha (TPCODL, TPWODL, TPNODL, TPSODL)',
      sources: ['OERC Retail Supply Tariff Order FY 2025-26'],
      net_metering_rules: {
        max_capacity_kw: 500,
        capped_by_sanctioned_load: true,
        technical_feasibility_waiver_up_to_kw: 10,
        single_phase_typical_max_kw: 5,
        surplus_carry_forward_within_year: true,
        year_end_surplus_lapses: true,
      },
      tariffs: {
        domestic_lt: {
          display_name: 'Domestic LT (Residential)',
          consumer_category: 'domestic',
          fixed_charge_per_kw_month_inr: 20,
          electricity_duty_rate: 0.04,
          digital_payment_rebate_rate: 0.04,
          ebill_rebate_inr: 10,
          slabs: [
            { min_kwh: 0, max_kwh: 50, rate_inr_per_kwh: 2.9 },
            { min_kwh: 50, max_kwh: 200, rate_inr_per_kwh: 4.7 },
            { min_kwh: 200, max_kwh: 400, rate_inr_per_kwh: 5.7 },
            { min_kwh: 400, max_kwh: null, rate_inr_per_kwh: 6.1 },
          ],
        },
        general_purpose_lt: {
          display_name: 'General Purpose LT (<110 kVA / Commercial)',
          consumer_category: 'commercial',
          fixed_charge_per_kw_month_inr: 30,
          electricity_duty_rate: 0.04,
          digital_payment_rebate_rate: 0.04,
          ebill_rebate_inr: 10,
          slabs: [
            { min_kwh: 0, max_kwh: 100, rate_inr_per_kwh: 5.9 },
            { min_kwh: 100, max_kwh: 300, rate_inr_per_kwh: 7.0 },
            { min_kwh: 300, max_kwh: null, rate_inr_per_kwh: 7.6 },
          ],
        },
      },
    },
    subsidy: {
      version: '2025.1',
      scheme_name: 'PM Surya Ghar: Muft Bijli Yojana',
      sources: ['MNRE PM Surya Ghar Guidelines'],
      eligible_consumer_categories: ['domestic'],
      state_additional_subsidy_inr: 0,
      cfa_slabs: {
        tier1_max_kw: 2,
        tier1_rate_inr_per_kw: 30000,
        tier2_max_kw: 3,
        tier2_rate_inr_per_kw: 18000,
        max_subsidy_inr: 78000,
      },
      mnre_consumption_sizing_guide: [
        { min_kwh: 0, max_kwh: 150, recommended_range_kw: [1, 2] },
        { min_kwh: 150, max_kwh: 300, recommended_range_kw: [2, 3] },
        { min_kwh: 300, max_kwh: null, recommended_range_kw: [3, 5] },
      ],
    },
  },
  assumptions: {
    version: '1.0.0',
    note: 'Reference fallback rules shown in Demo Mode while FastAPI backend is offline.',
    sources: ['Odisha reference irradiance & market benchmarks'],
    roof_area_sqft_per_kwp: 100,
    baseline_annual_yield_kwh_per_kwp: 1440,
    monthly_yield_weights: {
      '1': 0.082, '2': 0.085, '3': 0.101, '4': 0.103, '5': 0.104, '6': 0.075,
      '7': 0.064, '8': 0.066, '9': 0.073, '10': 0.084, '11': 0.083, '12': 0.08,
    },
    location_yield_multipliers: {
      angul: 1.02, balasore: 0.97, berhampur: 1.03, bhubaneswar: 1.0, cuttack: 0.99,
      khordha: 1.0, koraput: 1.05, puri: 1.01, rourkela: 1.02, sambalpur: 1.04,
    },
    default_self_consumption_ratio: { domestic: 0.42, commercial: 0.68 },
    turnkey_cost_per_kwp_inr: { up_to_2kw: 62000, '2_to_3kw': 57000, '3_to_5kw': 53000, above_5kw: 49000 },
  },
  supported_locations: [
    'angul', 'balasore', 'berhampur', 'bhubaneswar', 'cuttack',
    'khordha', 'koraput', 'puri', 'rourkela', 'sambalpur',
  ],
}

export const DEMO_DISCOM_FALLBACK: DiscomOverviewResponse = {
  mode: 'demo',
  demo_notice: 'Demo Mode fallback shown because FastAPI backend is currently unreachable.',
  summary: {
    total_solar_consumers: 1100,
    total_installed_capacity_kwp: 3740,
    annual_solar_generation_mwh: 5310.8,
    annual_grid_export_mwh: 2980.4,
    estimated_daytime_peak_offset_mw: 2.65,
  },
  by_division: [
    { division: 'Bhubaneswar (TPCODL)', consumers: 340, capacity_kwp: 1210, avg_yield_kwh_kwp: 121.4, export_mwh: 980.2 },
    { division: 'Cuttack (TPCODL)', consumers: 215, capacity_kwp: 710, avg_yield_kwh_kwp: 118.9, export_mwh: 555.0 },
    { division: 'Sambalpur (TPWODL)', consumers: 165, capacity_kwp: 560, avg_yield_kwh_kwp: 124.8, export_mwh: 462.5 },
    { division: 'Berhampur (TPSODL)', consumers: 150, capacity_kwp: 495, avg_yield_kwh_kwp: 123.5, export_mwh: 401.1 },
    { division: 'Balasore (TPNODL)', consumers: 120, capacity_kwp: 385, avg_yield_kwh_kwp: 115.2, export_mwh: 295.4 },
    { division: 'Rourkela (TPWODL)', consumers: 110, capacity_kwp: 380, avg_yield_kwh_kwp: 121.8, export_mwh: 286.2 },
  ],
  monthly_grid_exchange: [
    { month: 'Jan', generation_mwh: 425, export_mwh: 248, import_mwh: 310 },
    { month: 'Feb', generation_mwh: 442, export_mwh: 260, import_mwh: 295 },
    { month: 'Mar', generation_mwh: 528, export_mwh: 305, import_mwh: 360 },
    { month: 'Apr', generation_mwh: 546, export_mwh: 290, import_mwh: 445 },
    { month: 'May', generation_mwh: 555, export_mwh: 282, import_mwh: 490 },
    { month: 'Jun', generation_mwh: 398, export_mwh: 205, import_mwh: 415 },
    { month: 'Jul', generation_mwh: 340, export_mwh: 172, import_mwh: 385 },
    { month: 'Aug', generation_mwh: 352, export_mwh: 180, import_mwh: 390 },
    { month: 'Sep', generation_mwh: 390, export_mwh: 208, import_mwh: 365 },
    { month: 'Oct', generation_mwh: 448, export_mwh: 265, import_mwh: 325 },
    { month: 'Nov', generation_mwh: 446, export_mwh: 280, import_mwh: 290 },
    { month: 'Dec', generation_mwh: 440, export_mwh: 285, import_mwh: 285 },
  ],
}
