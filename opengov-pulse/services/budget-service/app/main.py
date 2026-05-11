"""
Budget Service - Executive arm budget and procurement tracking.
"""

import os
from contextlib import asynccontextmanager
from datetime import datetime

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from ogp_common.database import DatabaseManager
from ogp_common.cache import get_cache
from ogp_common.schemas import HealthResponse, ErrorResponse

from app.api.routes import budgets, spending, procurement

SERVICE_NAME = os.getenv("SERVICE_NAME", "budget-service")
SERVICE_VERSION = os.getenv("SERVICE_VERSION", "1.0.0")


@asynccontextmanager
async def lifespan(app: FastAPI):
    db_manager = DatabaseManager()
    yield
    db_manager.close()


app = FastAPI(
    title="OGP Budget Service",
    description="Executive arm budget and procurement tracking API",
    version=SERVICE_VERSION,
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(budgets.router, prefix="/api/v1")
app.include_router(spending.router, prefix="/api/v1")
app.include_router(procurement.router, prefix="/api/v1")


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    return JSONResponse(
        status_code=500,
        content=ErrorResponse(
            error="Internal Server Error",
            detail=str(exc) if os.getenv("DEBUG") else None,
            code="INTERNAL_ERROR",
        ).model_dump(),
    )


@app.get("/health", response_model=HealthResponse, tags=["Health"])
async def health_check():
    """Service health check endpoint."""
    checks = {}

    try:
        db_manager = DatabaseManager()
        with db_manager.get_session() as session:
            session.execute("SELECT 1")
        checks["database"] = "healthy"
    except Exception as e:
        checks["database"] = f"unhealthy: {str(e)}"

    try:
        cache = get_cache()
        checks["cache"] = "healthy" if cache.health_check() else "unhealthy"
    except Exception as e:
        checks["cache"] = f"unhealthy: {str(e)}"

    overall_status = "healthy" if all(
        v == "healthy" for v in checks.values()
    ) else "degraded"

    return HealthResponse(
        status=overall_status,
        service=SERVICE_NAME,
        version=SERVICE_VERSION,
        timestamp=datetime.utcnow(),
        checks=checks,
    )


@app.get("/", tags=["Root"])
async def root():
    """Service info endpoint."""
    return {
        "service": SERVICE_NAME,
        "version": SERVICE_VERSION,
        "description": "OpenGov Pulse Budget Service",
        "endpoints": {
            "budgets": "/api/v1/budgets",
            "spending": "/api/v1/spending",
            "procurement": "/api/v1/procurement",
            "vendors": "/api/v1/procurement/vendors",
        },
    }
