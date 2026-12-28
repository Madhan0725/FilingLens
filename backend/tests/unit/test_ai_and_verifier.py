import json
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
import pytest
from apps.ai.providers.base import LLMProviderError, StructuredFinancialAnswer
from apps.ai.providers.groq_provider import GroqProvider, INSUFFICIENT_MSG
from apps.qa.verifier import verify_and_classify_answer


def _mock_groq_response(content: str):
    return SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=content))]
    )


def test_groq_provider_structured_output():
    provider = GroqProvider(api_key="test-key", model="test-model", max_retries=0)
    payload = json.dumps(
        {
            "answer": "Revenue in FY2025 was ₹12 Cr.",
            "answer_type": "direct_fact",
            "insufficient_evidence": False,
            "uncertainty_note": "",
            "cited_evidence": [{"evidence_id": "E1", "reason": "States FY2025 revenue"}],
        }
    )
    mock_client = MagicMock()
    mock_client.chat.completions.create.return_value = _mock_groq_response(payload)

    with patch.object(provider, "_build_client", return_value=mock_client):
        result, model_name = provider.generate_structured_answer("sys", "usr")

    assert model_name == "test-model"
    assert result.answer == "Revenue in FY2025 was ₹12 Cr."
    assert result.cited_evidence[0].evidence_id == "E1"


def test_groq_provider_missing_key_raises():
    provider = GroqProvider(api_key="", model="test-model")
    with pytest.raises(LLMProviderError) as exc:
        provider.generate_structured_answer("sys", "usr")
    assert exc.value.status_code == 503


def test_groq_provider_missing_model_raises():
    provider = GroqProvider(api_key="test-key", model="")
    with pytest.raises(LLMProviderError) as exc:
        provider.generate_structured_answer("sys", "usr")
    assert exc.value.status_code == 503


def test_groq_provider_invalid_json_retries_and_fails():
    provider = GroqProvider(api_key="test-key", model="test-model", max_retries=1)
    mock_client = MagicMock()
    mock_client.chat.completions.create.return_value = _mock_groq_response("not valid json")
    with patch.object(provider, "_build_client", return_value=mock_client):
        with pytest.raises(LLMProviderError):
            provider.generate_structured_answer("sys", "usr")
    assert mock_client.chat.completions.create.call_count == 2


def test_evidence_verifier_strips_hallucinated_citations():
    llm_ans = StructuredFinancialAnswer(
        answer="Revenue was ₹12 Cr.",
        answer_type="direct_fact",
        insufficient_evidence=False,
        cited_evidence=[
            {"evidence_id": "E1", "reason": "real"},
            {"evidence_id": "E999", "reason": "hallucinated"},
        ],
    )
    ev_map = {"E1": {"evidence_id": "E1", "fact_status": "extracted"}}
    valid, status, note = verify_and_classify_answer(llm_ans, ev_map, [])
    assert len(valid) == 1
    assert valid[0]["evidence_id"] == "E1"
    assert status == "partially_verified"
    assert "unverifiable" in note.lower()


def test_evidence_verifier_flags_unsupported():
    llm_ans = StructuredFinancialAnswer(
        answer=INSUFFICIENT_MSG,
        answer_type="insufficient_evidence",
        insufficient_evidence=True,
        cited_evidence=[],
    )
    valid, status, _ = verify_and_classify_answer(llm_ans, {}, [])
    assert valid == []
    assert status == "unsupported"
