# Deployment & Compliance Guide — SuryaSetu

## 1. Production Build & Serving Architecture

### Build Frontend Static Bundle
```powershell
Set-Location frontend
npm.cmd install
npm.cmd run build
```
Outputs optimized static assets to `frontend/dist/`.

### Run Backend API in Production
```powershell
Set-Location backend
uv sync --frozen
uv run uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 2
```

### Environment Variables (`backend/.env`)
- Set `APP_ENV=production`
- Set `CORS_ORIGINS=https://your-domain.example` (never `*` in production)
- Set `LOG_LEVEL=INFO`
- Point `RAW_DATA_DIR`, `PROCESSED_DATA_DIR`, and `MODELS_DIR` to access-controlled, password-protected local/private storage.

### Reverse Proxy (Nginx / Caddy)
Route `/api/*` and `/health` to `http://127.0.0.1:8000` and serve `frontend/dist/`. Routing uses URL hashes (`#/plan?...`), so no SPA rewrite rules are needed beyond serving `index.html`.

### Static-only deploy (Vercel, Netlify)
`vercel.json` builds and serves the frontend alone. Without a backend, every page falls back to bundled sample data under a "Showing a saved sample" banner. This is fine for sharing a link, but run the backend for the live demo.

---

## 2. Hackathon NDA & Data Compliance Checklist (Terms Clauses 8 & 9)
- [ ] Verify `git status` shows **zero** files under `backend/data/raw/`, `data/raw/`, `backend/models/`, `backend/reports/`, or `*.env`.
- [ ] Do not include raw dataset extracts in screenshots, pitch decks, demo videos, or public AI chats.
- [ ] Declare third-party OSS libraries (`FastAPI`, `LightGBM`, `CatBoost`, `Scikit-learn`, `SHAP`, `pandas`, `React`, `Recharts`, `Tailwind CSS`, Anek Odia font under the SIL Open Font License) and the AI coding tools used (Antigravity, Claude by Anthropic) in the Stage 2 technical note.
- [ ] Label any synthetic-data results as synthetic in the deck, video and technical note.
- [ ] **Post-Hackathon Cleanup (by 31 January 2027):** Delete all masked portal datasets, derived extracts, and trained model weight files (`*.joblib`) per Clause 8.9, while retaining source code and public policy configs (`data/public/`).
