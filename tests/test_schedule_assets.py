import tempfile
import unittest
from pathlib import Path
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient

from miniapp.api import create_app
from miniapp.assets import AssetBundle
from miniapp.config import CoreSettings
from miniapp.schedule import generate_slot_candidates


class ScheduleCandidatesTest(unittest.TestCase):
    def test_single_and_series(self):
        zone = ZoneInfo("Europe/Moscow")
        base = {"dates": ["2040-01-02", "2040-01-03"], "start": "10:00", "end": "11:00"}
        self.assertEqual(len(generate_slot_candidates({**base, "mode": "single"}, zone)), 2)
        slots = generate_slot_candidates({**base, "mode": "series", "duration_minutes": 30}, zone)
        self.assertEqual(len(slots), 4)
        self.assertEqual(slots[0]["end"], slots[1]["start"])
        self.assertEqual(slots[0]["ends_at"] - slots[0]["starts_at"], 1800)

    def test_invalid_and_dst_times(self):
        zone = ZoneInfo("Europe/Berlin")
        for day, start, end in [("2040-03-25", "02:00", "03:30"), ("2040-10-28", "02:00", "03:30"),
                                ("2040-01-01", "12:00", "11:00")]:
            with self.subTest(day=day), self.assertRaises(ValueError):
                generate_slot_candidates({"mode": "single", "date": day, "start": start, "end": end}, zone)
        with self.assertRaises(ValueError):
            generate_slot_candidates({"mode": "series", "dates": ["2040-01-01"], "start": "10:00", "end": "11:00", "duration_minutes": 0}, zone)

    def test_rejects_duplicate_dates_and_excessive_series(self):
        zone = ZoneInfo("Europe/Moscow")
        payload = {"mode": "series", "start": "08:00", "end": "18:00", "duration_minutes": 1}
        with self.assertRaises(ValueError):
            generate_slot_candidates({**payload, "dates": ["2040-01-01", "2040-01-01"]}, zone)
        with self.assertRaises(ValueError):
            generate_slot_candidates({**payload, "dates": ["2040-01-01", "2040-01-02"]}, zone)

    def test_series_must_fit_working_period(self):
        with self.assertRaises(ValueError):
            generate_slot_candidates({"mode": "series", "date": "2040-01-01",
                                      "start": "10:00", "end": "10:20",
                                      "duration_minutes": 30}, ZoneInfo("Europe/Moscow"))


class AssetCacheTest(unittest.TestCase):
    def test_html_and_versioned_assets(self):
        settings = CoreSettings.load({"APP_ENV": "testing", "MINIAPP_DATABASE_URL": ""})
        with TestClient(create_app(settings)) as client:
            for page, prefix in [("/miniapp/", "/miniapp/assets/"), ("/admin/", "/admin/assets/")]:
                response = client.get(page)
                self.assertEqual(response.headers["cache-control"], "no-store")
                import re
                urls = re.findall(re.escape(prefix) + r"[a-f0-9]{64}/[\w.-]+", response.text)
                self.assertGreaterEqual(len(urls), 3)
                for url in urls:
                    asset = client.get(url)
                    self.assertEqual(asset.status_code, 200)
                    self.assertIn("immutable", asset.headers["cache-control"])
                self.assertEqual(client.get(prefix + "invalid/app.js").status_code, 404)
                self.assertEqual(client.get(prefix + "0" * 64 + "/app.js").status_code, 404)
                self.assertEqual(client.get(prefix + urls[0].rsplit("/", 1)[1]).headers["cache-control"], "no-cache")

    def test_content_change_changes_bundle(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "index.html").write_text('<script src="/assets/app.js"></script>', encoding="utf-8")
            (root / "app.js").write_text("one", encoding="utf-8")
            first = AssetBundle(root, root, "/assets")
            (root / "app.js").write_text("two", encoding="utf-8")
            second = AssetBundle(root, root, "/assets")
            self.assertNotEqual(first.version, second.version)
            self.assertEqual(first.assets["app.js"], b"one")
            self.assertIn(f"/assets/{first.version}/app.js", first.html)
            self.assertIn(f"/assets/{second.version}/app.js", second.html)
