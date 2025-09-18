import re
import json
from typing import Dict, Optional
from sentence_transformers import SentenceTransformer, util
from .base_model import BaseModel

class MiniLMModel(BaseModel):
    def __init__(self):
        self.model = SentenceTransformer("all-MiniLM-L6-v2")

    def evaluate(self, student_answer: str, ideal_answer: Optional[str] = None, topic_title: Optional[str] = None) -> Dict[str, float]:
        rubric_keys = [
            "clarity", "structure", "accuracy", "grammar",
            "coherence", "topic_relevance", "confidence", "length_score"
        ]
        scores = {}

        # Accuracy via semantic similarity
        if ideal_answer:
            sim_score = self._semantic_similarity(student_answer, ideal_answer)
            scores["accuracy"] = round(sim_score * 100, 2)
        else:
            scores["accuracy"] = 0

        # Clarity & structure heuristics
        scores["clarity"] = self._measure_clarity(student_answer)
        scores["structure"] = self._measure_structure(student_answer)

        # Grammar (heuristic)
        scores["grammar"] = self._estimate_grammar(student_answer)

        # Coherence (semantic similarity between sentences)
        scores["coherence"] = self._measure_coherence(student_answer)

        # Topic relevance
        if topic_title:
            topic_sim = self._semantic_similarity(student_answer, topic_title)
            scores["topic_relevance"] = round(topic_sim * 100, 2)
        else:
            scores["topic_relevance"] = 0

        # Confidence estimation
        if ideal_answer:
            scores["confidence"] = 90 if scores["accuracy"] > 70 else 60
        else:
            scores["confidence"] = 70

        # Length score
        scores["length_score"] = self._measure_length(student_answer)

        # Fill in any missing rubric keys to ensure output consistency
        final_scores = {k: float(scores.get(k, 0)) for k in rubric_keys}
        return final_scores

    def _semantic_similarity(self, a: str, b: str) -> float:
        emb1 = self.model.encode(a, convert_to_tensor=True)
        emb2 = self.model.encode(b, convert_to_tensor=True)
        # Use item() for scalar extraction
        return float(util.pytorch_cos_sim(emb1, emb2)[0][0].item())

    def _measure_clarity(self, text: str) -> float:
        sentences = [s.strip() for s in re.split(r'[.!?]', text) if len(s.strip()) > 0]
        words = text.split()
        avg_len = len(words) / (len(sentences) if sentences else 1)
        clarity = max(100 - avg_len * 2, 50)
        return round(clarity, 2)

    def _measure_structure(self, text: str) -> float:
        score = 50
        lowered = text.lower()
        if any(x in lowered for x in ["introduction", "firstly", "to begin"]):
            score += 15
        if any(x in lowered for x in ["conclusion", "finally", "in summary"]):
            score += 15
        if len(text.split()) > 100:
            score += 10
        return min(score, 100)

    def _estimate_grammar(self, text: str) -> float:
        error_regex = r"\b(teh|definately|recieve|becuase)\b"
        mistakes = len(re.findall(error_regex, text.lower()))
        penalty = mistakes * 5
        return max(100 - penalty, 60)

    def _measure_coherence(self, text: str) -> float:
        sentences = [s.strip() for s in re.split(r'[.!?]', text) if len(s.strip()) > 5]
        if len(sentences) < 2:
            return 70.0
        embeddings = self.model.encode(sentences, convert_to_tensor=True)
        # Compute average pairwise similarity (excluding self-similarity)
        sim_matrix = util.pytorch_cos_sim(embeddings, embeddings)
        sum_sim = float(sim_matrix.sum().item()) - len(sentences)  # subtract diagonal (self)
        avg_sim = sum_sim / (len(sentences) * (len(sentences) - 1)) if len(sentences) > 1 else 1.0
        return round(avg_sim * 100, 2)

    def _measure_length(self, text: str) -> float:
        word_count = len(text.split())
        if word_count < 30:
            return 50.0
        elif word_count > 300:
            return 90.0
        else:
            return round(70 + (word_count - 30) / 3, 2)

    def _score_without_ideal(self, text: str) -> Dict[str, float]:
        # All internal heuristics, no ideal answer
        return {
            "clarity": self._measure_clarity(text),
            "structure": self._measure_structure(text),
            "accuracy": 60.0,
            "grammar": self._estimate_grammar(text),
            "coherence": self._measure_coherence(text),
            "topic_relevance": 60.0,
            "confidence": 60.0,
            "length_score": self._measure_length(text)
        }
