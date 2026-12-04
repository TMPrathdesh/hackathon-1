from fastapi.testclient import TestClient

from app.main import app
from app.services.config_loader import load_subsidy_config, load_tariff_config
from app.services.subsidy_engine import calculate_pm_surya_ghar_subsidy
from app.services.tariff_engine import (
    calculate_monthly_bill,
    invert_bill_to_monthly_kwh,
    simulate_annual_net_metering_bills,
)

client = TestClient(app)


def test_oerc_domestic_bill_and_inversion_exact() -> None:
    cfg = load_tariff_config()
    domestic = cfg.tariffs["domestic_lt"]

    bill = calculate_monthly_bill(billed_units_kwh=300.0, sanctioned_load_kw=3.0, tariff_plan=domestic)
    assert bill.energy_charge_inr == 1420.0
    assert bill.fixed_charge_inr == 60.0
    assert bill.electricity_duty_inr == 56.8
    assert bill.total_bill_inr == 1536.8

    inverted = invert_bill_to_monthly_kwh(target_bill_inr=1536.8, sanctioned_load_kw=3.0, tariff_plan=domestic)
    assert abs(inverted - 300.0) < 0.05


def test_oerc_commercial_general_purpose_bill_exact() -> None:
    cfg = load_tariff_config()
    gp = cfg.tariffs["general_purpose_lt"]

    bill = calculate_monthly_bill(billed_units_kwh=350.0, sanctioned_load_kw=5.0, tariff_plan=gp)
    assert bill.energy_charge_inr == 2370.0
    assert bill.fixed_charge_inr == 150.0
    assert bill.electricity_duty_inr == 94.8
    assert bill.total_bill_inr == 2614.8


def test_pm_surya_ghar_subsidy_slabs_and_strict_eligibility() -> None:
    sub_cfg = load_subsidy_config()

    s1 = calculate_pm_surya_ghar_subsidy("domestic", 1.0, sub_cfg)
    assert s1.eligible is True and s1.total_subsidy_inr == 30000.0

    s2 = calculate_pm_surya_ghar_subsidy("domestic", 2.0, sub_cfg)
    assert s2.eligible is True and s2.total_subsidy_inr == 60000.0

    s25 = calculate_pm_surya_ghar_subsidy("domestic", 2.5, sub_cfg)
    assert s25.eligible is True and s25.total_subsidy_inr == 69000.0

    s3 = calculate_pm_surya_ghar_subsidy("domestic", 3.0, sub_cfg)
    assert s3.eligible is True and s3.total_subsidy_inr == 78000.0

    s5 = calculate_pm_surya_ghar_subsidy("domestic", 5.0, sub_cfg)
    assert s5.eligible is True and s5.total_subsidy_inr == 78000.0

    comm = calculate_pm_surya_ghar_subsidy("commercial", 3.0, sub_cfg)
    assert comm.eligible is False
    assert comm.total_subsidy_inr == 0.0


def test_net_metering_carry_forward_and_year_end_lapse() -> None:
    cfg = load_tariff_config()
    domestic = cfg.tariffs["domestic_lt"]

    # 12 months: month 1 exports 100 excess, month 2 imports 60 extra -> uses carried credit
    gross = [200.0] * 12
    imp = [50.0, 110.0] + [100.0] * 10
    exp = [150.0, 50.0] + [100.0] * 10

    sim = simulate_annual_net_metering_bills(
        monthly_gross_consumption_kwh=gross,
        monthly_import_kwh=imp,
        monthly_export_kwh=exp,
        sanctioned_load_kw=2.0,
        tariff_plan=domestic,
        net_metering_rules=cfg.net_metering_rules,
    )
    assert sim["monthly_bills"][0]["net_billed_units_kwh"] == 0.0
    assert sim["monthly_bills"][0]["carried_credit_kwh"] == 100.0
    assert sim["monthly_bills"][1]["net_billed_units_kwh"] == 0.0
    assert sim["monthly_bills"][1]["carried_credit_kwh"] == 40.0
    assert sim["year_end_lapsed_credit_kwh"] == 40.0


def test_solar_rules_and_bill_preview_endpoints() -> None:
    rules_resp = client.get("/api/v1/solar/rules")
    assert rules_resp.status_code == 200
    rules_data = rules_resp.json()
    assert "verified_rules" in rules_data
    assert "assumptions" in rules_data
    assert "bhubaneswar" in rules_data["supported_locations"]

    bill_resp = client.post(
        "/api/v1/solar/bill-preview",
        json={"units_kwh": 300.0, "sanctioned_load_kw": 3.0, "consumer_category": "Domestic"},
    )
    assert bill_resp.status_code == 200
    assert bill_resp.json()["bill"]["total_bill_inr"] == 1536.8


def test_solar_calculate_endpoint_scenarios_and_warnings() -> None:
    payload = {
        "location": "Bhubaneswar",
        "monthly_bill_inr": 1536.8,
        "consumer_category": "Domestic",
        "sanctioned_load_kw": 3.0,
        "phase": "1-Phase",
        "proposed_capacity_kw": 3.0,
        "available_roof_area_sqft": 350.0,
    }
    resp = client.post("/api/v1/solar/calculate", json=payload)
    assert resp.status_code == 200
    data = resp.json()

    assert data["inputs_resolved"]["consumption_input_mode"] == "inverted_from_oerc_bill"
    assert abs(data["inputs_resolved"]["monthly_consumption_kwh"] - 300.0) < 0.1
    assert data["subsidy"]["eligible"] is True
    assert data["subsidy"]["total_subsidy_inr"] == 78000.0
    assert data["verified_rules"]["technical_feasibility_study_waived"] is True

    con = data["scenarios"]["conservative"]
    exp = data["scenarios"]["expected"]
    opt = data["scenarios"]["optimistic"]
    assert con["annual_totals"]["solar_generation_kwh"] < exp["annual_totals"]["solar_generation_kwh"]
    assert exp["annual_totals"]["solar_generation_kwh"] < opt["annual_totals"]["solar_generation_kwh"]
    assert len(exp["financials"]["yearly_cashflows"]) == 25
    assert exp["financials"]["projection_10_year"]["horizon_years"] == 10
    assert exp["financials"]["projection_25_year"]["horizon_years"] == 25
    assert exp["financials"]["payback_period_years"] is not None
    assert exp["financials"]["irr_pct"] is not None and exp["financials"]["irr_pct"] > 5.0
    assert exp["financials"]["lcoe_inr_per_kwh"] is not None and exp["financials"]["lcoe_inr_per_kwh"] > 0.0

    # Test warnings when capacity exceeds load, phase, and roof area + commercial ineligibility
    warn_resp = client.post(
        "/api/v1/solar/calculate",
        json={
            "location": "Cuttack",
            "monthly_consumption_kwh": 600.0,
            "consumer_category": "Commercial",
            "sanctioned_load_kw": 4.0,
            "phase": "1-Phase",
            "proposed_capacity_kw": 6.0,
            "available_roof_area_sqft": 400.0,
        },
    )
    assert warn_resp.status_code == 200
    warn_data = warn_resp.json()
    assert warn_data["subsidy"]["eligible"] is False
    assert warn_data["subsidy"]["total_subsidy_inr"] == 0.0
    assert len(warn_data["warnings"]) == 3


def test_solar_calculate_validation_errors() -> None:
    # Missing both kWh and bill
    bad_resp = client.post(
        "/api/v1/solar/calculate",
        json={
            "location": "Puri",
            "consumer_category": "Domestic",
            "sanctioned_load_kw": 2.0,
            "phase": "1-Phase",
            "proposed_capacity_kw": 2.0,
        },
    )
    assert bad_resp.status_code == 422

    # Unsupported tariff category
    bad_cat = client.post(
        "/api/v1/solar/calculate",
        json={
            "location": "Puri",
            "monthly_consumption_kwh": 200.0,
            "consumer_category": "Agriculture_Unknown",
            "sanctioned_load_kw": 2.0,
            "phase": "1-Phase",
            "proposed_capacity_kw": 2.0,
        },
    )
    assert bad_cat.status_code == 422


def test_discom_overview_endpoint_returns_labeled_demo_when_raw_empty() -> None:
    resp = client.get("/api/v1/solar/discom-overview")
    assert resp.status_code == 200
    data = resp.json()
    assert data["mode"] == "demo"
    assert data["demo_notice"] is not None
    assert len(data["by_division"]) > 0
    assert len(data["monthly_grid_exchange"]) == 12
