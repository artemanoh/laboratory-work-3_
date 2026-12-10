
import json
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from unittest.mock import patch

import main as service_main
import web_server


class WebServerTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.base = Path(self.temp_dir.name)
        (self.base / "data").mkdir()
        (self.base / "data" / "input.json").write_text(json.dumps({
            "service_title": "Тестовий сервіс",
            "parts": [{"part_name": "Батарея", "stock_quantity": 1, "price": 100}],
            "masters": [{"name": "Майстер", "max_load": 1}],
            "orders": [{
                "order_id": 1,
                "client_name": "Клієнт",
                "device": {
                    "type": "iphone",
                    "model": "iPhone",
                    "serial_number": "SN",
                    "issue": "Батарея",
                },
            }],
        }), encoding="utf-8")
        self.patches = [
            patch.object(service_main, "BASE", self.base),
            patch.object(web_server, "BASE", self.base),
        ]
        for item in self.patches:
            item.start()

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), web_server.RequestHandler)
        self.thread = threading.Thread(target=self.server.serve_forever)
        self.thread.start()
        self.url = f"http://127.0.0.1:{self.server.server_port}"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()
        for item in reversed(self.patches):
            item.stop()
        self.temp_dir.cleanup()

    def test_post_processes_orders_and_returns_saved_report(self):
        request = Request(f"{self.url}/api/process", method="POST")
        with urlopen(request) as response:
            result = json.load(response)

        self.assertEqual(result["report"]["service"], "Тестовий сервіс")
        self.assertEqual(result["report"]["revenue"], 700)
        self.assertIn("ПІДСУМКОВИЙ ЗВІТ", result["details"])

        with urlopen(f"{self.url}/api/report") as response:
            saved_report = json.load(response)
        self.assertEqual(saved_report, result["report"])

    def test_root_serves_the_web_page(self):
        with urlopen(self.url) as response:
            page = response.read().decode("utf-8")

        self.assertEqual(response.status, 200)
        self.assertIn('id="process"', page)

    def test_report_endpoint_explains_when_report_is_missing(self):
        with self.assertRaises(HTTPError) as error:
            urlopen(f"{self.url}/api/report")

        self.assertEqual(error.exception.code, 404)
        self.assertEqual(json.load(error.exception)["error"], "Звіт ще не сформовано")


if __name__ == "__main__":
    unittest.main()
