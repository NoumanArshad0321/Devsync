"""
Consistent error shape for the whole API.

Every error response looks like:
    {"error": {"code": "not_found", "message": "...", "details": {...}}}
instead of DRF's mixed shapes. The HTTP status code is unchanged,
so clients can rely on status codes and humans can read the message.
"""
from rest_framework.views import exception_handler


def devsync_exception_handler(exc, context):
    response = exception_handler(exc, context)
    if response is None:
        return None

    # DRF's default detail is a string, a list, or a dict of field errors.
    detail = response.data
    if isinstance(detail, dict) and "detail" in detail:
        message = str(detail["detail"])
        details = {}
    elif isinstance(detail, dict):
        # Field validation errors: {"title": ["This field is required."]}
        message = "Validation failed."
        details = {k: [str(v) for v in vals] for k, vals in detail.items()}
    else:
        message = str(detail)
        details = {}

    code = getattr(exc, "default_code", "error")
    response.data = {
        "error": {"code": code, "message": message, "details": details}
    }
    return response
