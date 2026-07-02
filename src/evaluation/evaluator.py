import json
import ollama
from common.datatypes import EvaluationResult, GeneratedAnswer

class Evaluator:
    def __init__(self, model: str = "gemma4:e2b"):
        self.model = model

    def evaluate(self, query: str, context: list, answer: GeneratedAnswer) -> EvaluationResult:
        """
        Evaluates the RAG pipeline by calculating Context Relevance, Faithfulness, and Answer Relevance.
        """
        # Fallback, falls der Generator schon vorher abgebrochen hat
        if not answer.content or "I don't have enough information" in answer.content:
            return EvaluationResult(
                context_relevance=0.0,
                faithfulness=0.0,
                answer_relevance=0.0,
                total_score=0.0,
                feedback="Pipeline aborted early: No meaningful answer could be generated."
            )

        # 1. Den Text aus den abgerufenen Chunks extrahieren
        # (Dein Retriever gibt eine Liste von Tuples (DBChunk, score) zurück)
        context_texts = []
        for item in context:
            if isinstance(item, tuple):
                chunk = item[0] # Das DBChunk-Objekt extrahieren
                # Prüfen, ob es ein Dictionary oder ein Objekt ist
                content = chunk.get("content", "") if isinstance(chunk, dict) else chunk.content
                context_texts.append(str(content))
            else:
                # Falls direkt DBChunks übergeben wurden
                content = item.get("content", "") if isinstance(item, dict) else item.content
                context_texts.append(str(content))
                
        joined_context = "\n\n---\n\n".join(context_texts)

        # 2. Der Prompt für den LLM-Judge (mit JSON-Zwang)
        prompt = f"""You are an expert AI auditor evaluating a Retrieval-Augmented Generation (RAG) system.
        Evaluate the system performance based on the following three inputs:
        
        1. USER QUERY: {query}
        2. RETRIEVED CONTEXT: {joined_context}
        3. AI ANSWER: {answer.content}
        
        Provide three distinct scores between 0.0 (poor) and 1.0 (perfect):
        - "context_relevance": Is the RETRIEVED CONTEXT helpful to answer the USER QUERY?
        - "faithfulness": Is the AI ANSWER strictly based on the RETRIEVED CONTEXT without making things up?
        - "answer_relevance": Does the AI ANSWER directly address the USER QUERY?
        
        Calculate the "total_score" as the average of these three.
        Provide a concise "feedback" explaining the scores.
        
        Output ONLY a valid JSON object in this exact format:
        {{
            "context_relevance": 0.9,
            "faithfulness": 1.0,
            "answer_relevance": 0.8,
            "total_score": 0.9,
            "feedback": "Your explanation here."
        }}
        """

        try:
            # 3. Ollama aufrufen (WICHTIG: format="json")
            response = ollama.chat(
                model=self.model,
                messages=[{"role": "user", "content": prompt}],
                format="json" 
            )
            
            # 4. JSON-Antwort in ein Python-Dictionary umwandeln
            result_dict = json.loads(response["message"]["content"])
            
            # 5. Das befüllte EvaluationResult-Objekt zurückgeben
            return EvaluationResult(
                context_relevance=float(result_dict.get("context_relevance", 0.0)),
                faithfulness=float(result_dict.get("faithfulness", 0.0)),
                answer_relevance=float(result_dict.get("answer_relevance", 0.0)),
                total_score=float(result_dict.get("total_score", 0.0)),
                feedback=result_dict.get("feedback", "No feedback provided.")
            )
            
        except Exception as e:
            return EvaluationResult(
                context_relevance=0.0,
                faithfulness=0.0,
                answer_relevance=0.0,
                total_score=0.0,
                feedback=f"Evaluation failed due to LLM parsing error: {str(e)}"
            )