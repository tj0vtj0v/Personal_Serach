import logging
import os
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.routers import health, crawl, auth, admin, indexer as indexer_router
from app.query import router as query_router
from app.query.image_router import router as image_router
from app.query.face_router import router as face_router
from app.db.base import engine, SessionLocal
from app.db.models import Base
from app.db.version_check import check_embedding_model_version
from app.hardware import detect_hardware_profile, apply_hardware_defaults
from app.indexer.scheduler import build_scheduler

logger = logging.getLogger(__name__)

_scheduler = None


def _seed_all_group():
    """Create the 'all' group if it doesn't exist and add every existing user to it."""
    from sqlalchemy import select as _select
    from app.db.models import Group, User, UserGroup
    session = SessionLocal()
    try:
        all_group = session.execute(_select(Group).where(Group.name == "all")).scalar_one_or_none()
        if all_group is None:
            from datetime import datetime
            all_group = Group(name="all", created_at=datetime.utcnow())
            session.add(all_group)
            session.flush()
            logger.info("Created 'all' group (id=%d)", all_group.id)

        existing_member_ids = set(
            session.execute(_select(UserGroup.user_id).where(UserGroup.group_id == all_group.id)).scalars().all()
        )
        all_users = session.execute(_select(User.id)).scalars().all()
        new_members = [uid for uid in all_users if uid not in existing_member_ids]
        for uid in new_members:
            session.add(UserGroup(user_id=uid, group_id=all_group.id))
        if new_members:
            logger.info("Added %d existing user(s) to 'all' group", len(new_members))

        session.commit()
    except Exception as exc:
        logger.error("Failed to seed 'all' group: %s", exc)
        session.rollback()
    finally:
        session.close()


def _scheduled_index_all():
    """Called by APScheduler thread — must create its own session."""
    from app.routers.indexer import _make_indexer_service
    session = SessionLocal()
    try:
        service = _make_indexer_service(session)
        service.run_all_sources()
        session.commit()
    except Exception as exc:
        logger.error("Scheduled index run failed: %s", exc)
    finally:
        session.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _scheduler
    # 1. Hardware detection — must run first so EMBEDDING_MODEL is set before version_check reads it
    profile = detect_hardware_profile()
    apply_hardware_defaults(profile)
    logger.info(
        "Hardware: %s, %s -> %s tier (%s + %s)",
        profile.gpu_name or "no GPU",
        f"{profile.vram_gb:.1f}GB VRAM" if profile.vram_gb is not None else f"{profile.cpu_physical_cores or 'unknown'} physical CPU cores",
        profile.tier.value,
        os.environ.get("EMBEDDING_MODEL", "?"),
        os.environ.get("OLLAMA_MODEL", "?"),
    )
    # 2. DB setup and version check (EMBEDDING_MODEL now correctly set in env)
    Base.metadata.create_all(bind=engine)
    check_embedding_model_version()
    _seed_all_group()
    # 3. Start index scheduler
    _scheduler = build_scheduler(_scheduled_index_all)
    _scheduler.start()
    logger.info("Index scheduler started.")
    logger.info("PersonalSearch backend started.")
    yield
    # Shutdown
    if _scheduler:
        try:
            _scheduler.shutdown(wait=False)
        except Exception:
            pass  # SchedulerNotRunningError can occur if scheduler failed to start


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
app.include_router(indexer_router.router, prefix="/api")
app.include_router(query_router.router, prefix="/api")
app.include_router(image_router, prefix="/api")
app.include_router(face_router, prefix="/api")
