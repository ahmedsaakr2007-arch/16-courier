"""Smoke test of the ParcelWay web app: the server starts, every API route answers and every page opens.

The API part needs only the standard library. The browser part skips itself when Playwright is missing:

    pip install playwright && playwright install chromium
    python tests/test_ui_smoke.py
"""

from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(HERE)
PAGES_C = ["c/home", "c/track/{WB}", "c/ship", "c/shipments", "c/shipment/{SID}", "c/pickups", "c/addresses", "c/invoices", "c/invoice/{INV}", "c/claims", "c/messages", "c/alerts"]
PAGES_H = ["h/dashboard", "h/scan", "h/today", "h/shipments", "h/shipment/{SID}", "h/manifests", "h/manifest/1", "h/routes", "h/route/1", "h/exceptions", "h/claims", "h/cash", "h/invoices", "h/network", "h/messages", "h/messages/14", "h/alerts"]
PAGES_A = ["h/reports", "h/people", "h/rates", "h/activity"]
PAGES_D = ["d/route", "d/cash", "d/stats", "d/alerts"]

try:
    from playwright.sync_api import sync_playwright  # type: ignore[import-not-found]
except ImportError:
    sync_playwright = None  # type: ignore[assignment]


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


class SmokeTest(unittest.TestCase):
    proc: subprocess.Popen
    _ids: dict = {}
    port: int

    @classmethod
    def setUpClass(cls):
        cls.port = _free_port()
        env = dict(os.environ, PORT=str(cls.port), APP_DB=os.path.join(tempfile.mkdtemp(), "t.db"), NO_BROWSER="1")
        cls.proc = subprocess.Popen([sys.executable, "app.py"], cwd=PROJECT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(120):
            with socket.socket() as sock:
                if sock.connect_ex(("127.0.0.1", cls.port)) == 0:
                    return
            time.sleep(0.5)
        raise RuntimeError("server did not start")

    @classmethod
    def tearDownClass(cls):
        cls.proc.terminate()

    def fmt(self, text: str) -> str:
        if not self.__class__._ids:
            base = f"http://127.0.0.1:{self.port}/api/"
            rows = json.loads(urllib.request.urlopen(base + "shipments?u=14", timeout=30).read())
            inv = json.loads(urllib.request.urlopen(base + "invoices?u=14", timeout=30).read())
            self.__class__._ids = {"WB": rows[0]["waybill"], "SID": str(rows[0]["id"]), "INV": str(inv[0]["id"])}
        for k, v in self._ids.items():
            text = text.replace("{" + k + "}", v)
        return text

    def get(self, path: str) -> bytes:
        path = self.fmt(path)
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}{path}", timeout=30) as resp:
            return resp.read()

    def test_index_and_assets(self):
        self.assertIn(b"<div", self.get("/"))
        for asset in ("/theme.css", "/app-core.js", "/app-customer.js", "/app-hub.js", "/app-driver.js", "/app-boot.js", "/kit.js", "/i18n-data.js"):
            self.assertTrue(self.get(asset))

    def test_demo_data_is_seeded_on_first_run(self):
        self.assertGreaterEqual(len(json.loads(self.get("/api/shipments?u=1"))), 100)
        self.assertGreaterEqual(len(json.loads(self.get("/api/people?u=1"))), 20)

    def test_public_tracking_needs_no_login(self):
        self.assertEqual(json.loads(self.get("/api/track?code={WB}"))["waybill"], self.fmt("{WB}"))

    def test_api_routes_answer_json(self):
        for route in ("/api/who", "/api/lookups", "/api/customer/home?u=14", "/api/shipments?u=14", "/api/shipment?u=14&id={SID}", "/api/pickups?u=14", "/api/addresses?u=14", "/api/invoices?u=14", "/api/claims?u=14",
                      "/api/hub/dashboard?u=2", "/api/hub/today?u=2", "/api/exceptions?u=2", "/api/manifests?u=2", "/api/routes?u=2", "/api/network?u=2", "/api/cod?u=2", "/api/inbox?u=2",
                      "/api/driver/home?u=5", "/api/driver/stats?u=5", "/api/reports?u=1", "/api/activity?u=1", "/api/rates?u=1"):
            self.assertIsNotNone(json.loads(self.get(route)), route)

    def test_customers_cannot_open_hub_or_admin_routes(self):
        for route in ("/api/hub/dashboard?u=14", "/api/reports?u=14", "/api/cod?u=14", "/api/driver/home?u=14"):
            with self.assertRaises(urllib.error.HTTPError, msg=route) as ctx:
                self.get(route)
            self.assertIn(ctx.exception.code, (400, 403))

    def test_unknown_api_route_is_404(self):
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self.get("/api/nope")
        self.assertEqual(ctx.exception.code, 404)

    @unittest.skipIf(sync_playwright is None, "Playwright is not installed")
    def test_every_page_opens_without_errors(self):
        assert sync_playwright is not None
        with sync_playwright() as pw:
            exe = next((c for c in (os.environ.get("CHROME_PATH"), "/usr/bin/google-chrome") if c and os.path.exists(c)), None)
            try:
                browser = pw.chromium.launch(executable_path=exe, args=["--no-sandbox"])
            except Exception as exc:                       # no browser installed: skip, do not fail
                self.skipTest(f"no browser available: {exc}".splitlines()[0])
            errors: list[str] = []
            for uid, mode, pages in (("14", "c", PAGES_C), ("2", "h", PAGES_H), ("1", "h", PAGES_A), ("5", "d", PAGES_D)):
                ctx = browser.new_context()
                ctx.add_init_script(f"localStorage.setItem('pw_u','{uid}');localStorage.setItem('pw_mode','{mode}')")
                page = ctx.new_page()
                page.on("pageerror", lambda e: errors.append(str(e)))
                page.goto(f"http://127.0.0.1:{self.port}/#/{self.fmt(pages[0])}")
                for name in [self.fmt(x) for x in pages]:
                    page.evaluate("h => { location.hash = h }", "#/" + name)
                    page.wait_for_timeout(600)
                    self.assertTrue(page.inner_text("body").strip(), name)
                ctx.close()
            self.assertEqual(errors, [])
            browser.close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
