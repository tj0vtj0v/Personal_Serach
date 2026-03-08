import logging
import os
from sqlalchemy import select, distinct
from app.db.base import SessionLocal
from app.db.models import Chunk

logger = logging.getLogger(__name__)

def check_embedding_model_version() -> None:
    """
    Compare the current embedding model version against versions stored in the
    chunks table. Logs a WARNING if a mismatch is detected — this indicates
    that stored embeddings were produced by a different model and a re-index
    is required. Logs INFO if all match or if the table is empty.

    Called on every application startup via the FastAPI lifespan hook.
    CURRENT_EMBEDDING_MODEL is read inside this function so that hardware
    detection (which calls os.environ.setdefault) runs first and the correct
    model name is always picked up.
    """
    CURRENT_EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "nomic-embed-text")

    with SessionLocal() as session:
        stored_versions: list[str] = session.execute(
            select(distinct(Chunk.embedding_model_version))
        ).scalars().all()

    if not stored_versions:
        logger.info(
            "No chunks found in database. Embedding model version check skipped."
        )
        return

    mismatched = [v for v in stored_versions if v != CURRENT_EMBEDDING_MODEL]
    if mismatched:
        logger.warning(
            "EMBEDDING MODEL MISMATCH DETECTED: "
            "Current model=%r but chunks exist from model(s)=%r. "
            "Stored embeddings are incompatible. Re-index required.",
            CURRENT_EMBEDDING_MODEL,
            mismatched,
        )
    else:
        logger.info(
            "Embedding model version check passed. All chunks use model=%r.",
            CURRENT_EMBEDDING_MODEL,
        )
