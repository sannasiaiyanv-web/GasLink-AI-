
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import urllib.request
import urllib.error

CALLBACK_PATH = "/payments/billplz/callback/"
DJANGO_URL = "http://127.0.0.1:8000" + CALLBACK_PATH


class CallbackProxy(BaseHTTPRequestHandler):

    def reply(self, status, body):
        self.send_response(status)
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self.reply(404, b"Not Found")

    def do_POST(self):

        # Only allow the Billplz callback endpoint
        if self.path != CALLBACK_PATH:
            self.reply(404, b"Not Found")
            return

        if self.headers.get("Transfer-Encoding"):
            self.reply(400, b"Unsupported encoding")
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self.reply(400, b"Invalid request")
            return

        if not 0 < length <= 16384:
            self.reply(400, b"Invalid request size")
            return

        if self.headers.get_content_type() != "application/x-www-form-urlencoded":
            self.reply(415, b"Unsupported content type")
            return

        self.connection.settimeout(10)

        try:
            body = self.rfile.read(length)

            request = urllib.request.Request(
                DJANGO_URL,
                data=body,
                headers={
                    "Content-Type": "application/x-www-form-urlencoded"
                },
                method="POST",
            )

            with urllib.request.urlopen(request, timeout=10) as response:
                self.reply(response.status, b"OK")

        except urllib.error.HTTPError as error:
            self.reply(error.code, b"Callback rejected")

        except (OSError, urllib.error.URLError):
            self.reply(502, b"Callback unavailable")


if __name__ == "__main__":
    server = ThreadingHTTPServer(
        ("127.0.0.1", 8003),
        CallbackProxy
    )

    print("GasLink Callback Proxy started")
    print("Listening on http://127.0.0.1:8003")
    print("Only Billplz POST callbacks are permitted")

    server.serve_forever()
