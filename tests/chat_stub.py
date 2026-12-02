from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from queue import Queue
import threading


@contextmanager
def chat_stub(reply, *, fail_first=False, models=()):
    requests = Queue()
    body = json.dumps({"choices": [{"message": {"content": reply}}]}).encode()

    class Handler(BaseHTTPRequestHandler):
        reject_next = fail_first

        def do_GET(self):
            if self.path != "/v1/models" or not models:
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"data": [{"id": model} for model in models]}).encode())

        def do_POST(self):
            payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            requests.put((self.path, payload))
            if Handler.reject_next:
                Handler.reject_next = False
                self.send_error(503)
                return
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    with HTTPServer(("127.0.0.1", 0), Handler) as server:
        worker = threading.Thread(target=server.serve_forever)
        worker.start()
        try:
            yield server.server_port, requests
        finally:
            server.shutdown()
            worker.join()
