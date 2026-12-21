from __future__ import annotations


class APIError(Exception):
    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def json_error(message: str, status_code: int):
    from flask import jsonify

    response = jsonify({"error": message})
    response.status_code = status_code
    return response
