import os
import re
import logging
import requests
import time
from typing import Dict, List, Tuple
from collections import defaultdict
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from sentence_transformers import SentenceTransformer, util
from difflib import SequenceMatcher


class PlagiarismChecker:
    """
    Handles plagiarism detection using SerpAPI-based internet search and multiple strategies
    for student submission comparisons: TF-IDF, Sentence-BERT semantic similarity, N-gram Jaccard,
    and optionally Levenshtein similarity.
    """

    def __init__(self, use_semantic: bool = True, use_ngrams: bool = True, use_levenshtein: bool = False):
        self.serpapi_key = os.getenv("SERPAPI_KEY")
        self.search_url = "https://serpapi.com/search.json"
        self.use_semantic = use_semantic
        self.use_ngrams = use_ngrams
        self.use_levenshtein = use_levenshtein

        logging.info(f"Loaded SERPAPI_KEY: {'Set' if self.serpapi_key else 'Not Set'}")

        if self.use_semantic:
            self.semantic_model = SentenceTransformer("all-MiniLM-L6-v2")

    def check_internet(self, text: str) -> Tuple[float, List[str]]:
        """
        Searches internet for plagiarism using SerpAPI.

        Args:
            text (str): Text to check.

        Returns:
            Tuple[float, List[str]]: Plagiarism score (0-100) and list of matching URLs.
        """
        if not self.serpapi_key:
            raise ValueError("SERPAPI_KEY not set")

        params = {
            "engine": "google",
            "q": text[:200],
            "api_key": self.serpapi_key
        }

        retries = 3
        delay = 1 

        for attempt in range(retries):
            try:
                response = requests.get(self.search_url, params=params, timeout=10)
                response.raise_for_status()
                results = response.json().get("organic_results", [])

                matched_urls = []
                for r in results:
                    snippet = r.get("snippet", "")
                    link = r.get("link", "")
                    if self._is_similar(text, snippet) and link:
                        matched_urls.append(link)

                score = min(100, len(matched_urls) * 25)
                return score, matched_urls

            except requests.exceptions.RequestException as e:
                logging.warning(f"SerpAPI request failed on attempt {attempt + 1}: {e}")
                time.sleep(delay)
                delay *= 2

        logging.error("SerpAPI request failed after retries")
        return 0.0, []

    def check_between_students(self, submissions: Dict[str, str]) -> Dict[str, List[Tuple[str, float]]]:
        """
        Checks plagiarism between student submissions using several similarity methods.

        Args:
            submissions (Dict[str, str]): Mapping of student ID to submission text.

        Returns:
            Dict[str, List[Tuple[str, float]]]: Plagiarism pairs with scores.
        """
        results = defaultdict(list)
        student_ids = list(submissions.keys())
        texts = list(submissions.values())

        # Compute TF-IDF cosine similarity matrix
        tfidf_matrix = TfidfVectorizer().fit_transform(texts)
        tfidf_sim = cosine_similarity(tfidf_matrix)

        # Optionally, parallelize this nested loop for large datasets
        for i in range(len(student_ids)):
            for j in range(i + 1, len(student_ids)):
                score = 0
                reasons = []

                # TF-IDF similarity check
                if tfidf_sim[i][j] >= 0.75:
                    score += 0.4
                    reasons.append("TF-IDF")

                    # Sentence-BERT semantic similarity
                    if self.use_semantic:
                        sem_score = self._semantic_similarity(texts[i], texts[j])
                        if sem_score >= 0.75:
                            score += 0.3
                            reasons.append("Semantic")

                    # N-gram Jaccard similarity
                    if self.use_ngrams:
                        jaccard = self._jaccard_similarity(texts[i], texts[j])
                        if jaccard >= 0.4:
                            score += 0.2
                            reasons.append("N-gram")

                    # Levenshtein similarity
                    if self.use_levenshtein:
                        lev = self._levenshtein_similarity(texts[i], texts[j])
                        if lev >= 0.75:
                            score += 0.1
                            reasons.append("Levenshtein")

                if score >= 0.5:
                    results[student_ids[i]].append((student_ids[j], round(score * 100, 2)))
                    results[student_ids[j]].append((student_ids[i], round(score * 100, 2)))

        return dict(results)

    def _semantic_similarity(self, a: str, b: str) -> float:
        emb1 = self.semantic_model.encode(a, convert_to_tensor=True)
        emb2 = self.semantic_model.encode(b, convert_to_tensor=True)
        # Extract scalar similarity
        return util.pytorch_cos_sim(emb1, emb2)[0][0].item()

    def _jaccard_similarity(self, a: str, b: str, n: int = 5) -> float:
        def ngrams(text: str, n: int) -> set:
            words = text.lower().split()
            return set(tuple(words[i:i + n]) for i in range(len(words) - n + 1))

        set1 = ngrams(a, n)
        set2 = ngrams(b, n)
        union = set1 | set2
        if not union:
            return 0.0
        return len(set1 & set2) / len(union)

    def _levenshtein_similarity(self, a: str, b: str) -> float:
        return SequenceMatcher(None, a, b).ratio()

    def _is_similar(self, a: str, b: str) -> bool:
        a_words = set(re.findall(r'\w+', a.lower()))
        b_words = set(re.findall(r'\w+', b.lower()))
        if not a_words or not b_words:
            return False
        overlap = len(a_words & b_words) / max(len(a_words), 1)
        return overlap > 0.4
