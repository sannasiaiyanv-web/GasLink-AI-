from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

CALLBACK_PATH = "/payments/billplz/callback/"
BACKEND = "http://127.0.0.1:8000" + CALLBACK_PATH


class CallbackProxy(BaseHTTPRequestHandler):

    def do_GET(self):
        self.send_error(403, "Access denied")

    def do_POST(self):
        if self.path != CALLBACK_PATH:
            self.send_error(403, "Access denied")
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self.send_error(400)
            return

        if not 0 < length <= 65536:
            self.send_error(400, "Invalid request size")
            return

        if self.headers.get_content_type() != \
                "application/x-www-form-urlencoded":
            self.send_error(415)
            return

        data = self.rfile.read(length)

        request = Request(
            BACKEND,
            data=data,
            headers={
                "Content-Type": "application/x-www-form-urlencoded"
            },
            method="POST"
        )

        try:
            with urlopen(request, timeout=20) as response:
                status = response.status

        except HTTPError as exc:
            status = exc.code

        except (URLError, TimeoutError):
            status = 502

        self.send_response(status)
        self.send_header("Content-Type", "text/plain")
        self.end_headers()
        self.wfile.write(
            b"OK" if status == 200 else b"Request rejected"
        )


print("Billplz callback proxy running on 127.0.0.1:8001")
ThreadingHTTPServer(
    ("127.0.0.1", 8001),
    CallbackProxy
).serve_forever()
