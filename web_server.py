import json
import logging
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

from main import BASE, run_service

WEB_PAGE = BASE / "web" / "index.html"


class RequestHandler(BaseHTTPRequestHandler):
    def _send(self, status, content_type, body):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_json(self, status, data):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self._send(status, "application/json; charset=utf-8", body)

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/":
            try:
                body = WEB_PAGE.read_bytes()
            except OSError:
                logging.exception("Не вдалося завантажити вебсторінку")
                self._send_json(500, {"error": "Не вдалося завантажити вебсторінку"})
                return
            self._send(200, "text/html; charset=utf-8", body)
            return

        if path == "/api/report":
            report_path = BASE / "data" / "output.json"
            try:
                with report_path.open(encoding="utf-8") as file:
                    report = json.load(file)
            except FileNotFoundError:
                self._send_json(404, {"error": "Звіт ще не сформовано"})
                return
            except (OSError, ValueError):
                logging.exception("Не вдалося прочитати звіт")
                self._send_json(500, {"error": "Не вдалося прочитати звіт"})
                return
            self._send_json(200, report)
            return

        self._send_json(404, {"error": "Сторінку не знайдено"})

    def do_POST(self):
        if urlsplit(self.path).path != "/api/process":
            self._send_json(404, {"error": "Маршрут не знайдено"})
            return

        try:
            result = run_service()
        except (OSError, ValueError, KeyError, TypeError) as error:
            logging.exception("Не вдалося обробити замовлення")
            self._send_json(500, {"error": str(error)})
            return
        self._send_json(200, result)


def main():
    (BASE / "logs").mkdir(exist_ok=True)
    logging.basicConfig(
        filename=BASE / "logs" / "service.log", encoding="utf-8",
        level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s"
    )
    server = ThreadingHTTPServer(("127.0.0.1", 8000), RequestHandler)
    print("Вебсервер запущено: http://127.0.0.1:8000")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nЗупинено.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()