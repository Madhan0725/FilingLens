import uuid
from django.db import models
from apps.documents.models import Document, FinancialFact


class Question(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    text = models.TextField()
    document_ids = models.JSONField(default=list, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]


class Answer(models.Model):
    class AnswerType(models.TextChoices):
        DIRECT_FACT = "direct_fact", "Direct Fact"
        CALCULATED = "calculated", "Calculated"
        EXPLANATION = "explanation", "Explanation"
        INSUFFICIENT_EVIDENCE = "insufficient_evidence", "Insufficient Evidence"
        MIXED = "mixed", "Mixed"

    class VerificationStatus(models.TextChoices):
        VERIFIED = "verified", "Verified"
        EXTRACTED = "extracted", "Extracted"
        CALCULATED = "calculated", "Calculated"
        PARTIALLY_VERIFIED = "partially_verified", "Partially Verified"
        UNSUPPORTED = "unsupported", "Unsupported"
        AMBIGUOUS = "ambiguous", "Ambiguous"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    question = models.OneToOneField(Question, on_delete=models.CASCADE, related_name="answer")
    answer_text = models.TextField()
    answer_type = models.CharField(max_length=32, choices=AnswerType.choices, default=AnswerType.MIXED)
    verification_status = models.CharField(
        max_length=32, choices=VerificationStatus.choices, default=VerificationStatus.EXTRACTED
    )
    uncertainty_note = models.TextField(blank=True)
    calculations = models.JSONField(default=list, blank=True)
    provider = models.CharField(max_length=32, default="groq")
    model_name = models.CharField(max_length=128, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)


class Evidence(models.Model):
    class EvidenceKind(models.TextChoices):
        EXTRACTED_FACT = "extracted_fact", "Extracted Fact"
        CALCULATED_INPUT = "calculated_input", "Calculated Input"
        SUPPORTING_PASSAGE = "supporting_passage", "Supporting Passage"
        AI_EXPLANATION = "ai_explanation", "AI Explanation"

    class VerificationStatus(models.TextChoices):
        VERIFIED = "verified", "Verified"
        EXTRACTED = "extracted", "Extracted"
        CALCULATED = "calculated", "Calculated"
        UNVERIFIED = "unverified", "Unverified"
        MISSING = "missing", "Missing"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    answer = models.ForeignKey(Answer, on_delete=models.CASCADE, related_name="evidence_items")
    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name="evidence_references")
    fact = models.ForeignKey(
        FinancialFact, on_delete=models.SET_NULL, null=True, blank=True, related_name="evidence_references"
    )
    page_number = models.PositiveIntegerField(null=True, blank=True)
    sheet_name = models.CharField(max_length=255, blank=True)
    cell_reference = models.CharField(max_length=32, blank=True)
    excerpt = models.TextField(blank=True)
    extracted_value = models.CharField(max_length=128, blank=True)
    original_unit = models.CharField(max_length=64, blank=True)
    normalized_value = models.CharField(max_length=128, blank=True)
    evidence_kind = models.CharField(
        max_length=32, choices=EvidenceKind.choices, default=EvidenceKind.SUPPORTING_PASSAGE
    )
    verification_status = models.CharField(
        max_length=20, choices=VerificationStatus.choices, default=VerificationStatus.EXTRACTED
    )
    relevance_score = models.FloatField(default=0.0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-relevance_score", "page_number", "sheet_name"]
        indexes = [
            models.Index(
                fields=["answer", "-relevance_score", "page_number"],
                name="ev_ans_score_page_idx",
            ),
        ]
