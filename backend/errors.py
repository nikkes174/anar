from __future__ import annotations


class APIError(Exception):
    def __init__(self, message: str, status_code: int = 400, *, code: str | None = None):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.code = code


def json_error(message: str, status_code: int, *, code: str | None = None):
    from flask import jsonify

    payload = {"error": message}
    if code:
        payload["code"] = code
    response = jsonify(payload)
    response.status_code = status_code
    return response
