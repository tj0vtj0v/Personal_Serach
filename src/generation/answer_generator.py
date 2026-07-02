from pathlib import Path
import re
from typing import Any

from common.config import GenerationConfig
from common.datatypes import GeneratedAnswer
import ollama

class AnswerGenerator:
    """Generates answers to queries based on retrieved context chunks using an LLM."""
    def __init__(
        self,
        model: str | None = None,
        max_context_chunks: int | None = None,
        system_prompt: str | None = None,
        config: GenerationConfig | None = None,
    ):
        """Stores the model name and generation settings."""
        config = config or GenerationConfig()
        self.max_context_chunks = config.max_context_chunks if max_context_chunks is None else max_context_chunks
        self.model = config.model if model is None else model
        self.system_prompt = config.system_prompt if system_prompt is None else system_prompt

    def generate_answer(self, query: str, context: list[tuple[dict[str, Any], float]]) -> GeneratedAnswer:
        """Generate an answer to the query using relevant context chunks, citing sources."""
        if not context:
            return GeneratedAnswer(
                content="I don't have enough information in the knowledge base to answer this question.",
                sources=[],
                images=[],
            )

        relevant_context = context[:self.max_context_chunks]

        if not relevant_context:
            return GeneratedAnswer(
                content="I don't have enough information in the knowledge base to answer this question.",
                sources=[],
                images=[],
            )
        
        context_text = "\n\n".join(
            f"Source: {self._format_source(item)}\nContent: {item['content']}"
            for item, score in relevant_context
        )
        prompt = f"""{self.system_prompt}

Context:
{context_text}

Question: {query}

Answer:"""
        
        response = ollama.chat(
            model=self.model,
            messages=[{"role": "user", "content": prompt}],
        )

        answer_text = response["message"]["content"]
        allowed_sources = [self._format_source(chunk) for chunk, score in relevant_context]
        sources = self._extract_used_sources(answer_text, allowed_sources)

        return GeneratedAnswer(
            content=answer_text,
            sources=sources,
            images=[],
        )

    def _format_source(self, chunk: dict[str, Any]) -> str:
        file_name = Path(chunk["file_path"]).name
        metadata = chunk.get("metadata") or {}
        page_number = metadata.get("page_number")

        if page_number is None:
            return file_name

        return f"{file_name} Seite {page_number}"

    def _extract_used_sources(self, answer_text: str, allowed_sources: list[str]) -> list[str]:
        cited_labels = re.findall(r"\[([^\]]+)\]", answer_text)
        used_sources = []

        for cited_label in cited_labels:
            cited_label = cited_label.strip()
            if cited_label in allowed_sources and cited_label not in used_sources:
                used_sources.append(cited_label)

        return used_sources
