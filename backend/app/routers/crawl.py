import logging
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.db.base import get_session
from app.crawl.service import CrawlService
from app.crawl.config import load_crawl_config
from app.auth.dependencies import get_current_user

logger = logging.getLogger(__name__)
router = APIRouter(tags=["crawl"], dependencies=[Depends(get_current_user)])


@router.post("/crawl")
def trigger_crawl(session: Session = Depends(get_session)) -> dict:
    """Trigger a synchronous file crawl. Returns crawl statistics."""
    from pathlib import Path

    config = load_crawl_config()
    roots = [Path(p) for p in config.paths]
    service = CrawlService(session)
    return service.crawl(roots, exclusions=config.exclusions)
