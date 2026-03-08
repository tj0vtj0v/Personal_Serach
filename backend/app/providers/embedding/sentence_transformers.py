from sentence_transformers import SentenceTransformer


class SentenceTransformersEmbeddingProvider:
    def __init__(self, model_name: str = "nomic-ai/nomic-embed-text-v1.5"):
        self._model = SentenceTransformer(model_name, trust_remote_code=True)
        self._model_name = model_name

    def embed(self, texts: list[str]) -> list[list[float]]:
        vectors = self._model.encode(texts, normalize_embeddings=True, convert_to_numpy=True)
        return vectors.tolist()

    @property
    def model_name(self) -> str:
        return self._model_name
