from abc import ABC, abstractmethod
from typing import Literal
from pydantic import BaseModel, Field


class CitedSource(BaseModel):
    evidence_id: str = Field(..., description="Exact evidence ID from the supplied evidence list")
    reason: str = Field(default="", description="Brief note on how this evidence supports the answer")


class StructuredFinancialAnswer(BaseModel):
    answer: str = Field(..., description="Concise factual answer grounded strictly in the provided evidence")
    answer_type: Literal[
        "direct_fact", "calculated", "explanation", "insufficient_evidence", "mixed"
    ] = Field(default="mixed")
    insufficient_evidence: bool = Field(default=False)
    uncertainty_note: str = Field(default="")
    cited_evidence: list[CitedSource] = Field(default_factory=list)


class LLMProviderError(Exception):
    def __init__(self, message: str, status_code: int = 502):
        super().__init__(message)
        self.status_code = status_code


class LLMProvider(ABC):
    provider_name: str = "base"

    @abstractmethod
    def is_configured(self) -> bool:
        raise NotImplementedError

    @abstractmethod
    def generate_structured_answer(
        self,
        system_prompt: str,
        user_prompt: str,
    ) -> tuple[StructuredFinancialAnswer, str]:
        """Returns (validated_answer, model_name)."""
        raise NotImplementedError
