from typing import Dict, List, Optional


class GradingResult:
    """
    Encapsulates the detailed result of grading a single student's assignment.

    Attributes:
        student_id (str): Unique identifier for the student.
        assignment_id (str): Unique identifier for the assignment.
        rubric_scores (Dict[str, float]): Scores per rubric criterion.
        final_grade (float): Aggregate final grade (usually 0-100).
        feedback (str): Text feedback for the student.
        plagiarism_score (float): Score indicating likelihood of plagiarism.
        source_matches (List[str]): IDs of matched peer submissions.
        internet_sources (List[str]): URLs or sources detected during internet plagiarism check.
        rubric_explanations (Dict[str, str]): Explanations per rubric criterion.
    """

    def __init__(
        self,
        student_id: str,
        assignment_id: str,
        rubric_scores: Dict[str, float],
        final_grade: float,
        feedback: str,
        plagiarism_score: float = 0.0,
        source_matches: Optional[List[str]] = None,
        internet_sources: Optional[List[str]] = None,
        rubric_explanations: Optional[Dict[str, str]] = None
    ):
        self.student_id = student_id
        self.assignment_id = assignment_id
        self.rubric_scores = rubric_scores
        self.final_grade = final_grade
        self.feedback = feedback
        self.plagiarism_score = plagiarism_score
        self.source_matches = source_matches or []
        self.internet_sources = internet_sources or []
        self.rubric_explanations = rubric_explanations or {}

    def short_feedback(self) -> str:
        """
        Provides a brief qualitative feedback comment based on final grade.

        Returns:
            str: Brief feedback message.
        """
        if self.final_grade >= 80:
            return "Excellent work! Your answer shows deep understanding and clarity."
        elif self.final_grade >= 60:
            return "Good effort, though some improvements can be made in accuracy or structure."
        elif self.final_grade >= 40:
            return "Your answer is acceptable but has noticeable issues."
        else:
            return "Your answer lacks key elements and needs significant improvement."

    def to_dict(self) -> Dict:
        """
        Serializes the grading result to a dictionary.

        Returns:
            Dict: Dictionary representation of the grading result.
        """
        return {
            "student_id": self.student_id,
            "assignment_id": self.assignment_id,
            "rubric_scores": self.rubric_scores,
            "rubric_explanations": self.rubric_explanations,
            "final_grade": self.final_grade,
            "feedback": self.feedback,
            "plagiarism_score": self.plagiarism_score,
            "source_matches": self.source_matches,
            "internet_sources": self.internet_sources,
        }
