"""
Data Service - Open Data API for researchers and journalists.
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

from app.api.routes import datasets, search

SERVICE_NAME = os.getenv("SERVICE_NAME", "data-service")
SERVICE_VERSION = os.getenv("SERVICE_VERSION", "1.0.0")


@asynccontextmanager
async def lifespan(app: FastAPI):
    db_manager = DatabaseManager()
    yield
    db_manager.close()


app = FastAPI(
    title="OGP Open Data API",
    description="Open Data API for researchers, journalists, and civic tech developers",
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

app.include_router(datasets.router, prefix="/api/v1")
app.include_router(search.router, prefix="/api/v1")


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

    overall_status = "healthy" if checks["database"] == "healthy" else "degraded"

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
        "description": "OpenGov Pulse Open Data API",
        "documentation": "/docs",
        "endpoints": {
            "datasets": "/api/v1/datasets",
            "search": "/api/v1/search",
        },
        "available_formats": ["csv", "json", "parquet"],
        "rate_limits": {
            "public": "100 requests/minute",
            "authenticated": "1000 requests/minute",
        },
        "license": "Open Government License",
    }
