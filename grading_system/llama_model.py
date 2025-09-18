import os
import json
import re
import requests
from typing import Dict, Optional
from dotenv import load_dotenv
from .base_model import BaseModel

load_dotenv()


GROQ_API_KEY = os.getenv("GROQ_API_KEY")
GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions"
LLAMA_MODEL = "llama3-70b-8192"


class LlamaModel(BaseModel):
    def __init__(self):
        self.api_key = GROQ_API_KEY
        self.api_url = GROQ_API_URL
        self.model_name = LLAMA_MODEL

    def evaluate(
        self,
        student_answer: str,
        ideal_answer: Optional[str] = None,
        topic_title: Optional[str] = None
    ) -> Dict[str, float]:
        rubric_keys = [
            "clarity", "structure", "accuracy", "grammar",
            "coherence", "topic_relevance", "confidence", "length_score"
        ]

        if not self.api_key:
            raise ValueError("GROQ_API_KEY not set")

        prompt = self._build_prompt(student_answer, ideal_answer, topic_title)

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }

        payload = {
            "model": self.model_name,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "You are an educational AI assistant trained to evaluate "
                        "student answers strictly based on rubrics. Return scores only in JSON."
                    )
                },
                {
                    "role": "user",
                    "content": prompt
                },
            ],
            "temperature": 0.2
        }

        try:
            response = requests.post(self.api_url, headers=headers, json=payload)
            response.raise_for_status()
            data = response.json()

            reply = data.get("choices", [{}])[0].get("message", {}).get("content", "{}")

            # Extract JSON object from the reply
            try:
                json_str = re.search(r"\{.*\}", reply, re.DOTALL).group()
                scores = json.loads(json_str)
            except Exception as e:
                print(f"⚠️ Could not parse response JSON: {reply}")
                scores = {}

            # Ensure all rubric keys exist and scores are floats
            final_scores = {k: float(scores.get(k, 0)) for k in rubric_keys}
            return final_scores

        except Exception as e:
            print(f"LLaMA Evaluation Error: {e}")
            return {k: 0 for k in rubric_keys}

    def _build_prompt(
        self,
        student_answer: str,
        ideal_answer: Optional[str],
        topic_title: Optional[str] = None
    ) -> str:
        rubric_guide = """
Evaluate the student's answer on the following criteria (each 0-100):
- clarity: Is the writing easy to follow?
- structure: Is the answer organized logically?
- accuracy: Are the facts and information correct?
- grammar: Are there grammatical or spelling errors?
- coherence: Does the answer flow and make sense?
- topic_relevance: Is the answer relevant to the given topic?
- confidence: How confident are you in your grading (0-100)?
- length_score: Is the answer sufficiently detailed?

Return your response in JSON format like this:
{
  "clarity": 80,
  "structure": 75,
  "accuracy": 70,
  "grammar": 85,
  "coherence": 80,
  "topic_relevance": 90,
  "confidence": 95,
  "length_score": 85
}
"""
        prompt = rubric_guide.strip()
        prompt += f"\n\nIdeal Answer:\n{ideal_answer if ideal_answer else 'No ideal answer provided'}"
        if topic_title:
            prompt += f"\n\nTopic Title:\n{topic_title}"
        prompt += f"\n\nStudent Answer:\n{student_answer.strip()}"
        return prompt
