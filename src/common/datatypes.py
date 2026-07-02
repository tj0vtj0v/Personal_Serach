from dataclasses import dataclass, field
from datetime import datetime
from typing import Any


@dataclass
class DocumentData:
    file_path: str
    content: str
    last_modified_at: datetime
    metadata: dict


@dataclass
class DBChunk:
    file_path: str
    content: str
    last_modified_at: datetime
    metadata: dict[str, Any] = field(default_factory=dict)
    embedding: list[float] | None = None


@dataclass
class EmbeddingVector:
    values: list[float]


@dataclass
class GeneratedAnswer:
    content: str
    images: list[str]
    sources: list[str]


@dataclass
class EvaluationResult:
    context_relevance: float
    faithfulness: float
    answer_relevance: float
    total_score: float
    feedback: str
