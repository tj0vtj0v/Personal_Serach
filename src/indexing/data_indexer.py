from common.datatypes import DBChunk, DocumentData
from common.embedding_service import EmbeddingService
from common.config import IndexingConfig
from database.chunk_store import write_chunks
from nltk.tokenize import sent_tokenize

SentenceRange = tuple[int, int]


class DataIndexer:

    def __init__(self, embedding_service: EmbeddingService, config: IndexingConfig | None = None):
        """
        Initialize the DataIndexer with an embedding service and a
        sentence-transformer model for semantic operations.

        Args:
            embedding_service: Service used to persist or query embeddings.
        """
        self.embedding_service = embedding_service
        self.config = config or IndexingConfig()

    def index_data(self, document: DocumentData) -> list[DBChunk]:
        """
        Chunk a document semantically and encode each chunk into an embedding.

        Args:
            document: The source document to index.

        Returns:
            A list of DBChunk objects, each containing the chunk text,
            its embedding, and metadata from the source document.
        """
        db_chunks = self.build_chunks(document)
        write_chunks(db_chunks)
        return db_chunks

    def build_chunks(self, document: DocumentData) -> list[DBChunk]:
        """Build chunk records for a document section without persisting them."""
        chunk_texts = self._semantic_chunking(document.content)
        embeddings = [self.embedding_service.embed_text(chunk) for chunk in chunk_texts]
        return [
            DBChunk(
                file_path=document.file_path,
                content=chunk,
                last_modified_at=document.last_modified_at,
                metadata=document.metadata,
                embedding=embedding.tolist() if hasattr(embedding, "tolist") else embedding,
            )
            for chunk, embedding in zip(chunk_texts, embeddings)
        ]

    def _semantic_chunking(
        self,
        text: str,
        similarity_threshold: float | None = None,
        overlap_sentences: int | None = None,
        min_chunk_length: int | None = None,
        max_chunk_length: int | None = None,
    ) -> list[str]:
        """
        Split text into chunks based on semantic similarity between sentences.
        A new chunk starts when similarity between adjacent sentences drops below `similarity_threshold`.

        Args:   
            text: Input text to chunk.
            similarity_threshold: Threshold for starting a new chunk.
            overlap_sentences: Sentences to overlap between chunks.
            min_chunk_length: Minimum token count before merging.
            max_chunk_length: Maximum token count before recursively splitting.

        Returns:
            List of text chunks.
        """
        similarity_threshold = (
            self.config.similarity_threshold if similarity_threshold is None else similarity_threshold
        )
        overlap_sentences = self.config.overlap_sentences if overlap_sentences is None else overlap_sentences
        min_chunk_length = self.config.min_chunk_length if min_chunk_length is None else min_chunk_length
        max_chunk_length = self.config.max_chunk_length if max_chunk_length is None else max_chunk_length

        if not text or not text.strip():
            return []

        sentences = sent_tokenize(text.strip())

        if not sentences or sentences == []:
            return []

        embeddings = [self.embedding_service.embed_text(sentence) for sentence in sentences]

        similarities = [
            self.embedding_service.get_cosine_similarity(embeddings[i], embeddings[i + 1])
            for i in range(len(embeddings) - 1)
        ]

        ranges: list[SentenceRange] = []
        current_start = 0

        for i, sim in enumerate(similarities):
            if sim < similarity_threshold:
                ranges.append((current_start, i + 1))
                current_start = max(0, i + 1 - overlap_sentences)

        ranges.append((current_start, len(sentences)))

        if len(ranges) > 1 and self._count_tokens(self._join_sentences(sentences, ranges[-1])) < min_chunk_length:
            previous_start, _ = ranges[-2]
            _, last_end = ranges[-1]
            ranges[-2] = (previous_start, last_end)
            ranges.pop()

        split_ranges = self._split_oversized_ranges(sentences, similarities, ranges, max_chunk_length)

        chunks = []
        for start, end in split_ranges:
            chunk = self._join_sentences(sentences, (start, end))
            if self._count_tokens(chunk) <= max_chunk_length or start + 1 < end:
                chunks.append(chunk)
            else:
                chunks.extend(self._split_oversized_sentence(chunk, max_chunk_length))

        return chunks

    def _split_oversized_ranges(
        self,
        sentences: list[str],
        similarities: list[float],
        ranges: list[SentenceRange],
        max_chunk_tokens: int,
    ) -> list[SentenceRange]:
        if max_chunk_tokens <= 0:
            return ranges

        split_ranges: list[SentenceRange] = []
        for sentence_range in ranges:
            split_ranges.extend(
                self._split_range_recursively(sentences, similarities, sentence_range, max_chunk_tokens)
            )
        return split_ranges

    def _split_range_recursively(
        self,
        sentences: list[str],
        similarities: list[float],
        sentence_range: SentenceRange,
        max_chunk_tokens: int,
    ) -> list[SentenceRange]:
        start, end = sentence_range
        text = self._join_sentences(sentences, sentence_range)
        if self._count_tokens(text) <= max_chunk_tokens or end - start <= 1:
            return [sentence_range]

        split_at = self._largest_semantic_gap(similarities, sentence_range)
        left = (start, split_at)
        right = (split_at, end)
        return (
            self._split_range_recursively(sentences, similarities, left, max_chunk_tokens)
            + self._split_range_recursively(sentences, similarities, right, max_chunk_tokens)
        )

    def _largest_semantic_gap(self, similarities: list[float], sentence_range: SentenceRange) -> int:
        start, end = sentence_range
        boundary_indexes = range(start, end - 1)
        weakest_boundary = min(boundary_indexes, key=lambda index: similarities[index])
        return weakest_boundary + 1

    def _join_sentences(self, sentences: list[str], sentence_range: SentenceRange) -> str:
        start, end = sentence_range
        return " ".join(sentences[start:end])

    def _count_tokens(self, text: str) -> int:
        tokenizer = getattr(getattr(self.embedding_service, "model", None), "tokenizer", None)
        if tokenizer is not None:
            token_ids = tokenizer.encode(text, add_special_tokens=False)
            return len(token_ids)
        return len(text.split())

    def _split_oversized_sentence(self, sentence: str, max_chunk_tokens: int) -> list[str]:
        if max_chunk_tokens <= 0 or self._count_tokens(sentence) <= max_chunk_tokens:
            return [sentence]

        tokenizer = getattr(getattr(self.embedding_service, "model", None), "tokenizer", None)
        if tokenizer is None:
            return self._split_words(sentence, max_chunk_tokens)

        token_ids = tokenizer.encode(sentence, add_special_tokens=False)
        return [
            tokenizer.decode(token_ids[i:i + max_chunk_tokens], skip_special_tokens=True).strip()
            for i in range(0, len(token_ids), max_chunk_tokens)
        ]

    def _split_words(self, text: str, max_words: int) -> list[str]:
        words = text.split()
        if not words:
            return []
        if max_words <= 0:
            return [text]
        return [
            " ".join(words[i:i + max_words])
            for i in range(0, len(words), max_words)
        ]

    
