import logging
from rest_framework import status
from rest_framework.exceptions import APIException
from rest_framework.response import Response
from rest_framework.views import exception_handler

logger = logging.getLogger(__name__)


class AppError(APIException):
    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "The request could not be processed."
    default_code = "application_error"

    def __init__(self, detail=None, status_code=None, code=None):
        if status_code is not None:
            self.status_code = status_code
        super().__init__(detail=detail, code=code)


def custom_exception_handler(exc, context):
    response = exception_handler(exc, context)
    if response is not None:
        detail = response.data
        if isinstance(detail, dict) and "detail" in detail:
            message = str(detail["detail"])
            errors = {k: v for k, v in detail.items() if k != "detail"}
        elif isinstance(detail, list):
            message = str(detail[0]) if detail else "Validation error."
            errors = detail
        else:
            message = "Validation error."
            errors = detail
        response.data = {
            "error": message,
            "details": errors or None,
        }
        return response

    logger.exception("Unhandled API exception in %s", context.get("view"))
    return Response(
        {"error": "An internal server error occurred.", "details": None},
        status=status.HTTP_500_INTERNAL_SERVER_ERROR,
    )
