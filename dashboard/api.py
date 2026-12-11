import os

import httpx


class ApiError(Exception):
    """Raised when the API answers with an error. .message is safe to show."""

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


_client = None


def _get_client():
    global _client
    if _client is None:
        url = os.getenv("API_URL")
        if url:
            _client = httpx.Client(base_url=url, timeout=30)
        else:
            from fastapi.testclient import TestClient

            from app.main import app

            _client = TestClient(app)
    return _client


def _check(response):
    if response.status_code >= 400:
        try:
            detail = response.json().get("detail", response.text)
        except Exception:
            detail = response.text
        raise ApiError(str(detail))
    return response.json()


def get(path: str, **params):
    params = {k: v for k, v in params.items() if v is not None}
    return _check(_get_client().get(path, params=params))


def post(path: str, body: dict):
    return _check(_get_client().post(path, json=body))