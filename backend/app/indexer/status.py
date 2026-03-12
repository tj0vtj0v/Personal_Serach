from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class IndexRunStatus:
    source_id: int
    is_running: bool = False
    last_run: datetime | None = None
    processed: int = 0
    skipped: int = 0
    errors: int = 0

    def to_dict(self) -> dict:
        return {
            "source_id": self.source_id,
            "is_running": self.is_running,
            "last_run": self.last_run.isoformat() if self.last_run else None,
            "processed": self.processed,
            "skipped": self.skipped,
            "errors": self.errors,
        }


# Module-level registry: source_id → IndexRunStatus
# Updated by IndexerService.run_source(); read by the status endpoint.
status_registry: dict[int, IndexRunStatus] = {}
