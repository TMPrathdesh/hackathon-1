from __future__ import annotations

import re
from dataclasses import dataclass

CANONICAL_FIELDS: tuple[str, ...] = (
    "consumer_id",
    "bill_month",
    "location",
    "tariff",
    "phase",
    "sanctioned_load",
    "installed_capacity",
    "import_units",
    "export_units",
    "solar_generation",
    "gross_consumption",
)

FIELD_ALIASES: dict[str, tuple[str, ...]] = {
    "consumer_id": (
        "cons_code",
        "masked_consumer_id",
        "consumer_id",
        "consumer_code",
        "contract_account",
        "account_id",
        "customer_id",
        "id",
    ),
    "bill_month": (
        "pstng_date_new",
        "bill_month",
        "billing_month",
        "month",
        "bill_date",
        "posting_month",
        "period",
    ),
    "location": (
        "location",
        "circle",
        "division",
        "district",
        "sub_division",
        "section",
        "area",
    ),
    "tariff": (
        "tariff",
        "tariff_category",
        "consumer_category",
        "category",
    ),
    "phase": (
        "phase",
        "supply_phase",
        "connection_phase",
    ),
    "sanctioned_load": (
        "sanctioned_load",
        "contract_load",
        "load",
        "load_kw",
        "sanctioned_load_kw",
        "contract_demand",
    ),
    "installed_capacity": (
        "installed_capacity",
        "solar_capacity",
        "capacity_kw",
        "capacity_kwp",
        "installed_capacity_kw",
        "installed_capacity_kwp",
        "pv_capacity",
        "capacity",
    ),
    "import_units": (
        "import_units",
        "import_kwh",
        "units_imported",
        "energy_import",
        "import",
    ),
    "export_units": (
        "export_units",
        "export_kwh",
        "units_exported",
        "energy_export",
        "export",
    ),
    "solar_generation": (
        "tot_sol_gen_units_kwh",
        "solar_generation",
        "solar_gen_kwh",
        "generation_kwh",
        "solar_gen",
        "generation",
        "solar_units",
    ),
    "gross_consumption": (
        "gross_consumption",
        "total_consumption",
        "gross_kwh",
        "consumption_kwh",
        "consumption",
    ),
}


def _normalize_name(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", name.strip().lower()).strip("_")


@dataclass(frozen=True)
class ResolvedSchema:
    mapping: dict[str, str]
    unmapped_canonical: list[str]
    extra_columns: list[str]


def resolve_schema(
    columns: list[str],
    overrides: dict[str, str] | None = None,
) -> ResolvedSchema:
    """Resolve raw DataFrame column names to canonical Problem 5 field names."""
    normalized_to_actual: dict[str, str] = {}
    for col in columns:
        norm = _normalize_name(str(col))
        if norm not in normalized_to_actual:
            normalized_to_actual[norm] = str(col)

    mapping: dict[str, str] = {}
    used_actual: set[str] = set()

    if overrides:
        for canonical, raw_col in overrides.items():
            if canonical in CANONICAL_FIELDS and raw_col in columns:
                mapping[canonical] = raw_col
                used_actual.add(raw_col)

    for canonical in CANONICAL_FIELDS:
        if canonical in mapping:
            continue
        aliases = FIELD_ALIASES[canonical]
        for alias in aliases:
            if alias in normalized_to_actual:
                actual = normalized_to_actual[alias]
                if actual not in used_actual:
                    mapping[canonical] = actual
                    used_actual.add(actual)
                    break

    # Fallback substring pass for remaining unmapped fields
    for canonical in CANONICAL_FIELDS:
        if canonical in mapping:
            continue
        aliases = FIELD_ALIASES[canonical]
        for norm, actual in normalized_to_actual.items():
            if actual in used_actual:
                continue
            if any(alias in norm for alias in aliases if len(alias) >= 5):
                mapping[canonical] = actual
                used_actual.add(actual)
                break

    unmapped = [f for f in CANONICAL_FIELDS if f not in mapping]
    extra = [c for c in columns if c not in used_actual]
    return ResolvedSchema(mapping=mapping, unmapped_canonical=unmapped, extra_columns=extra)
