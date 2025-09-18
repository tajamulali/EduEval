from typing import Dict


class RubricScorer:
    """
    Calculates the final grade based on rubric scores
    and provides explanation per criterion.

    Attributes:
        criteria (List[str]): List of rubric criteria for scoring.
    """

    def __init__(self):
        """
        Initializes the RubricScorer with predefined criteria.
        """
        self.criteria = [
            "clarity",
            "structure",
            "accuracy",
            "grammar",
            "coherence",
            "topic_relevance",
            "confidence",
            "length_score"
        ]

    def compute_final_grade(self, scores: Dict[str, float]) -> float:
        """
        Computes the final grade by averaging valid rubric scores.

        Args:
            scores (Dict[str, float]): Dictionary of scores per rubric criterion.

        Returns:
            float: Normalized average grade out of 100.
        """
        if not scores:
            return 0.0

        valid_scores = [
            min(float(scores[key]), 100.0) for key in self.criteria if key in scores
        ]

        if not valid_scores:
            return 0.0

        average = sum(valid_scores) / len(valid_scores)
        return round(average, 2)

    def generate_explanations(self, scores: Dict[str, float]) -> Dict[str, str]:
        """
        Generates textual feedback per rubric criterion based on score.

        Args:
            scores (Dict[str, float]): Dictionary of rubric scores.

        Returns:
            Dict[str, str]: Feedback messages per rubric criterion.
        """
        explanations = {}

        for key, value in scores.items():
            score = float(value)
            if score >= 90:
                explanations[key] = "✅ Excellent in this area."
            elif score >= 75:
                explanations[key] = "👍 Good, minor improvements needed."
            elif score >= 60:
                explanations[key] = "🟡 Fair, consider improving."
            elif score >= 40:
                explanations[key] = "⚠️ Below expectations, needs work."
            else:
                explanations[key] = "❌ Poor, significant improvement needed."

        return explanations
