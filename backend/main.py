import asyncio
import os
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.health import router as health_router
from api.weather import router as weather_router
from api.climate import router as climate_router
from api.simulate import router as simulate_router
from api.ai_predict import router as ai_predict_router
from api.compat import router as compat_router, predict_router  # frontend compatibility layer
from api.research import router as research_router
from api.forecast import router as forecast_v2_router
from api.nexus import router as nexus_router
from api.twin3d import router as twin3d_router
from api.provenance import router as provenance_router
from api.mitigation import router as mitigation_router
from api.vulnerability import router as vulnerability_router
from api.logistics import router as logistics_router
from api.trends import router as trends_router
from api.replay import router as replay_router
from api.cdss import router as cdss_router
from db.session import init_db_schema
from services.decision_support import get_cdss_state_overview
from services.sync_scheduler import start_background_scheduler, stop_background_scheduler


async def _warmup_cdss_background() -> None:
    await asyncio.sleep(2.0)
    try:
        await asyncio.to_thread(get_cdss_state_overview)
    except Exception:
        pass


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db_schema()
    await start_background_scheduler()
    warm_task = None
    if os.getenv("ENABLE_BACKGROUND_SYNC", "true").lower() not in ("0", "false", "no"):
        warm_task = asyncio.create_task(_warmup_cdss_background())
    try:
        yield
    finally:
        if warm_task is not None and not warm_task.done():
            warm_task.cancel()
        await stop_background_scheduler()


app = FastAPI(
    title="ClimateTwin AI",
    description="AI-powered digital twin and district-level weather/climate explorer for Chhattisgarh.",
    version="2.2.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

cors_env = os.getenv("CORS_ORIGINS", "") or os.getenv("FRONTEND_ORIGINS", "")
if cors_env.strip() and cors_env.strip() != "*":
    allowed_origins = [o.strip() for o in cors_env.split(",") if o.strip()]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=allowed_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
else:
    # Allow all origins (including Vercel, Netlify, Render, localhost) with full credentials reflection
    app.add_middleware(
        CORSMiddleware,
        allow_origin_regex=r".*",
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

# Core v2 routes
app.include_router(health_router)
app.include_router(weather_router)
app.include_router(climate_router)
app.include_router(simulate_router)
app.include_router(ai_predict_router)

# Frontend compatibility routes (/api/*, /predict, /predict/7days)
app.include_router(compat_router)
app.include_router(predict_router)  # /predict and /predict/7days at root

# Research-grade ST-GNN+LSTM, CQR Uncertainty, EnKF Digital Twin, Risk, XAI & Simulation routes
app.include_router(forecast_v2_router)
app.include_router(research_router)
app.include_router(nexus_router)
app.include_router(twin3d_router)
app.include_router(provenance_router)
app.include_router(mitigation_router)
app.include_router(vulnerability_router)
app.include_router(logistics_router)
app.include_router(trends_router)
app.include_router(replay_router)
app.include_router(cdss_router)


@app.get("/")
def home():
    return {
        "project": "ClimateTwin AI",
        "status": "Running",
        "pilot_region": "Chhattisgarh",
        "version": "2.2.0",
        "data_policy": "Live weather from Open-Meteo; historical reanalysis from ERA5/ERA5-Land & NASA POWER; independent validation from IMD 2025 & MODIS MOD13Q1.",
        "frontend_endpoints": [
            "/api/districts", "/api/forecast", "/api/forecast/research",
            "/api/cdss/state-overview", "/api/cdss/district/{district_id}",
            "/api/alerts", "/api/scenario", "/api/simulation/advanced",
            "/api/compare", "/api/report", "/api/model-metrics", "/api/pilot-info",
            "/api/digital-twin/state", "/api/digital-twin/assimilate",
            "/api/twin3d/geojson", "/api/twin3d/state", "/api/twin3d/district/{district_id}",
            "/api/verification/summary", "/api/admin/db-health",
            "/api/risk/extreme-events", "/api/research/benchmarks",
            "/api/research/uncertainty", "/api/research/explainability",
            "/api/nexus/overview", "/api/nexus/industrial", "/api/nexus/agricultural",
            "/api/nexus/water-stress", "/api/nexus/compound-risk", "/api/nexus/adaptation/simulate",
            "/predict", "/predict/7days", "/health",
        ],
    }
