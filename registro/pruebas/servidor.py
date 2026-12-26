"""Los dos extremos del ensayo de trafico: servidor HTTPS en el nucleo y cliente dentro del espacio del modem."""
import http.client
import http.server
import json
import ssl
import sys

ADDRESS, CERTIFICATE = ("10.45.0.1", 8443), "/tmp/lab.pem"


class Handler(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        answer = json.dumps({"accepted": [e["id"] for e in body["events"]]}).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(answer)))
        self.end_headers()
        self.wfile.write(answer)

    def log_message(self, *args):
        pass


def serve():
    server = http.server.ThreadingHTTPServer(ADDRESS, Handler)
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(CERTIFICATE)
    server.socket = context.wrap_socket(server.socket, server_side=True)
    print("listo", flush=True)
    server.serve_forever()


def send():
    context = ssl.create_default_context(cafile=CERTIFICATE)
    for number in range(20):
        events = [{"id": "%d-%d" % (number, i), "lat": 1.5, "lon": 2.5, "relleno": "x" * 120} for i in range(32)]
        link = http.client.HTTPSConnection(*ADDRESS, timeout=10, context=context)
        link.request("POST", "/", json.dumps({"events": events}))
        assert json.loads(link.getresponse().read())["accepted"] == [e["id"] for e in events]
        link.close()


send() if sys.argv[1:] == ["cliente"] else serve()
