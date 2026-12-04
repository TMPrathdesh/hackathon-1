# Installation Guide (Windows PowerShell)

## Prerequisites
- **uv** (`0.13+`) — manages Python 3.12 and virtual environments automatically
- **Node.js** (`v22+`) and **npm** (`10+`)
- **Git** (optional for local runs; required when pushing code-only repository to GitHub)

---

## 1. Clone / Open Project & Create Environment Files
```powershell
Set-Location C:\Users\tmpra\.gemini\antigravity\scratch\odisha-solar-hackathon
Copy-Item "backend\.env.example" "backend\.env"
Copy-Item "frontend\.env.example" "frontend\.env"
```

---

## 2. Backend Setup (Python 3.12)
```powershell
Set-Location C:\Users\tmpra\.gemini\antigravity\scratch\odisha-solar-hackathon\backend
uv python install 3.12
uv venv --python 3.12 --clear .venv
uv sync
```

Verify installation:
```powershell
uv run ruff check .
uv run pytest
```

---

## 3. Frontend Setup (React + TypeScript + Vite + Tailwind + Recharts)
> On Windows PowerShell, use `npm.cmd` if script execution policy blocks `npm.ps1`.

```powershell
Set-Location C:\Users\tmpra\.gemini\antigravity\scratch\odisha-solar-hackathon\frontend
npm.cmd install
npm.cmd run typecheck
npm.cmd run build
```

---

## 4. Run Locally (Two Terminals)
Terminal 1 (FastAPI):
```powershell
Set-Location C:\Users\tmpra\.gemini\antigravity\scratch\odisha-solar-hackathon\backend
uv run uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Terminal 2 (Vite React):
```powershell
Set-Location C:\Users\tmpra\.gemini\antigravity\scratch\odisha-solar-hackathon\frontend
npm.cmd run dev
```
Open `http://127.0.0.1:5173` (API docs at `http://127.0.0.1:8000/docs`).
