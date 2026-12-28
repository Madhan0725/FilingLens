from django.urls import path
from apps.qa.views import AskQuestionView, QuestionHistoryView

urlpatterns = [
    path("ask", AskQuestionView.as_view(), name="questions-ask"),
    path("history", QuestionHistoryView.as_view(), name="questions-history"),
]
