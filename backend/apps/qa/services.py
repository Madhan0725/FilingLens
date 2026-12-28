import logging
from typing import Optional
from apps.ai.prompts import SYSTEM_PROMPT, build_qa_user_prompt
from apps.ai.providers.base import LLMProvider, LLMProviderError
from apps.ai.providers.groq_provider import INSUFFICIENT_MSG, get_llm_provider
from apps.documents.models import Document, FinancialFact, WorkbookSheet
from apps.financial.normalizer import format_inr
from apps.qa.models import Answer, Evidence, Question
from apps.qa.verifier import (
    build_deterministic_calculations,
    detect_query_metrics,
    detect_query_years,
    verify_and_classify_answer,
)
from apps.retrieval.hybrid import hybrid_retrieve

logger = logging.getLogger(__name__)


def _fact_to_prompt_dict(f: FinancialFact) -> dict:
    return {
        "document": f.document.original_filename,
        "metric": f.metric_label,
        "metric_key": f.metric_key,
        "financial_year": f.financial_year or "unspecified",
        "original_value": f.original_value,
        "original_unit": f.original_unit,
        "currency": f.currency,
        "normalized_inr": str(f.normalized_value_inr) if f.normalized_value_inr is not None else None,
        "formatted_inr": format_inr(f.normalized_value_inr) if f.normalized_value_inr is not None else None,
        "page_number": f.page_number,
        "sheet_name": f.sheet_name,
        "cell_reference": f.cell_reference,
        "verification_status": f.verification_status,
        "notes": f.notes,
    }


def answer_question(
    question_text: str,
    document_ids: Optional[list[str]] = None,
    provider: Optional[LLMProvider] = None,
) -> dict:
    cleaned_q = (question_text or "").strip()
    if not cleaned_q:
        raise ValueError("Question text cannot be empty.")

    selected_docs_qs = Document.objects.filter(status=Document.Status.COMPLETED)
    if document_ids:
        selected_docs_qs = selected_docs_qs.filter(id__in=document_ids)
    selected_docs = list(selected_docs_qs)
    valid_doc_ids = [str(d.id) for d in selected_docs]

    question_obj = Question.objects.create(text=cleaned_q, document_ids=valid_doc_ids)

    if not valid_doc_ids:
        answer_obj = Answer.objects.create(
            question=question_obj,
            answer_text=INSUFFICIENT_MSG,
            answer_type=Answer.AnswerType.INSUFFICIENT_EVIDENCE,
            verification_status=Answer.VerificationStatus.UNSUPPORTED,
            uncertainty_note="No processed documents are available in the selected scope.",
            provider="none",
            model_name="",
        )
        return serialize_answer(question_obj, answer_obj, [])

    # 1. Hybrid RAG retrieval (BM25 + Semantic Vector Search)
    retrieved = hybrid_retrieve(cleaned_q, document_ids=valid_doc_ids, top_k=8)

    # 2. Structured financial facts matching question context
    facts_qs = FinancialFact.objects.select_related("document").filter(document_id__in=valid_doc_ids)
    q_metrics = detect_query_metrics(cleaned_q)
    q_years = detect_query_years(cleaned_q)
    all_doc_facts = list(facts_qs)

    relevant_facts = []
    if q_metrics:
        relevant_facts = [f for f in all_doc_facts if f.metric_key in q_metrics]
        if q_years:
            yr_filtered = [f for f in relevant_facts if f.financial_year in q_years]
            if yr_filtered:
                relevant_facts = yr_filtered
    else:
        relevant_facts = all_doc_facts[:20]

    sheets = list(WorkbookSheet.objects.select_related("document").filter(document_id__in=valid_doc_ids))

    # 3. Deterministic Python financial calculations
    calculations, calc_input_facts = build_deterministic_calculations(cleaned_q, all_doc_facts, sheets)

    # 4. If no evidence at all, return insufficient evidence immediately
    if not retrieved and not relevant_facts and not calculations:
        answer_obj = Answer.objects.create(
            question=question_obj,
            answer_text=INSUFFICIENT_MSG,
            answer_type=Answer.AnswerType.INSUFFICIENT_EVIDENCE,
            verification_status=Answer.VerificationStatus.UNSUPPORTED,
            uncertainty_note="No matching passages or extracted financial facts were found.",
            provider="none",
            model_name="",
        )
        return serialize_answer(question_obj, answer_obj, [])

    # 5. Build numbered evidence map (E1, E2, ...)
    evidence_map: dict[str, dict] = {}
    prompt_evidence_blocks: list[dict] = []
    counter = 1

    fact_pool = list({str(f.id): f for f in (calc_input_facts + relevant_facts[:12])}.values())
    for fact in fact_pool:
        eid = f"E{counter}"
        counter += 1
        loc = f"Page {fact.page_number}" if fact.page_number else (
            f"Sheet '{fact.sheet_name}', Cell {fact.cell_reference}" if fact.sheet_name else "Document"
        )
        entry = {
            "evidence_id": eid,
            "document": fact.document,
            "fact": fact,
            "page_number": fact.page_number,
            "sheet_name": fact.sheet_name,
            "cell_reference": fact.cell_reference,
            "excerpt": fact.source_excerpt or f"{fact.metric_label}: {fact.original_value} {fact.original_unit}",
            "extracted_value": fact.original_value,
            "original_unit": fact.original_unit,
            "normalized_value": format_inr(fact.normalized_value_inr) if fact.normalized_value_inr is not None else "",
            "evidence_kind": "calculated_input" if fact in calc_input_facts else "extracted_fact",
            "fact_status": fact.verification_status,
            "relevance_score": 1.0,
        }
        evidence_map[eid] = entry
        prompt_evidence_blocks.append(
            {
                "evidence_id": eid,
                "document_name": fact.document.original_filename,
                "location": loc,
                "type": entry["evidence_kind"],
                "metric": fact.metric_label,
                "financial_year": fact.financial_year or "unspecified",
                "original_value": fact.original_value,
                "original_unit": fact.original_unit,
                "normalized_inr": entry["normalized_value"],
                "verification_status": fact.verification_status,
                "excerpt": entry["excerpt"][:400],
            }
        )

    for rc in retrieved:
        eid = f"E{counter}"
        counter += 1
        chunk = rc.chunk
        loc = f"Page {chunk.page_number}" if chunk.page_number else (
            f"Sheet '{chunk.sheet_name}'" + (f", Range {chunk.cell_range}" if chunk.cell_range else "")
            if chunk.sheet_name
            else "Document"
        )
        entry = {
            "evidence_id": eid,
            "document": chunk.document,
            "fact": None,
            "page_number": chunk.page_number,
            "sheet_name": chunk.sheet_name,
            "cell_reference": chunk.cell_range.split(":")[0] if chunk.cell_range else "",
            "excerpt": chunk.content[:900],
            "extracted_value": "",
            "original_unit": "",
            "normalized_value": "",
            "evidence_kind": "supporting_passage",
            "fact_status": "extracted",
            "relevance_score": rc.hybrid_score,
        }
        evidence_map[eid] = entry
        prompt_evidence_blocks.append(
            {
                "evidence_id": eid,
                "document_name": chunk.document.original_filename,
                "location": loc,
                "type": chunk.source_type,
                "excerpt": chunk.content[:900],
            }
        )

    # 6. Call Groq LLM provider with strictly scoped context
    llm = provider or get_llm_provider()
    user_prompt = build_qa_user_prompt(
        question=cleaned_q,
        evidence_blocks=prompt_evidence_blocks,
        calculations=calculations,
        extracted_facts=[_fact_to_prompt_dict(f) for f in fact_pool],
    )

    try:
        llm_result, model_name = llm.generate_structured_answer(SYSTEM_PROMPT, user_prompt)
    except LLMProviderError:
        question_obj.delete()
        raise

    # 7. Verify citations strictly against retrieved evidence
    verified_citations, verification_status, uncertainty_note = verify_and_classify_answer(
        llm_result, evidence_map, calculations
    )

    answer_text = llm_result.answer.strip()
    if llm_result.insufficient_evidence:
        answer_text = INSUFFICIENT_MSG

    answer_obj = Answer.objects.create(
        question=question_obj,
        answer_text=answer_text,
        answer_type="insufficient_evidence" if llm_result.insufficient_evidence else llm_result.answer_type,
        verification_status=verification_status,
        uncertainty_note=uncertainty_note,
        calculations=calculations,
        provider=llm.provider_name,
        model_name=model_name,
    )

    evidence_objects = []
    for item in verified_citations:
        ev_status = "calculated" if item["evidence_kind"] == "calculated_input" else item["fact_status"]
        if ev_status not in dict(Evidence.VerificationStatus.choices):
            ev_status = "extracted"
        ev = Evidence.objects.create(
            answer=answer_obj,
            document=item["document"],
            fact=item["fact"],
            page_number=item["page_number"],
            sheet_name=item["sheet_name"],
            cell_reference=item["cell_reference"],
            excerpt=item["excerpt"],
            extracted_value=item["extracted_value"],
            original_unit=item["original_unit"],
            normalized_value=item["normalized_value"],
            evidence_kind=item["evidence_kind"],
            verification_status=ev_status,
            relevance_score=item["relevance_score"],
        )
        evidence_objects.append(ev)

    return serialize_answer(question_obj, answer_obj, evidence_objects)


def serialize_answer(question: Question, answer: Answer, evidence_list: list[Evidence]) -> dict:
    return {
        "question_id": str(question.id),
        "question": question.text,
        "document_ids": question.document_ids,
        "answer_id": str(answer.id),
        "answer": answer.answer_text,
        "answer_type": answer.answer_type,
        "verification_status": answer.verification_status,
        "uncertainty_note": answer.uncertainty_note,
        "calculations": answer.calculations,
        "provider": answer.provider,
        "model": answer.model_name,
        "created_at": answer.created_at.isoformat(),
        "evidence": [
            {
                "id": str(ev.id),
                "document_id": str(ev.document_id),
                "document_name": ev.document.original_filename,
                "file_type": ev.document.file_type,
                "page_number": ev.page_number,
                "sheet_name": ev.sheet_name,
                "cell_reference": ev.cell_reference,
                "excerpt": ev.excerpt,
                "extracted_value": ev.extracted_value,
                "original_unit": ev.original_unit,
                "normalized_value": ev.normalized_value,
                "evidence_kind": ev.evidence_kind,
                "verification_status": ev.verification_status,
                "relevance_score": ev.relevance_score,
            }
            for ev in evidence_list
        ],
    }
