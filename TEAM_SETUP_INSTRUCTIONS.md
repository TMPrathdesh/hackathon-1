# SuryaSetu: setup and run guide

This bundle contains source code and public rule files only. It does **not** contain Dataset S5, trained model files, `node_modules`, `.venv` or `.env` files.

## 1. Install two tools (once per laptop)

**Node.js 22 LTS.** Download from https://nodejs.org and run the installer. npm comes with it.

**uv** (installs and manages Python 3.12 for you, so do not install Python separately):

- Windows PowerShell:
  ```powershell
  powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
  ```
- macOS / Linux:
  ```bash
  curl -LsSf https://astral.sh/uv/install.sh | sh
  ```

Close and reopen your terminal, then check both:
```bash
node --version   # v22.x
uv --version
```

Disk space needed: about 1.2 GB (Python libraries ~950 MB, frontend ~140 MB). Git is only needed if you push to GitHub.

## 2. One-time project setup

Unzip, then open a terminal in the `odisha-solar-hackathon` folder.

**Windows PowerShell**
```powershell
Copy-Item backend\.env.example backend\.env
Copy-Item frontend\.env.example frontend\.env

cd backend
uv python install 3.12
uv sync
uv run pytest                              # expect: 35 passed
uv run python -m scripts.bootstrap_demo    # synthetic data, EDA, training, practice submission (~1 minute)

cd ..\frontend
npm.cmd install
```

**macOS / Linux**
```bash
cp backend/.env.example backend/.env
cp frontend/.env.example frontend/.env

cd backend
uv python install 3.12
uv sync
uv run pytest
uv run python -m scripts.bootstrap_demo

cd ../frontend
npm install
```

`bootstrap_demo` is optional. Without it, the calculator still works using the public solar baseline. With it, the calculator uses a trained model (clearly labelled as trained on synthetic data) and the DISCOM page shows computed analytics instead of illustrative numbers.

## 3. Run it (every time, two terminals)

**Terminal 1: backend API**
```bash
cd backend
uv run uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

**Terminal 2: website**
```bash
cd frontend
npm run dev          # on Windows PowerShell: npm.cmd run dev
```

Open **http://127.0.0.1:5173**. Stop either server with Ctrl+C.

Checks:
- http://127.0.0.1:8000/health shows `"status": "ok"`.
- http://127.0.0.1:8000/docs lets you try every endpoint.
- If the website shows a yellow **"Showing a saved sample"** box, the backend is not running. Start Terminal 1.

## 4. Using the real Dataset S5

1. Download the `rooftop_solar_monthly` files from the portal and keep the portal's folder layout:
   ```
   backend/data/raw/train/rooftop_solar_monthly.parquet
   backend/data/raw/val/rooftop_solar_monthly.parquet
   backend/data/raw/test/rooftop_solar_monthly.parquet
   ```
   This folder is git-ignored. **Never** commit it, share it, or upload it to an AI tool.
2. Run from `backend/`:
   ```bash
   uv run python -m eda.run_eda                # reports in backend/reports/eda/
   uv run python -m ml.train                   # respects the official train/ and val/ folders, picks models by WAPE
   uv run python -m ml.submit --team-id YOURTEAMID
   ```
   The submission file is written to `backend/reports/submissions/YOURTEAMID_S5_predictions.csv`.
3. Restart the backend. The calculator and DISCOM page now use the real data, and the synthetic labels disappear automatically. Real data in `data/raw/` always takes priority over the synthetic data.

Check the capacity unit first: the Data Guide marks `installed_capacity` as unconfirmed. The pipeline converts it to kW automatically if the median value looks like watts (over 100).

## 5. Optional: named public irradiance data (PVGIS)

On a machine with internet access, from `backend/`:
```bash
uv run python -m scripts.fetch_pvgis_yields
```
This writes `data/public/pvgis_monthly_yield.json` with monthly kWh per kW for all ten cities from the EU JRC PVGIS model. The calculator and the model's physics prior use it automatically. Retrain afterwards. The judging rubric rewards naming external data like this.

## Troubleshooting

| Problem | Fix |
|---|---|
| `running scripts is disabled` on Windows | Use `npm.cmd` instead of `npm`, or run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` |
| `uv` or `node` not recognised | Close and reopen the terminal after installing |
| Port 8000 or 5173 already in use | Close the old terminal that is still running a server |
| Website shows "Showing a saved sample" | The backend is not running, or crashed. Check Terminal 1 |
| Before pushing to GitHub | Run `git status` and confirm nothing under `backend/data/`, `backend/models/`, `backend/reports/` or any `.env` is listed |
