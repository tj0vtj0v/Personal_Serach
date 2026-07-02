import os

from api.http import run_api_server
from api.service import ApiConfig, LibreChatApi
from common.config import load_app_config
from generation.answer_generator import AnswerGenerator
from retrieval.data_retriever import DataRetriever
from retrieval.reranker import CrossEncoderReranker
from common.embedding_service import EmbeddingService


def main() -> None:
    app_config = load_app_config()
    embedding_service = EmbeddingService()
    reranker = None
    if app_config.retrieval.enable_reranking:
        print(f"Loading reranker model: {app_config.retrieval.reranker_model}")
        reranker = CrossEncoderReranker(app_config.retrieval.reranker_model)
        reranker.load()
        print("Reranker model loaded")

    retriever = DataRetriever(embedding_service, app_config.retrieval, reranker)
    answer_generator = AnswerGenerator(config=app_config.generation)
    config = ApiConfig()
    api = LibreChatApi(retriever, answer_generator, config)
    host = os.environ.get("API_HOST", "127.0.0.1")
    port = int(os.environ.get("API_PORT", "8000"))

    print(f"Starting API on {host}:{port}")
    print(f"Health check: GET http://{host}:{port}{config.health_path}")
    print(f"Chat endpoint: POST http://{host}:{port}{config.chat_completions_path}")

    run_api_server(api, host=host, port=port)


if __name__ == "__main__":
    main()
