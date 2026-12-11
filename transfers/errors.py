"""Domain errors and the one place that turns every error into the API's JSON shape.

{"error": {"code": "...", "message": "...", "details": {...}}}
"""

from django.http import JsonResponse
from rest_framework.exceptions import ParseError, ValidationError
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler


class DomainError(Exception):
    """Base class for errors the service layer raises on purpose."""

    status_code = 400
    code = "error"

    def __init__(self, message: str, details: dict | None = None):
        super().__init__(message)
        self.message = message
        self.details = details


class InvalidTransferRequest(DomainError):
    status_code = 400
    code = "validation_error"


class TransferNotFound(DomainError):
    status_code = 404
    code = "transfer_not_found"


class CustomerNotFound(DomainError):
    status_code = 404
    code = "customer_not_found"


class InvalidTransferState(DomainError):
    status_code = 409
    code = "invalid_transfer_state"


def error_body(code: str, message: str, details: object = None) -> dict:
    body: dict = {"code": code, "message": message}
    if details:
        body["details"] = details
    return {"error": body}


_CODE_BY_STATUS = {
    400: "bad_request",
    404: "not_found",
    405: "method_not_allowed",
    415: "unsupported_media_type",
}


def api_exception_handler(exc, context):
    """DRF exception handler. Returning None lets Django answer with a 500."""
    if isinstance(exc, DomainError):
        return Response(error_body(exc.code, exc.message, exc.details), status=exc.status_code)

    response = drf_exception_handler(exc, context)
    if response is None:
        return None

    if isinstance(exc, ValidationError):
        response.data = error_body("validation_error", "Invalid input.", response.data)
    elif isinstance(exc, ParseError):
        response.data = error_body("malformed_request", "Request body must be valid JSON.")
    else:
        detail = response.data.get("detail") if isinstance(response.data, dict) else None
        code = _CODE_BY_STATUS.get(response.status_code, "error")
        response.data = error_body(code, str(detail or "Request could not be processed."))
    return response


def json_not_found(request, exception=None):
    return JsonResponse(error_body("not_found", "Resource not found."), status=404)


def json_server_error(request):
    return JsonResponse(error_body("server_error", "Internal server error."), status=500)
