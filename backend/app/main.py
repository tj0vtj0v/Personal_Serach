import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.routers import health
from app.db.base import engine
from app.db.models import Base
from app.db.version_check import check_embedding_model_version

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: ensure tables exist (safety net for dev — production uses `alembic upgrade head`)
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
)

app.include_router(health.router, prefix="/api")
