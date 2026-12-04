import logging
import sys
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from app.core.config import settings
from app.core.logging_config import setup_logging
from app.routers.solar import router as solar_router

setup_logging(settings.log_level)
logger = logging.getLogger("app.main")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    raw_dir = settings.resolve_path(settings.raw_data_dir)
    models_dir = settings.resolve_path(settings.models_dir)
    logger.info("Starting %s (env=%s)", settings.app_name, settings.app_env)
    logger.info("CORS origins configured: %s", settings.cors_origins_list)
    logger.info("Raw data directory: %s (exists=%s)", raw_dir, raw_dir.exists())
    logger.info("Models directory: %s (exists=%s)", models_dir, models_dir.exists())
    yield
    logger.info("Shutting down %s", settings.app_name)


app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    description="API for rooftop solar yield estimation, net-metering simulation, and utility planning.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.exception("Unhandled error processing %s %s: %s", request.method, request.url.path, type(exc).__name__)
    return JSONResponse(status_code=500, content={"detail": "Internal server error."})

app.include_router(solar_router)


def _list_non_placeholder_files(directory: Path) -> list[str]:
    if not directory.exists():
        return []
    return sorted(p.name for p in directory.iterdir() if p.is_file() and p.name != ".gitkeep")


class SolarEstimateRequest(BaseModel):
    location: str = Field(..., description="Circle/division/district in Odisha")
    tariff_category: str = Field(..., description="Consumer tariff category")
    phase: str = Field("1-Phase", description="Supply phase (1-Phase or 3-Phase)")
    sanctioned_load_kw: float = Field(..., gt=0, description="Contract/sanctioned load in kW")
    monthly_consumption_kwh: float = Field(..., gt=0, description="Current average monthly consumption in kWh")
    proposed_capacity_kw: float = Field(..., gt=0, description="Proposed rooftop solar capacity in kWp")


@app.get("/health")
def health() -> dict:
    raw_dir = settings.resolve_path(settings.raw_data_dir)
    models_dir = settings.resolve_path(settings.models_dir)
    raw_files = _list_non_placeholder_files(raw_dir)
    model_files = _list_non_placeholder_files(models_dir)
    logger.debug("Health check requested: raw_files=%d model_files=%d", len(raw_files), len(model_files))
    return {
        "status": "ok",
        "app_name": settings.app_name,
        "environment": settings.app_env,
        "python_version": f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}",
        "raw_data_dir": str(raw_dir),
        "raw_files_detected": raw_files,
        "models_dir": str(models_dir),
        "model_files_detected": model_files,
    }


@app.post("/api/estimate")
def estimate_placeholder(req: SolarEstimateRequest) -> dict:
    """Legacy scaffold endpoint; use POST /api/v1/solar/calculate for full calculations."""
    logger.info(
        "Estimate scaffold called (location=%s, tariff=%s, capacity_kw=%.2f)",
        req.location,
        req.tariff_category,
        req.proposed_capacity_kw,
    )
    return {
        "status": "scaffold",
        "message": "Use POST /api/v1/solar/calculate for full OERC + PM Surya Ghar calculations.",
        "input": req.model_dump(),
    }
