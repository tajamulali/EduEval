import logging
from typing import Dict, Optional
from .llama_model import LlamaModel
from .minilm_model import MiniLMModel
from .rubric_scorer import RubricScorer
from .grading_result import GradingResult
from .plagiarism_checker import PlagiarismChecker


class AssignmentGrader:
    """
    Grades student assignments using an LLM-based model with a fallback semantic model,
    applies rubric scoring, and checks for plagiarism (internet & peer submissions).
    """

    def __init__(self, use_fallback=True, check_plagiarism=True, plagiarism_threshold=50):
        """
        Initializes the grader with options for fallback and plagiarism checking.

        Args:
            use_fallback (bool): Whether to use fallback MiniLMModel if LlamaModel fails.
            check_plagiarism (bool): Whether to perform plagiarism checks.
            plagiarism_threshold (int): Minimum score (%) to flag plagiarism source matches.
        """
        self.model = LlamaModel()
        self.fallback_model = MiniLMModel() if use_fallback else None
        self.rubric = RubricScorer()
        self.plagiarism_checker = PlagiarismChecker()
        self.check_plagiarism = check_plagiarism
        self.plagiarism_threshold = plagiarism_threshold

    def grade_one(
        self,
        student_id: str,
        assignment_id: str,
        answer: str,
        ideal_answer: Optional[str] = None,
        all_answers: Optional[Dict[str, str]] = None,
        topic_title: Optional[str] = None
    ) -> GradingResult:
        """
        Grades a single student's assignment answer, returning scores, feedback, and plagiarism info.

        Args:
            student_id (str): Unique identifier for the student.
            assignmsent_id (str): Unique identifier for the assignment.
            answer (str): Student's submitted answer text.
            ideal_answer (Optional[str]): Reference ideal answer text.
            all_answers (Optional[Dict[str, str]]): Other student answers for peer plagiarism checking.
            topic_title (Optional[str]): Topic title for additional relevance scoring.

        Returns:
            GradingResult: Encapsulates grading scores, feedback, and plagiarism results.
        """
        try:
            scores = self.model.evaluate(answer, ideal_answer, topic_title)
        except Exception as e:
            logging.warning(f"LLaMA model evaluation failed; fallback activated: {e}")
            if not self.fallback_model:
                raise RuntimeError("Primary model failed and no fallback model set.")
            scores = self.fallback_model.evaluate(answer, ideal_answer, topic_title)

        final_score = self.rubric.compute_final_grade(scores)
        explanations = self.rubric.generate_explanations(scores)
        feedback = GradingResult(student_id, assignment_id, scores, final_score, "").short_feedback()

        plagiarism_score = 0.0
        source_matches = []
        internet_sources = []

        if self.check_plagiarism:
            try:
                # Check internet plagiarism and get matching sources
                plagiarism_score, internet_sources = self.plagiarism_checker.check_internet(answer)
            except Exception as e:
                logging.warning(f"Internet plagiarism check failed: {e}")

            if all_answers:
                try:
                    match_scores = self.plagiarism_checker.check_between_students(all_answers)
                    if student_id in match_scores:
                        # Filter peer source matches by plagiarism threshold
                        source_matches = [
                            sid for sid, score in match_scores[student_id]
                            if score >= self.plagiarism_threshold
                        ]
                        scores_only = [score for _, score in match_scores[student_id]]
                        if scores_only:
                            plagiarism_score = max(plagiarism_score, max(scores_only))
                except Exception as e:
                    logging.warning(f"Peer plagiarism check failed: {e}")

        return GradingResult(
            student_id=student_id,
            assignment_id=assignment_id,
            rubric_scores=scores,
            rubric_explanations=explanations,
            final_grade=final_score,
            feedback=feedback,
            plagiarism_score=plagiarism_score,
            source_matches=source_matches,
            internet_sources=internet_sources
        )

    def grade_batch(
        self,
        submissions: Dict[str, str],
        ideal_answers: Dict[str, str] = {},
        topic_titles: Dict[str, str] = {}
    ) -> Dict[str, GradingResult]:
        """
        Grades a batch of assignment submissions efficiently with optional plagiarism checks.

        Args:
            submissions (Dict[str, str]): Mapping from assignment_id to student answer text.
            ideal_answers (Dict[str, str]): Mapping from topic_id to ideal answer for reference.
            topic_titles (Dict[str, str]): Mapping from topic_id to topic titles for relevance.

        Returns:
            Dict[str, GradingResult]: Mapping assignment_id to detailed grading results.
        """
        results = {}
        match_scores = {}

        # Precompute peer plagiarism matches once if checking plagiarism
        if self.check_plagiarism:
            try:
                match_scores = self.plagiarism_checker.check_between_students(submissions)
            except Exception as e:
                logging.warning(f"Peer plagiarism batch check failed: {e}")
                match_scores = {}

        for assignment_id, answer in submissions.items():
            # Extract topic_id heuristically from assignment_id if formatted as "studentid_topicid"
            topic_id = assignment_id.split("_")[1] if "_" in assignment_id else ""
            ideal = ideal_answers.get(topic_id)
            topic_title = topic_titles.get(topic_id)

            try:
                scores = self.model.evaluate(answer, ideal, topic_title)
            except Exception as e:
                logging.warning(f"LLaMA evaluation failed for {assignment_id}, fallback activated: {e}")
                if not self.fallback_model:
                    raise RuntimeError("Primary model failed and no fallback model set.")
                scores = self.fallback_model.evaluate(answer, ideal, topic_title)

            final_score = self.rubric.compute_final_grade(scores)
            explanations = self.rubric.generate_explanations(scores)
            student_id = assignment_id.split("_")[0] if "_" in assignment_id else ""
            feedback = GradingResult(student_id, assignment_id, scores, final_score, "").short_feedback()

            plagiarism_score = 0.0
            source_matches = []
            internet_sources = []

            if self.check_plagiarism:
                try:
                    plagiarism_score, internet_sources = self.plagiarism_checker.check_internet(answer)
                except Exception as e:
                    logging.warning(f"Internet plagiarism check failed for {assignment_id}: {e}")

                if student_id in match_scores:
                    source_matches = [
                        sid for sid, score in match_scores[student_id]
                        if score >= self.plagiarism_threshold
                    ]
                    scores_only = [score for _, score in match_scores[student_id]]
                    if scores_only:
                        plagiarism_score = max(plagiarism_score, max(scores_only))

            results[assignment_id] = GradingResult(
                student_id=student_id,
                assignment_id=assignment_id,
                rubric_scores=scores,
                rubric_explanations=explanations,
                final_grade=final_score,
                feedback=feedback,
                plagiarism_score=plagiarism_score,
                source_matches=source_matches,
                internet_sources=internet_sources
            )

        return results
