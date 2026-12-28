from rest_framework import serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView
from apps.ai.providers.base import LLMProviderError
from apps.core.exceptions import AppError
from apps.qa.models import Question
from apps.qa.services import answer_question, serialize_answer


class AskQuestionSerializer(serializers.Serializer):
    question = serializers.CharField(min_length=2, max_length=2000)
    document_ids = serializers.ListField(
        child=serializers.UUIDField(),
        required=False,
        allow_empty=True,
        default=list,
    )
    document_id = serializers.UUIDField(required=False, allow_null=True)


class AskQuestionView(APIView):
    def post(self, request):
        serializer = AskQuestionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        question = serializer.validated_data["question"]
        doc_ids = [str(u) for u in serializer.validated_data.get("document_ids", [])]
        single_id = serializer.validated_data.get("document_id")
        if single_id and str(single_id) not in doc_ids:
            doc_ids.append(str(single_id))

        try:
            result = answer_question(question, document_ids=doc_ids or None)
        except LLMProviderError as exc:
            raise AppError(str(exc), status_code=exc.status_code) from exc
        except ValueError as exc:
            raise AppError(str(exc), status_code=400) from exc

        return Response(result, status=status.HTTP_200_OK)


class QuestionHistoryView(APIView):
    def get(self, request):
        qs = Question.objects.select_related("answer").prefetch_related(
            "answer__evidence_items__document"
        )[:30]
        items = []
        for q in qs:
            if hasattr(q, "answer"):
                ev_list = list(q.answer.evidence_items.all())
                items.append(serialize_answer(q, q.answer, ev_list))
        return Response({"items": items, "count": len(items)})
