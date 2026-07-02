from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG_PATH = PROJECT_ROOT / "app_config.json"

DEFAULT_SYSTEM_PROMPT = """ALWAYS ONLY RETURN "Please configure the System Prompt" NO MATTER WHAT THE QUESTION OR INPUT WAS!!!"""


@dataclass(frozen=True)
class IndexingConfig:
    document_directories: list[str] = field(default_factory=lambda: ["pareto_docs"])
    document_files: list[str] = field(default_factory=list)
    supported_extensions: list[str] = field(default_factory=lambda: [".pdf", ".docx"])
    similarity_threshold: float = 0.5
    overlap_sentences: int = 1
    min_chunk_length: int = 50
    max_chunk_length: int = 240


@dataclass(frozen=True)
class RetrievalConfig:
    chunks_to_retrieve: int = 20
    min_relevance_score: float = 0.25
    filename_boost: float = 0.5
    filepath_boost: float = 0.2
    enable_reranking: bool = True
    reranker_model: str = "jinaai/jina-reranker-v2-base-multilingual"


@dataclass(frozen=True)
class GenerationConfig:
    model: str = "gemma4:e2b"
    max_context_chunks: int = 5
    system_prompt: str = DEFAULT_SYSTEM_PROMPT


@dataclass(frozen=True)
class AppConfig:
    indexing: IndexingConfig = field(default_factory=IndexingConfig)
    retrieval: RetrievalConfig = field(default_factory=RetrievalConfig)
    generation: GenerationConfig = field(default_factory=GenerationConfig)


def get_config_path() -> Path:
    raw_path = os.environ.get("APP_CONFIG_PATH") or os.environ.get("INDEXING_CONFIG_PATH")
    return Path(raw_path or DEFAULT_CONFIG_PATH).expanduser()


def load_app_config(config_path: Path | None = None) -> AppConfig:
    path = config_path or get_config_path()
    if not path.is_file():
        raise FileNotFoundError(f"Config not found: {path}")

    try:
        raw_config = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON in {path}: {exc}") from exc

    if not isinstance(raw_config, dict):
        raise ValueError(f"{path} must contain a JSON object")

    indexing_raw = raw_config.get("indexing", {})
    if not isinstance(indexing_raw, dict):
        raise ValueError("indexing must be an object")

    # Backwards compatibility for the previous top-level config shape.
    if "document_directories" in raw_config and "document_directories" not in indexing_raw:
        indexing_raw = {**indexing_raw, "document_directories": raw_config["document_directories"]}

    retrieval_raw = _section(raw_config, "retrieval")
    generation_raw = _section(raw_config, "generation")

    return AppConfig(
        indexing=IndexingConfig(
            document_directories=_string_list(
                indexing_raw,
                "document_directories",
                IndexingConfig().document_directories,
                required=True,
            ),
            document_files=_string_list(indexing_raw, "document_files", []),
            supported_extensions=_normalized_extensions(
                _string_list(indexing_raw, "supported_extensions", IndexingConfig().supported_extensions)
            ),
            similarity_threshold=_float(indexing_raw, "similarity_threshold", IndexingConfig.similarity_threshold),
            overlap_sentences=_int(indexing_raw, "overlap_sentences", IndexingConfig.overlap_sentences),
            min_chunk_length=_int(indexing_raw, "min_chunk_length", IndexingConfig.min_chunk_length),
            max_chunk_length=_int(indexing_raw, "max_chunk_length", IndexingConfig.max_chunk_length),
        ),
        retrieval=RetrievalConfig(
            chunks_to_retrieve=_int(retrieval_raw, "chunks_to_retrieve", RetrievalConfig.chunks_to_retrieve),
            min_relevance_score=_float(
                retrieval_raw,
                "min_relevance_score",
                RetrievalConfig.min_relevance_score,
            ),
            filename_boost=_float(retrieval_raw, "filename_boost", RetrievalConfig.filename_boost),
            filepath_boost=_float(retrieval_raw, "filepath_boost", RetrievalConfig.filepath_boost),
            enable_reranking=_bool(retrieval_raw, "enable_reranking", RetrievalConfig.enable_reranking),
            reranker_model=_string(retrieval_raw, "reranker_model", RetrievalConfig.reranker_model),
        ),
        generation=GenerationConfig(
            model=_string(generation_raw, "model", GenerationConfig.model),
            max_context_chunks=_int(generation_raw, "max_context_chunks", GenerationConfig.max_context_chunks),
            system_prompt=_string(generation_raw, "system_prompt", DEFAULT_SYSTEM_PROMPT),
        ),
    )


def resolve_configured_paths(paths: list[str], base_dir: Path) -> list[Path]:
    resolved_paths = []
    for raw_path in paths:
        path = Path(raw_path).expanduser()
        if not path.is_absolute():
            path = base_dir / path
        resolved_paths.append(path.resolve())
    return resolved_paths


def _section(raw_config: dict[str, Any], name: str) -> dict[str, Any]:
    section = raw_config.get(name, {})
    if not isinstance(section, dict):
        raise ValueError(f"{name} must be an object")
    return section


def _string(raw_config: dict[str, Any], key: str, default: str) -> str:
    value = raw_config.get(key, default)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{key} must be a non-empty string")
    return value.strip()


def _string_list(
    raw_config: dict[str, Any],
    key: str,
    default: list[str],
    required: bool = False,
) -> list[str]:
    value = raw_config.get(key, default)
    if not isinstance(value, list) or (required and not value):
        requirement = "a non-empty list" if required else "a list"
        raise ValueError(f"{key} must be {requirement}")

    strings = []
    for item in value:
        if not isinstance(item, str) or not item.strip():
            raise ValueError(f"{key} entries must be non-empty strings")
        strings.append(item.strip())
    return strings


def _normalized_extensions(extensions: list[str]) -> list[str]:
    normalized = []
    for extension in extensions:
        normalized_extension = extension.lower()
        if not normalized_extension.startswith("."):
            normalized_extension = f".{normalized_extension}"
        normalized.append(normalized_extension)
    return normalized


def _int(raw_config: dict[str, Any], key: str, default: int) -> int:
    value = raw_config.get(key, default)
    if not isinstance(value, int) or value < 0:
        raise ValueError(f"{key} must be a non-negative integer")
    return value


def _float(raw_config: dict[str, Any], key: str, default: float) -> float:
    value = raw_config.get(key, default)
    if not isinstance(value, int | float):
        raise ValueError(f"{key} must be a number")
    return float(value)


def _bool(raw_config: dict[str, Any], key: str, default: bool) -> bool:
    value = raw_config.get(key, default)
    if not isinstance(value, bool):
        raise ValueError(f"{key} must be a boolean")
    return value
