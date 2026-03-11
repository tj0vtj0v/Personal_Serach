import logging
import os
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.routers import health, crawl, auth, admin
from app.db.base import engine
from app.db.models import Base
from app.db.version_check import check_embedding_model_version
from app.hardware import detect_hardware_profile, apply_hardware_defaults

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # 1. Hardware detection — must run first so EMBEDDING_MODEL is set before version_check reads it
    profile = detect_hardware_profile()
    apply_hardware_defaults(profile)
    logger.info(
        "Hardware: %s, %s → %s tier (%s + %s)",
        profile.gpu_name or "no GPU",
        f"{profile.vram_gb:.1f}GB VRAM" if profile.vram_gb is not None else f"{profile.cpu_physical_cores or 'unknown'} physical CPU cores",
        profile.tier.value,
        os.environ.get("EMBEDDING_MODEL", "?"),
        os.environ.get("OLLAMA_MODEL", "?"),
    )
    # 2. DB setup and version check (EMBEDDING_MODEL now correctly set in env)
    Base.metadata.create_all(bind=engine)
    check_embedding_model_version()
    logger.info("PersonalSearch backend started.")
    yield
    # Shutdown: SQLite needs no cleanup


app = FastAPI(title="PersonalSearch API", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
    allow_credentials=True,
)

app.include_router(health.router, prefix="/api")
app.include_router(crawl.router, prefix="/api")
app.include_router(auth.router, prefix="/api")
app.include_router(admin.router, prefix="/api")
