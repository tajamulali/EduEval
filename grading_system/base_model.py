from abc import ABC, abstractmethod
from typing import Dict, Optional

class BaseModel(ABC):
    """
    Abstract base class for grading models.
    Every model must implement evaluate() method.
    """

    @abstractmethod
    def evaluate(
        self, 
        answer: str, 
        ideal_answer: Optional[str] = None
    ) -> Dict[str, float]:
        """
        Evaluates a student's answer and returns rubric-based scores.

        Parameters:
        - answer: The student's response
        - ideal_answer: The reference answer (if provided)

        Returns:
        - Dict containing scores for rubric dimensions (e.g., clarity, structure)
        """
        pass
# grading_system/base_model.py

from abc import ABC, abstractmethod
from typing import Dict, Optional

class BaseModel(ABC):
    """
    Abstract base class for grading models.
    Every model must implement evaluate() method.
    """

    @abstractmethod
    def evaluate(
        self, 
        answer: str, 
        ideal_answer: Optional[str] = None
    ) -> Dict[str, float]:
        """
        Evaluates a student's answer and returns rubric-based scores.

        Parameters:
        - answer: The student's response
        - ideal_answer: The reference answer (if provided)

        Returns:
        - Dict containing scores for rubric dimensions (e.g., clarity, structure)
        """
        pass
