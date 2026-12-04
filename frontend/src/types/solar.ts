export type PageId =
  | 'landing'
  | 'dashboard'
  | 'calculator'
  | 'generation'
  | 'financials'
  | 'subsidy'
  | 'locations'
  | 'reports'
  | 'discom'
  | 'methodology'

export type ScenarioKey = 'conservative' | 'expected' | 'optimistic'

export interface HealthResponse {
  status: string
  app_name: string
  environment: string
  python_version: string
  raw_data_dir: string
  raw_files_detected: string[]
  models_dir: string
  model_files_detected: string[]
}

export interface SolarCalculateRequest {
  location: string
  monthly_consumption_kwh?: number
  monthly_bill_inr?: number
  consumer_category: 'Domestic' | 'Commercial'
  tariff_code?: string
  sanctioned_load_kw: number
  phase: '1-Phase' | '3-Phase'
  proposed_capacity_kw: number
  available_roof_area_sqft?: number
  apply_digital_rebate?: boolean
  apply_ebill_rebate?: boolean
}

export interface MonthlyBreakdownRow {
  bill_month: string
  month_index: number
  solar_generation_kwh: number
  gross_consumption_kwh: number
  self_consumption_kwh: number
  import_units_kwh: number
  export_units_kwh: number
  bill_before_solar_inr: number
  bill_after_solar_inr: number
  monthly_savings_inr: number
  net_billed_units_kwh: number
  carried_credit_kwh: number
}

export interface YearlyCashflowRow {
  year: number
  generation_kwh: number
  gross_bill_savings_inr: number
  om_cost_inr: number
  inverter_replacement_inr: number
  net_cashflow_inr: number
  cumulative_net_cashflow_inr: number
}

export interface HorizonProjection {
  horizon_years: number
  total_generation_kwh: number
  gross_bill_savings_inr: number
  total_om_and_replacement_inr: number
  cumulative_net_profit_inr: number
  roi_pct: number | null
}

export interface ScenarioResult {
  label: string
  monthly_averages: {
    solar_generation_kwh: number
    self_consumption_kwh: number
    grid_import_kwh: number
    grid_export_kwh: number
    bill_before_solar_inr: number
    bill_after_solar_inr: number
    monthly_savings_inr: number
  }
  annual_totals: {
    solar_generation_kwh: number
    self_consumption_kwh: number
    grid_import_kwh: number
    grid_export_kwh: number
    bill_before_solar_inr: number
    bill_after_solar_inr: number
    annual_savings_inr: number
    year_end_lapsed_credit_kwh: number
  }
  financials: {
    installation_cost_inr: number
    assumed_cost_per_kwp_inr: number
    eligible_subsidy_inr: number
    net_investment_inr: number
    payback_period_years: number | null
    irr_pct: number | null
    lcoe_inr_per_kwh: number | null
    projection_10_year: HorizonProjection
    projection_25_year: HorizonProjection
    yearly_cashflows: YearlyCashflowRow[]
  }
  monthly_breakdown: MonthlyBreakdownRow[]
  scenario_assumptions: Record<string, number | string>
}

export interface ShapDriver {
  feature: string
  value: string
  shap_impact: number
}

export interface SolarCalculateResponse {
  inputs_resolved: {
    location: string
    consumer_category: string
    tariff_plan_key: string
    tariff_display_name: string
    sanctioned_load_kw: number
    phase: string
    proposed_capacity_kw: number
    available_roof_area_sqft: number | null
    roof_area_max_capacity_kw: number | null
    recommended_capacity_kw: number
    monthly_consumption_kwh: number
    consumption_input_mode: string
    generation_source: string
  }
  subsidy: {
    eligible: boolean
    scheme_name: string
    eligibility_reason: string
    central_cfa_inr: number
    state_subsidy_inr: number
    total_subsidy_inr: number
    breakdown: Record<string, number>
  }
  scenarios: Record<ScenarioKey, ScenarioResult>
  warnings: string[]
  shap_drivers: ShapDriver[]
  verified_rules: {
    tariff_config_version: string
    tariff_effective_from: string
    tariff_sources: string[]
    subsidy_config_version: string
    subsidy_sources: string[]
    technical_feasibility_study_waived: boolean
  }
  assumptions: {
    assumptions_config_version: string
    note: string
    sources: string[]
    roof_area_sqft_per_kwp: number
    generation_source: string
  }
}

export interface TariffSlab {
  min_kwh: number
  max_kwh: number | null
  rate_inr_per_kwh: number
}

export interface TariffPlan {
  display_name: string
  consumer_category: string
  fixed_charge_per_kw_month_inr: number
  electricity_duty_rate: number
  digital_payment_rebate_rate: number
  ebill_rebate_inr: number
  slabs: TariffSlab[]
}

export interface RulesResponse {
  verified_rules: {
    tariffs: {
      version: string
      effective_from: string
      jurisdiction: string
      sources: string[]
      net_metering_rules: {
        max_capacity_kw: number
        capped_by_sanctioned_load: boolean
        technical_feasibility_waiver_up_to_kw: number
        single_phase_typical_max_kw: number
        surplus_carry_forward_within_year: boolean
        year_end_surplus_lapses: boolean
      }
      tariffs: Record<string, TariffPlan>
    }
    subsidy: {
      version: string
      scheme_name: string
      sources: string[]
      eligible_consumer_categories: string[]
      state_additional_subsidy_inr: number
      cfa_slabs: {
        tier1_max_kw: number
        tier1_rate_inr_per_kw: number
        tier2_max_kw: number
        tier2_rate_inr_per_kw: number
        max_subsidy_inr: number
      }
      mnre_consumption_sizing_guide: Array<{
        min_kwh: number
        max_kwh: number | null
        recommended_range_kw: [number, number]
      }>
    }
  }
  assumptions: {
    version: string
    note: string
    sources: string[]
    roof_area_sqft_per_kwp: number
    baseline_annual_yield_kwh_per_kwp: number
    monthly_yield_weights: Record<string, number>
    location_yield_multipliers: Record<string, number>
    default_self_consumption_ratio: Record<string, number>
    turnkey_cost_per_kwp_inr: Record<string, number>
  }
  supported_locations: string[]
}

export interface DiscomOverviewResponse {
  mode: 'live_dataset' | 'demo'
  demo_notice: string | null
  summary: {
    total_solar_consumers: number
    total_installed_capacity_kwp: number
    annual_solar_generation_mwh: number
    annual_grid_export_mwh: number
    estimated_daytime_peak_offset_mw: number
  }
  by_division: Array<{
    division: string
    consumers: number
    capacity_kwp: number
    avg_yield_kwh_kwp: number
    export_mwh: number
  }>
  monthly_grid_exchange: Array<{
    month: string
    generation_mwh: number
    export_mwh: number
    import_mwh: number
  }>
}
