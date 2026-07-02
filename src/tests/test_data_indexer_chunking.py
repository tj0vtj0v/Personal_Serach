import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from common.config import IndexingConfig
from indexing import data_indexer
from indexing.data_indexer import DataIndexer


class FakeTokenizer:
    def encode(self, text: str, add_special_tokens: bool = False) -> list[str]:
        return text.split()

    def decode(self, token_ids: list[str], skip_special_tokens: bool = True) -> str:
        return " ".join(token_ids)


class FakeModel:
    tokenizer = FakeTokenizer()


class FakeEmbeddingService:
    model = FakeModel()

    def embed_text(self, text: str) -> str:
        return text

    def get_cosine_similarity(self, embedding1: str, embedding2: str) -> float:
        pair = (embedding1, embedding2)
        similarities = {
            ("s1 one two", "s2 one two"): 0.9,
            ("s2 one two", "s3 one two"): 0.1,
            ("s3 one two", "s4 one two"): 0.8,
            ("s4 one two", "s5 one two"): 0.7,
        }
        return similarities[pair]


def test_oversized_semantic_chunk_splits_recursively_at_largest_gap(monkeypatch):
    monkeypatch.setattr(
        data_indexer,
        "sent_tokenize",
        lambda text: [
            "s1 one two",
            "s2 one two",
            "s3 one two",
            "s4 one two",
            "s5 one two",
        ],
    )
    config = IndexingConfig(
        similarity_threshold=0.0,
        overlap_sentences=0,
        min_chunk_length=0,
        max_chunk_length=6,
    )
    indexer = DataIndexer(FakeEmbeddingService(), config)

    chunks = indexer._semantic_chunking("ignored")

    assert chunks == [
        "s1 one two s2 one two",
        "s3 one two s4 one two",
        "s5 one two",
    ]


def test_single_oversized_sentence_splits_by_token_budget(monkeypatch):
    monkeypatch.setattr(
        data_indexer,
        "sent_tokenize",
        lambda text: ["one two three four five"],
    )
    config = IndexingConfig(
        similarity_threshold=0.0,
        overlap_sentences=0,
        min_chunk_length=0,
        max_chunk_length=2,
    )
    indexer = DataIndexer(FakeEmbeddingService(), config)

    chunks = indexer._semantic_chunking("ignored")

    assert chunks == ["one two", "three four", "five"]
