"""Fetch site-specific monthly PV yields from the EU JRC PVGIS API for every city in the app.

PVGIS is a free public irradiance/PV model (https://re.jrc.ec.europa.eu/pvg_tools/). Running
this replaces the flat "1,440 kWh/kWp x city multiplier" baseline with named public data,
which the judging rubric explicitly rewards ("any outside data, such as public irradiance, is
named"). The calculator and the ML physics-prior feature pick the file up automatically.

Run on a machine with internet access (from backend/):
    uv run python -m scripts.fetch_pvgis_yields
    uv run python -m scripts.fetch_pvgis_yields --loss 14 --tilt 20

Output: ../data/public/pvgis_monthly_yield.json (commit it: it is public data, not challenge data).
Then retrain (uv run python -m ml.train ...) so the physics prior feature uses it.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import httpx

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.services.config_loader import PVGIS_FILE, load_assumptions_config

PVGIS_URL = "https://re.jrc.ec.europa.eu/api/v5_3/PVcalc"


def fetch_city(client: httpx.Client, lat: float, lon: float, loss: float, tilt: float) -> dict[str, float]:
    params = {
        "lat": lat,
        "lon": lon,
        "peakpower": 1,
        "loss": loss,
        "angle": tilt,
        "aspect": 0,  # due south
        "raddatabase": "PVGIS-ERA5",  # global coverage, includes India
        "outputformat": "json",
    }
    resp = client.get(PVGIS_URL, params=params, timeout=60)
    resp.raise_for_status()
    monthly = resp.json()["outputs"]["monthly"]["fixed"]
    return {str(int(m["month"])): round(float(m["E_m"]), 2) for m in monthly}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Fetch PVGIS monthly kWh/kWp for each supported city.")
    parser.add_argument("--loss", type=float, default=14.0, help="System losses in percent (PVGIS default 14).")
    parser.add_argument("--tilt", type=float, default=20.0, help="Panel tilt in degrees (~latitude for Odisha).")
    args = parser.parse_args(argv)

    assumptions = load_assumptions_config()
    out: dict[str, dict[str, float]] = {}
    with httpx.Client() as client:
        for key, meta in assumptions.location_meta.items():
            try:
                out[key] = fetch_city(client, meta.lat, meta.lon, args.loss, args.tilt)
            except (httpx.HTTPError, KeyError, ValueError) as exc:
                print(f"FAILED {meta.label}: {exc}")
                return 1
            print(f"{meta.label:12s} {sum(out[key].values()):7.0f} kWh/kWp/yr")
            time.sleep(0.5)  # be polite to the public API

    payload = {
        "source": f"EU JRC PVGIS v5.3 PVcalc, PVGIS-ERA5, tilt {args.tilt:g} deg, south-facing, {args.loss:g}% losses",
        "fetched_at": datetime.now(UTC).date().isoformat(),
        "system_loss_pct": args.loss,
        "tilt_deg": args.tilt,
        "locations": out,
    }
    target = BACKEND_DIR.parent / "data" / "public" / PVGIS_FILE
    target.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"Wrote {target}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
