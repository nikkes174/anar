from __future__ import annotations

import unittest
from unittest.mock import Mock, patch

import httpx

from admin_main import create_admin_app
from main import create_public_app


def settings(*, core_url: str = "") -> dict[str, object]:
    return {
        "APP_ENV": "development",
        "SECRET_KEY": "synthetic-test-secret-key-that-is-long-enough-123456",
        "DATABASE_PATH": "unused-test-db.sqlite3",
        "CLINIC_TIMEZONE": "Europe/Moscow",
        "PRIVACY_POLICY_URL": "https://privacy.example.test/policy",
        "PRIVACY_POLICY_VERSION": "synthetic-v1",
        "MINIAPP_CORE_API_URL": core_url,
    }


class FlaskMiniAppGatewayTestCase(unittest.TestCase):
    def test_public_gateway_forwards_miniapp_path_query_body_and_idempotency_header(self) -> None:
        app = create_public_app(settings(core_url="http://core.example.test"))
        app.config.update(TESTING=True)
        upstream = httpx.Response(
            202,
            content=b'{"accepted":true}',
            headers={"Content-Type": "application/json", "X-Internal": "must-not-leak"},
        )
        request_spy = Mock(return_value=upstream)

        client = app.test_client()
        client.set_cookie("miniapp_session", "synthetic")
        with patch("main.httpx.request", request_spy):
            response = client.post(
                "/api/miniapp/orders?source=synthetic",
                data=b'{"service_id":"synthetic-service"}',
                content_type="application/json",
                headers={"Idempotency-Key": "synthetic-idem-key"},
            )

        self.assertEqual(response.status_code, 202)
        self.assertEqual(response.get_data(), b'{"accepted":true}')
        self.assertNotIn("X-Internal", response.headers)
        args, kwargs = request_spy.call_args
        self.assertEqual(args[:2], ("POST", "http://core.example.test/api/miniapp/orders"))
        self.assertEqual(dict(kwargs["params"]), {"source": "synthetic"})
        self.assertEqual(kwargs["content"], b'{"service_id":"synthetic-service"}')
        self.assertEqual(kwargs["headers"]["Idempotency-Key"], "synthetic-idem-key")
        self.assertEqual(kwargs["headers"]["Cookie"], "miniapp_session=synthetic")

    def test_public_gateway_returns_safe_503_when_core_is_unavailable(self) -> None:
        app = create_public_app(settings(core_url="http://core.example.test"))
        app.config.update(TESTING=True)

        with patch("main.httpx.request", side_effect=httpx.ConnectError("synthetic network failure")):
            response = app.test_client().get("/api/payments/orders")

        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json["error"], "Расписание временно недоступно")
        self.assertNotIn("synthetic network failure", response.get_data(as_text=True))

    def test_admin_gateway_forwards_session_and_csrf_and_preserves_upstream_cookie(self) -> None:
        app = create_admin_app(settings(core_url="http://core.example.test"))
        app.config.update(TESTING=True)
        upstream = httpx.Response(
            200,
            json={"username": "synthetic-admin"},
            headers=[("Content-Type", "application/json"), ("Set-Cookie", "miniapp_admin=opaque; HttpOnly")],
        )
        request_spy = Mock(return_value=upstream)

        client = app.test_client()
        client.set_cookie("miniapp_admin", "synthetic")
        with patch("admin_main.httpx.request", request_spy):
            response = client.patch(
                "/api/admin/settings",
                json={"timezone": "Europe/Moscow"},
                headers={"X-CSRF-Token": "synthetic-csrf"},
            )

        self.assertEqual(response.status_code, 200)
        self.assertIn("miniapp_admin=opaque; HttpOnly", response.headers.getlist("Set-Cookie"))
        _args, kwargs = request_spy.call_args
        self.assertEqual(kwargs["headers"]["Cookie"], "miniapp_admin=synthetic")
        self.assertEqual(kwargs["headers"]["X-CSRF-Token"], "synthetic-csrf")

    def test_admin_api_rejects_missing_session_before_running_route_handler(self) -> None:
        app = create_admin_app(settings())
        app.config.update(TESTING=True)

        with patch("backend.admin.routes.current_admin", return_value=None), patch(
            "backend.admin.routes.dashboard", side_effect=AssertionError("dashboard must not run")
        ):
            response = app.test_client().get("/api/admin/dashboard")

        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json["error"], "Требуется авторизация")

    def test_admin_mutation_rejects_missing_csrf_before_running_route_handler(self) -> None:
        app = create_admin_app(settings())
        app.config.update(TESTING=True)
        session = {"username": "synthetic-admin", "csrf_token": "expected-token"}

        with patch("backend.admin.routes.current_admin", return_value=session), patch(
            "backend.admin.routes.update_slot", side_effect=AssertionError("mutation must not run")
        ):
            response = app.test_client().patch("/api/admin/slots/17", json={"status": "blocked"})

        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json["error"], "Проверка безопасности не пройдена")


if __name__ == "__main__":
    unittest.main()
