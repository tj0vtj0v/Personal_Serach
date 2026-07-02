from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from common.datatypes import GeneratedAnswer
from generation.answer_generator import AnswerGenerator
from retrieval.data_retriever import DataRetriever


@dataclass(frozen=True)
class ApiConfig:
    model: str = "librechat-default"
    chat_completions_path: str = "/v1/chat/completions"
    health_path: str = "/health"
    allow_streaming: bool = False


class ApiError(Exception):
    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class LibreChatApi:
    def __init__(self, retriever: DataRetriever, answer_generator: AnswerGenerator, config: ApiConfig | None = None):
        self.retriever = retriever
        self.answer_generator = answer_generator
        self.config = config or ApiConfig()

    def health(self) -> dict[str, Any]:
        return {"status": "ok", "service": "pareto4proc2-api"}

    def handle_chat_completions(self, request_data: dict[str, Any]) -> dict[str, Any]:
        query = self._extract_query(request_data)

        context = self.retriever.get_data(query)
        answer = self.answer_generator.generate_answer(query, context)
        return self._serialize_chat_completion(query, answer)

    def _extract_query(self, request_data: dict[str, Any]) -> str:
        direct_query = request_data.get("query")
        if isinstance(direct_query, str) and direct_query.strip():
            return direct_query.strip()

        messages = request_data.get("messages")
        if not isinstance(messages, list) or not messages:
            raise ApiError("Request must contain messages or query", status_code=400)

        for message in reversed(messages):
            if not isinstance(message, dict):
                continue
            if message.get("role") != "user":
                continue
            content = message.get("content")
            text = self._stringify_message_content(content)
            if text:
                return text

        raise ApiError("No user message with content found", status_code=400)

    def _stringify_message_content(self, content: Any) -> str:
        if isinstance(content, str):
            return content.strip()

        if isinstance(content, list):
            pieces: list[str] = []
            for item in content:
                if isinstance(item, str):
                    if item.strip():
                        pieces.append(item.strip())
                    continue
                if not isinstance(item, dict):
                    continue
                text = item.get("text")
                if isinstance(text, str) and text.strip():
                    pieces.append(text.strip())
            return "\n".join(pieces).strip()

        return ""

    def _serialize_chat_completion(self, query: str, answer: GeneratedAnswer) -> dict[str, Any]:
        created_at = int(datetime.now(tz=timezone.utc).timestamp())
        completion_id = f"chatcmpl-{uuid4().hex}"
        content = self._format_answer_content(answer)
        return {
            "id": completion_id,
            "object": "chat.completion",
            "created": created_at,
            "model": self.config.model,
            "choices": [
                {
                    "index": 0,
                    "message": {
                        "role": "assistant",
                        "content": content,
                    },
                    "finish_reason": "stop",
                }
            ],
            "usage": {
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "total_tokens": 0,
            },
            "query": query,
            "sources": answer.sources,
            "images": answer.images,
        }

    def _format_answer_content(self, answer: GeneratedAnswer) -> str:
        if not answer.sources:
            return answer.content

        sources = "\n".join(f"- {source}" for source in answer.sources)
        return f"{answer.content}\n\nSources:\n{sources}"
