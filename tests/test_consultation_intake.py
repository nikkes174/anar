"""Validation and privacy contracts for consultation intake."""
from __future__ import annotations

import hashlib
import json
import unittest
from decimal import Decimal

from fastapi.testclient import TestClient
from pydantic import ValidationError

from miniapp.api import create_app
from miniapp.auth import current_client
from miniapp.booking import CreateOrderPayload, _order_fingerprint
from miniapp.config import CoreSettings
from miniapp.db import get_session


class ConsultationIntakeTest(unittest.TestCase):
    def payload(self, **changes):
        values = dict(service_id=5, slot_id=12, timezone="Europe/Moscow", age_confirmed=True,
                      patient_name="  Тестовый Клиент  ", patient_age=32,
                      patient_weight_kg="72.50", consultation_topic="  Тестовый вопрос  ")
        values.update(changes)
        return CreateOrderPayload(**values)

    def test_trim_decimal_and_fingerprint(self):
        first = self.payload()
        self.assertEqual((first.patient_name, first.patient_weight_kg, first.consultation_topic),
                         ("Тестовый Клиент", Decimal("72.50"), "Тестовый вопрос"))
        self.assertEqual(_order_fingerprint(first), _order_fingerprint(self.payload(patient_weight_kg="72.5")))
        self.assertNotEqual(_order_fingerprint(first), _order_fingerprint(self.payload(consultation_topic="Другой вопрос")))

    def test_invalid_fields_are_rejected(self):
        cases = ({"patient_name": "  "}, {"patient_name": "A" * 121}, {"patient_name": "A\nB"},
                 {"patient_age": 17}, {"patient_age": 121}, {"patient_age": 32.5},
                 {"patient_weight_kg": 0}, {"patient_weight_kg": 501},
                 {"patient_weight_kg": "72.123"}, {"patient_weight_kg": "NaN"},
                 {"consultation_topic": " \n "}, {"consultation_topic": "A" * 4001},
                 {"consultation_topic": "A\x00B"})
        for changes in cases:
            with self.subTest(changes=list(changes)), self.assertRaises(ValidationError):
                self.payload(**changes)

    def test_legacy_fingerprint_is_unchanged_without_intake(self):
        old = dict(service_id=5, slot_id=12, timezone="Europe/Moscow", age_confirmed=True, consents=[])
        serialized = json.dumps(old, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
        self.assertEqual(_order_fingerprint(CreateOrderPayload(**old)), hashlib.sha256(serialized).hexdigest())

    def test_validation_response_does_not_echo_sensitive_input(self):
        settings = CoreSettings.load({"APP_ENV": "testing", "MINIAPP_DATABASE_URL": ""})
        app = create_app(settings)
        app.dependency_overrides[current_client] = lambda: None
        app.dependency_overrides[get_session] = lambda: None
        data = dict(service_id=5, slot_id=12, timezone="Europe/Moscow", age_confirmed=True,
                    patient_name="Sensitive synthetic name", patient_age=17,
                    patient_weight_kg="Sensitive synthetic weight", consultation_topic="Sensitive synthetic topic")
        with TestClient(app) as client:
            response = client.post("/api/miniapp/orders", json=data)
        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.headers.get("cache-control"), "no-store")
        for value in (data["patient_name"], data["patient_weight_kg"], data["consultation_topic"]):
            self.assertNotIn(value, response.text)
