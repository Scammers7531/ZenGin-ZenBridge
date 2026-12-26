"""Lokalny serwer HTTP: GUI i interfejs programowy. Nasłuchuje tylko na 127.0.0.1 i wymaga tokenu."""
import hmac
import json
import re
import secrets
import sys
import threading
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

_WEB = Path(__file__).resolve().parent / "web"
_MAX_BODY = 1 << 20
_REQUEST_TIMEOUT = 10.0  # s: klient, który przestaje wysyłać nagłówki lub treść, nie trzyma wątku dłużej
_MAX_CONNECTIONS = 32  # jednoczesnych połączeń; nadmiar zamykany od razu (ochrona przed blokowaniem przez nieuwierzytelnionych)


class _BoundedServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, *args, max_connections=_MAX_CONNECTIONS, **kwargs):
        self._slots = threading.BoundedSemaphore(max_connections)
        super().__init__(*args, **kwargs)

    def process_request(self, request, client_address):
        if not self._slots.acquire(blocking=False):
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, client_address)
        except Exception:
            self._slots.release()
            raise

    def handle_error(self, request, client_address):
        # Klient, który rozłączył się przed odpowiedzią, to nie błąd programu: polecenie i tak zostało wykonane.
        if not isinstance(sys.exc_info()[1], ConnectionError):
            super().handle_error(request, client_address)

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self._slots.release()


class AppServer:
    def __init__(self, dispatcher, core, port=0, token=None, request_timeout=_REQUEST_TIMEOUT):
        self.dispatcher = dispatcher
        self.core = core
        self.token = token or secrets.token_urlsafe(24)
        app = self

        class Handler(BaseHTTPRequestHandler):
            server_version = "ZenBridge"
            timeout = request_timeout

            def log_message(self, *args):
                pass

            def _send(self, status, content_type, body):
                self.send_response(status)
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.end_headers()
                self.wfile.write(body)

            def _json(self, status, payload):
                self._send(status, "application/json; charset=utf-8", json.dumps(payload, ensure_ascii=False).encode("utf-8"))

            def _host_ok(self):
                # Ochrona przed DNS rebinding: żądanie musi być kierowane do adresu pętli zwrotnej.
                return self.headers.get("Host", "") in app.allowed_hosts

            def _token_ok(self, value):
                return value is not None and hmac.compare_digest(value.encode("utf-8"), app.token.encode("utf-8"))

            def do_GET(self):
                if not self._host_ok():
                    return self._json(HTTPStatus.FORBIDDEN, {"error": "bad_host"})
                url = urlsplit(self.path)
                if url.path == "/tools.js":
                    return self._send(HTTPStatus.OK, "text/javascript; charset=utf-8", (_WEB / "tools.js").read_bytes())
                if url.path in ("/", "/index.html"):
                    return self._send(HTTPStatus.OK, "text/html; charset=utf-8", (_WEB / "index.html").read_bytes())
                if url.path == "/view.png":
                    query = parse_qs(url.query)
                    if not self._token_ok((query.get("token") or [None])[0]):
                        return self._json(HTTPStatus.UNAUTHORIZED, {"error": "bad_token"})
                    shot = (query.get("name") or ["gui"])[0]
                    if not re.fullmatch(r"[A-Za-z0-9_.-]{1,80}", shot) or ".." in shot:
                        return self._json(HTTPStatus.BAD_REQUEST, {"error": "bad_name"})
                    path = Path(app.core.config.work_dir) / "screens" / (shot + ".png")
                    if not path.is_file():
                        return self._json(HTTPStatus.NOT_FOUND, {"error": "no_image"})
                    return self._send(HTTPStatus.OK, "image/png", path.read_bytes())
                return self._json(HTTPStatus.NOT_FOUND, {"error": "not_found"})

            def _read_request_body(self):
                # Treść czytamy zanim cokolwiek odpowiemy. Odpowiedź bez przeczytania treści i zamknięcie gniazda
                # daje klientowi błąd połączenia (na Windows WinError 10053) zamiast kodu HTTP.
                try:
                    length = int(self.headers.get("Content-Length", ""))
                except ValueError:
                    return None, HTTPStatus.LENGTH_REQUIRED
                if not 0 <= length <= _MAX_BODY:
                    self.close_connection = True
                    return None, HTTPStatus.REQUEST_ENTITY_TOO_LARGE
                return self.rfile.read(length), None

            def do_POST(self):
                body, problem = self._read_request_body()
                if not self._host_ok():
                    return self._json(HTTPStatus.FORBIDDEN, {"error": "bad_host"})
                if urlsplit(self.path).path != "/api":
                    return self._json(HTTPStatus.NOT_FOUND, {"error": "not_found"})
                if not self._token_ok(self.headers.get("X-ZenBridge-Token")):
                    return self._json(HTTPStatus.UNAUTHORIZED, {"error": "bad_token"})
                if problem == HTTPStatus.LENGTH_REQUIRED:
                    return self._json(HTTPStatus.LENGTH_REQUIRED, {"error": "length_required"})
                if problem is not None:
                    return self._json(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, {"error": "too_large"})
                try:
                    request = json.loads(body.decode("utf-8"))
                except (UnicodeDecodeError, ValueError):
                    return self._json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": {"code": "invalid_request", "message": "treść żądania nie jest JSON w UTF-8", "details": {}}})
                client = "gui" if self.headers.get("X-ZenBridge-Client") == "gui" else "api"
                return self._json(HTTPStatus.OK, app.dispatcher.handle(request, client=client))

        self.httpd = _BoundedServer(("127.0.0.1", port), Handler)
        self.port = self.httpd.server_address[1]
        self.allowed_hosts = {f"127.0.0.1:{self.port}", f"localhost:{self.port}"}

    @property
    def url(self):
        return f"http://127.0.0.1:{self.port}/"

    def serve_forever(self):
        self.httpd.serve_forever(poll_interval=0.2)

    def stop(self):
        # shutdown() czeka na pętlę serwera, więc nie może być wołane z wątku obsługującego żądanie.
        threading.Thread(target=self.httpd.shutdown, daemon=True).start()
