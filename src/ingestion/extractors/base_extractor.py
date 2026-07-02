from abc import ABC, abstractmethod
from datetime import datetime
from common.datatypes import DocumentData

class BaseExtractor(ABC):
    """Abstract base class for all file extractors.
    Defines the interface that all specific extractors (PDF, DOCX) must implement."""
    @abstractmethod
    def extract(self, file_path: str, mtime: datetime) -> list[DocumentData]:
        pass