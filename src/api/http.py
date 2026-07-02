from __future__ import annotations

from http.server import BaseHTTPRequestHandler, HTTPServer
from json import JSONDecodeError, dumps, loads
from typing import Any, Type
from urllib.parse import urlparse

from api.service import ApiError, LibreChatApi


def create_api_handler(api: LibreChatApi) -> Type[BaseHTTPRequestHandler]:
    class ApiRequestHandler(BaseHTTPRequestHandler):
        server_version = "Pareto4Proc2API/0.1"

        def do_GET(self) -> None:
            path = self._request_path()
            if path == api.config.health_path:
                self._send_json(200, api.health())
                return
            self._send_json(404, {"error": {"message": "Not found"}})

        def do_POST(self) -> None:
            path = self._request_path()
            if path != api.config.chat_completions_path:
                self._send_json(404, {"error": {"message": "Not found"}})
                return

            try:
                payload = self._read_json_body()
                response = api.handle_chat_completions(payload)
                if payload.get("stream") is True:
                    self._send_chat_completion_stream(response)
                    return
                self._send_json(200, response)
            except ApiError as error:
                self._send_json(error.status_code, {"error": {"message": error.message}})
            except Exception:
                self._send_json(500, {"error": {"message": "Internal server error"}})

        def log_message(self, format: str, *args: Any) -> None:
            return

        def _request_path(self) -> str:
            return urlparse(self.path).path

        def _read_json_body(self) -> dict[str, Any]:
            content_length = int(self.headers.get("Content-Length", "0"))
            raw_body = self.rfile.read(content_length) if content_length > 0 else b"{}"
            try:
                payload = loads(raw_body.decode("utf-8"))
            except JSONDecodeError as error:
                raise ApiError("Request body must be valid JSON", status_code=400) from error

            if not isinstance(payload, dict):
                raise ApiError("Request body must be a JSON object", status_code=400)

            return payload

        def _send_json(self, status_code: int, payload: dict[str, Any]) -> None:
            body = dumps(payload).encode("utf-8")
            self.send_response(status_code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _send_chat_completion_stream(self, payload: dict[str, Any]) -> None:
            content = payload["choices"][0]["message"]["content"]
            stream_payloads = [
                {
                    "id": payload["id"],
                    "object": "chat.completion.chunk",
                    "created": payload["created"],
                    "model": payload["model"],
                    "choices": [
                        {"index": 0, "delta": {"role": "assistant"}, "finish_reason": None}
                    ],
                },
                {
                    "id": payload["id"],
                    "object": "chat.completion.chunk",
                    "created": payload["created"],
                    "model": payload["model"],
                    "choices": [
                        {"index": 0, "delta": {"content": content}, "finish_reason": None}
                    ],
                },
                {
                    "id": payload["id"],
                    "object": "chat.completion.chunk",
                    "created": payload["created"],
                    "model": payload["model"],
                    "choices": [
                        {"index": 0, "delta": {}, "finish_reason": "stop"}
                    ],
                },
            ]

            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            for stream_payload in stream_payloads:
                self.wfile.write(f"data: {dumps(stream_payload)}\n\n".encode("utf-8"))
            self.wfile.write(b"data: [DONE]\n\n")

    return ApiRequestHandler


def run_api_server(api: LibreChatApi, host: str = "127.0.0.1", port: int = 8000) -> HTTPServer:
    server = HTTPServer((host, port), create_api_handler(api))
    server.serve_forever()
    return server
