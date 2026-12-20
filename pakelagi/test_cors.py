import os
import runpy
from pathlib import Path
from unittest.mock import patch

from django.test import SimpleTestCase, override_settings


def cors_settings(production, origins=""):
    # Muat settings sebenarnya tanpa mengubah konfigurasi database test runner.
    with patch.dict(os.environ, {
        "PRODUCTION": str(production),
        "CORS_ALLOWED_ORIGINS": origins,
        "CSRF_TRUSTED_ORIGINS": "https://csrf-only.example",
    }):
        config = runpy.run_path(str(Path(__file__).with_name("settings.py")))
    return {
        "CORS_ALLOWED_ORIGINS": config.get("CORS_ALLOWED_ORIGINS", []),
        "CORS_ALLOWED_ORIGIN_REGEXES": config.get("CORS_ALLOWED_ORIGIN_REGEXES", []),
        "CORS_ALLOW_ALL_ORIGINS": config.get("CORS_ALLOW_ALL_ORIGINS", False),
    }


class CorsTests(SimpleTestCase):
    def test_production_reads_trimmed_exact_origins(self):
        config = cors_settings(True, " https://flutter.example , ,https://flutter.example:8443 ")
        self.assertEqual(config["CORS_ALLOWED_ORIGINS"], [
            "http://localhost:54510",
            "https://flutter.example", "https://flutter.example:8443",
        ])
        self.assertEqual(config["CORS_ALLOWED_ORIGIN_REGEXES"], [])
        self.assertFalse(config["CORS_ALLOW_ALL_ORIGINS"])

    def preflight(self, origin):
        return self.client.options(
            "/api/v1/profiles/me/", HTTP_ORIGIN=origin,
            HTTP_ACCESS_CONTROL_REQUEST_METHOD="PATCH",
            HTTP_ACCESS_CONTROL_REQUEST_HEADERS="authorization, content-type",
        )

    def test_production_preflight_allows_only_listed_exact_origins(self):
        with override_settings(
            **cors_settings(True, "https://flutter.example:8443"),
            CSRF_TRUSTED_ORIGINS=["https://csrf-only.example"],
        ):
            response = self.preflight("https://flutter.example:8443")
            self.assertEqual(response["Access-Control-Allow-Origin"], "https://flutter.example:8443")
            self.assertIn("authorization", response["Access-Control-Allow-Headers"])
            self.assertIn("content-type", response["Access-Control-Allow-Headers"])
            self.assertIn("PATCH", response["Access-Control-Allow-Methods"])
            for origin in ["https://flutter.example", "https://evil.example", "http://localhost:3000", "https://csrf-only.example", "null"]:
                with self.subTest(origin=origin):
                    self.assertNotIn("Access-Control-Allow-Origin", self.preflight(origin))

    def test_production_default_allows_only_fixed_flutter_origin(self):
        with override_settings(**cors_settings(True)):
            origin = "http://localhost:54510"
            response = self.preflight(origin)
            self.assertEqual(response["Access-Control-Allow-Origin"], origin)
            self.assertIn("authorization", response["Access-Control-Allow-Headers"])
            self.assertIn("content-type", response["Access-Control-Allow-Headers"])
            for method in ["GET", "POST", "PATCH", "DELETE"]:
                self.assertIn(method, response["Access-Control-Allow-Methods"])
            for origin in [
                "https://flutter.example", "http://localhost:3000",
                "http://127.0.0.1:54510", "http://localhost.evil.example:54510", "null",
            ]:
                with self.subTest(origin=origin):
                    self.assertNotIn("Access-Control-Allow-Origin", self.preflight(origin))

    def test_development_keeps_localhost_regex_only(self):
        with override_settings(**cors_settings(False, "https://ignored.example")):
            for origin in ["http://localhost:3000", "http://127.0.0.1:54321"]:
                self.assertEqual(self.preflight(origin)["Access-Control-Allow-Origin"], origin)
            for origin in ["https://ignored.example", "http://localhost.evil.example:3000"]:
                self.assertNotIn("Access-Control-Allow-Origin", self.preflight(origin))
