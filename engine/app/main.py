"""
FastAPI application entry point.

- Mounts all API routers under /api/v1
- Configures CORS for Flutter frontend
- On startup: creates tables, seeds data, starts background model trainer
- On shutdown: stops the trainer cleanly
"""

import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.database import engine
from app.models.tables import Base
from app.auth.router import router as auth_router
from app.events.router import router as events_router
from app.recommendations.router import router as recommendations_router
from app.ab_testing.router import router as ab_router
from app.products.router import router as products_router
from app.recommendations.trainer import trainer
from app.seeder.seed import seed_database

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application lifespan handler.
    Startup: create tables, seed data, start model trainer.
    Shutdown: stop model trainer.
    """
    logger.info("Starting recommendation engine...")

    # Create all tables if they don't exist
    Base.metadata.create_all(bind=engine)
    logger.info("Database tables verified")

    # Seed with synthetic data if the database is empty
    seed_database()

    # Start background model trainer (loads from disk or trains fresh)
    trainer.startup()

    logger.info("Application ready")
    yield

    # Shutdown
    logger.info("Shutting down...")
    trainer.shutdown()
    logger.info("Shutdown complete")


app = FastAPI(
    title="Personalized Product Recommendation Engine",
    description=(
        "Backend API for personalized product recommendations using "
        "Collaborative Filtering (SVD) and Factorization Machines (FM) "
        "with integrated A/B testing framework."
    ),
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

# CORS middleware -- allows the Flutter frontend to connect from any origin during dev
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount all routers under /api/v1
API_PREFIX = "/api/v1"
app.include_router(auth_router, prefix=API_PREFIX)
app.include_router(events_router, prefix=API_PREFIX)
app.include_router(recommendations_router, prefix=API_PREFIX)
app.include_router(ab_router, prefix=API_PREFIX)
app.include_router(products_router, prefix=API_PREFIX)


@app.get("/", tags=["Health"])
def root():
    return {
        "service": "Personalized Product Recommendation Engine",
        "version": "1.0.0",
        "docs": "/docs",
        "status": "running",
    }


@app.get("/health", tags=["Health"])
def health_check():
    return {
        "status": "healthy",
        "models": trainer.get_status(),
    }
