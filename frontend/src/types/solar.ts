export type Route =
  | { name: 'home' }
  | { name: 'plan'; query: PlanQuery }
  | { name: 'apply' }
  | { name: 'discom' }
  | { name: 'method' }

export type ScenarioKey = 'conservative' | 'expected' | 'optimistic'
export type Connection = 'Domestic' | 'Commercial'
export type InputMode = 'bill' | 'units'

/** Everything needed to rebuild a plan, kept in the URL so plans can be shared. */
export interface PlanQuery {
  city: string
  mode: InputMode
  amount: number
  load: number
  connection: Connection
  phase: '1-Phase' | '3-Phase'
  roof?: number
  size?: number
}

export interface SolarCalculateRequest {
  location: string
  monthly_consumption_kwh?: number
  monthly_bill_inr?: number
  consumer_category: Connection
  sanctioned_load_kw: number
  phase: '1-Phase' | '3-Phase'
  proposed_capacity_kw?: number
  available_roof_area_sqft?: number
}

export interface MonthlyRow {
  bill_month: string
  month_label: string
  solar_generation_kwh: number
  gross_consumption_kwh: number
  self_consumption_kwh: number
  import_units_kwh: number
  export_units_kwh: number
  month_index: number
  bill_before_solar_inr: number
  bill_after_solar_inr: number
  monthly_savings_inr: number
  net_billed_units_kwh: number
  carried_credit_kwh: number
}

export interface CashflowRow {
  year: number
  generation_kwh: number
  gross_bill_savings_inr: number
  om_cost_inr: number
  inverter_replacement_inr: number
  net_cashflow_inr: number
  cumulative_net_cashflow_inr: number
}

export interface Horizon {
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
    gross_consumption_kwh: number
    self_consumption_kwh: number
    grid_import_kwh: number
    grid_export_kwh: number
    bill_before_solar_inr: number
    bill_after_solar_inr: number
    annual_savings_inr: number
    year_end_lapsed_credit_kwh: number
    year_end_surplus_kwh: number
    year_end_surplus_compensation_inr: number
    generation_to_consumption_pct: number | null
  }
  financials: {
    installation_cost_inr: number
    assumed_cost_per_kwp_inr: number
    eligible_subsidy_inr: number
    net_investment_inr: number
    payback_period_years: number | null
    irr_pct: number | null
    npv_inr: number
    discount_rate: number
    lcoe_inr_per_kwh: number | null
    projection_10_year: Horizon
    projection_25_year: Horizon
    yearly_cashflows: CashflowRow[]
  }
  environment: {
    co2_avoided_tonnes_year1: number
    co2_avoided_tonnes_25y: number
    emission_factor_kg_per_kwh: number
  }
  monthly_breakdown: MonthlyRow[]
  scenario_assumptions: Record<string, number | string>
}

export interface SizingOption {
  capacity_kw: number
  installation_cost_inr: number
  subsidy_inr: number
  net_investment_inr: number
  annual_generation_kwh: number
  generation_to_consumption_pct: number
  annual_savings_inr: number
  avg_bill_after_inr: number
  lapsed_credit_kwh: number
  payback_period_years: number | null
  irr_pct: number | null
  npv_inr: number
  within_sanctioned_load: boolean
  within_roof: boolean
  is_recommended: boolean
  is_proposed: boolean
}

export interface ShapDriver {
  feature: string
  value: string
  shap_impact: number
}

export interface ModelCard {
  trained_at: string
  data_source: string
  is_synthetic: boolean
  warning: string | null
  split_strategy: string
  rows: Record<string, number | string>
  selection_metric: string
  audit_pipeline: {
    solar_generation_model: string
    solar_generation_val: Metrics
    solar_generation_test: Metrics | null
    solar_generation_baseline_val: Metrics
    solar_generation_baseline_test?: Metrics | null
    gross_consumption_model: string
    conservation_reconciliation: boolean
  }
  simulation_pipeline: {
    specific_yield_model: string
    generation_val: Metrics
    generation_test: Metrics | null
    generation_baseline_val: Metrics
    generation_baseline_test?: Metrics | null
    self_consumption_ratio_model: string
  }
}

export interface Metrics {
  mae: number
  rmse: number
  r2: number
  wape: number
}

export interface SolarCalculateResponse {
  inputs_resolved: {
    location: string
    location_key: string
    location_label: string
    discom: string | null
    consumer_category: string
    tariff_plan_key: string
    tariff_display_name: string
    sanctioned_load_kw: number
    phase: string
    proposed_capacity_kw: number
    proposed_capacity_given: boolean
    available_roof_area_sqft: number | null
    roof_area_max_capacity_kw: number | null
    max_allowed_capacity_kw: number
    recommended_capacity_kw: number
    monthly_consumption_kwh: number
    consumption_input_mode: string
    generation_source: string
    settlement_period: string
  }
  recommendation: {
    capacity_kw: number
    binding_constraint: string
    reason: string
    objective: string
    expected: {
      net_investment_inr: number
      annual_savings_inr: number
      payback_period_years: number | null
      npv_inr: number
      generation_to_consumption_pct: number
    }
  }
  sizing_options: SizingOption[]
  headline: {
    capacity_kw: number
    bill_before_inr: number
    bill_after_inr: number
    monthly_savings_inr: number
    net_investment_inr: number
    payback_period_years: number | null
    npv_inr: number
    profit_25y_inr: number
    co2_avoided_tonnes_25y: number
  }
  subsidy: {
    eligible: boolean
    scheme_name: string
    eligibility_reason: string
    central_cfa_inr: number
    state_subsidy_inr: number
    state_programme_name: string
    total_subsidy_inr: number
    scheme_end_date: string
    breakdown: Record<string, number>
  }
  ula_option: {
    name: string
    eligible: boolean
    capacity_kw: number
    consumer_upfront_inr: number
    note: string
    reason?: string
    annual_savings_inr?: number
    payback_period_years?: number | null
    npv_inr?: number
  }
  scenarios: Record<ScenarioKey, ScenarioResult>
  warnings: string[]
  notices: string[]
  shap_drivers: ShapDriver[]
  model_info: {
    generation_source: string
    generation_source_label: string
    ml_model_used: boolean
    training_data_source: string | null
    is_synthetic_training_data: boolean
    model_names: Record<string, string>
    shap_target: string | null
    model_card: ModelCard | null
  }
  verified_rules: {
    tariff_config_version: string
    tariff_effective_from: string
    tariff_sources: string[]
    subsidy_config_version: string
    subsidy_sources: string[]
    technical_feasibility_study_waived: boolean
    settlement_period_start_month: number
    annual_generation_cap_pct: number
    year_end_surplus_compensation_inr_per_kwh: number
  }
  assumptions: {
    assumptions_config_version: string
    note: string
    sources: string[]
    roof_area_sqft_per_kwp: number
    generation_source: string
    yield_source: string
    discount_rate: number
    grid_emission_factor_kg_per_kwh: number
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

export interface Slabs {
  tier1_max_kw: number
  tier1_rate_inr_per_kw: number
  tier2_max_kw: number
  tier2_rate_inr_per_kw: number
  max_subsidy_inr: number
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
        min_capacity_kw: number
        capped_by_sanctioned_load: boolean
        technical_feasibility_waiver_up_to_kw: number
        single_phase_typical_max_kw: number
        settlement_period_start_month: number
        surplus_carry_forward_within_year: boolean
        year_end_surplus_lapses: boolean
        year_end_surplus_compensation_inr_per_kwh: number
        annual_generation_cap_pct_of_consumption: number
      }
      tariffs: Record<string, TariffPlan>
    }
    subsidy: {
      version: string
      scheme_name: string
      scheme_end_date: string
      scheme_end_note: string
      sources: string[]
      eligible_consumer_categories: string[]
      cfa_slabs: Slabs
      state_slabs: Slabs & { programme_name: string }
      ula_option: {
        name: string
        capacity_kw: number
        consumer_upfront_inr: number
        eligible_max_sanctioned_load_kw: number
        note: string
      }
    }
  }
  assumptions: {
    version: string
    note: string
    sources: string[]
    roof_area_sqft_per_kwp: number
    baseline_annual_yield_kwh_per_kwp: number
    location_meta: Record<string, { label: string; discom: string; lat: number; lon: number }>
    turnkey_cost_per_kwp_inr: Record<string, number>
    finance: { discount_rate: number; grid_emission_factor_kg_per_kwh: number; grid_emission_factor_source: string }
    scenarios: Record<ScenarioKey, Record<string, number | string>>
  }
  supported_locations: string[]
  yield_source: string
}

export interface LocationsResponse {
  yield_source: string
  locations: Array<{
    key: string
    label: string
    discom: string | null
    lat: number | null
    lon: number | null
    monthly_yield_kwh_per_kwp: number[]
    annual_yield_kwh_per_kwp: number
  }>
}

export interface DiscomOverviewResponse {
  mode: 'live_dataset' | 'synthetic_dataset' | 'demo'
  demo_notice: string | null
  data_notice: string | null
  summary: {
    total_solar_consumers: number
    total_installed_capacity_kwp: number
    annual_solar_generation_mwh: number
    annual_grid_export_mwh: number
    export_share_pct: number
    net_exporter_bill_share_pct: number
    estimated_daytime_peak_offset_mw: number
    avg_specific_yield_kwh_per_kwp_month: number
  }
  by_division: Array<{
    division: string
    consumers: number
    capacity_kwp: number
    avg_yield_kwh_kwp: number
    export_mwh: number
    export_share_pct: number
  }>
  monthly_grid_exchange: Array<{
    month: string
    label: string
    generation_mwh: number
    export_mwh: number
    import_mwh: number
    self_consumption_mwh: number
  }>
  capacity_distribution: Array<{ bucket: string; consumers: number }>
}

export interface ModelCardResponse {
  available: boolean
  model_card: ModelCard | null
}

/** Where a piece of data came from, shown to the user so nothing is passed off as live. */
export type DataOrigin = 'live' | 'sample'
