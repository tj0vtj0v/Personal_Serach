from common.datatypes import DocumentData
from generation.answer_generator import AnswerGenerator
from retrieval.data_retriever import DataRetriever
from common.embedding_service import EmbeddingService

if __name__ == "__main__":
    query = "Please name the six major classes of nutrients"
    embedding_service = EmbeddingService()
    data_retriever = DataRetriever(embedding_service)
    answer_generator = AnswerGenerator(model = "llama3.2:3b")
    answer = answer_generator.generate_answer(query, data_retriever.get_data(query))
    print(answer.content)