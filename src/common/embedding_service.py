import os

from common.datatypes import EmbeddingVector
from sentence_transformers import SentenceTransformer, util


class EmbeddingService:
    def __init__(self, model_name: str | None = None) -> None:
        self.model = SentenceTransformer(model_name or os.environ.get("EMBEDDING_MODEL", "all-MiniLM-L6-v2"))

    def embed_text(self, text: str) -> EmbeddingVector:
        return self.model.encode(text, convert_to_tensor=True)

    def get_cosine_similarity(self, embedding1: EmbeddingVector, embedding2: EmbeddingVector) -> float:
        return float(util.cos_sim(embedding1, embedding2))

    def get_meaning(self, embedding: EmbeddingVector) -> str:
        raise NotImplementedError
