import ollama as ollama_lib


class OllamaLLMProvider:
    def __init__(self, host: str = "http://localhost:11434", model: str = "llama3.2"):
        self._client = ollama_lib.Client(host=host)
        self._model = model

    def generate(self, prompt: str) -> str:
        response = self._client.generate(model=self._model, prompt=prompt)
        return response.response
