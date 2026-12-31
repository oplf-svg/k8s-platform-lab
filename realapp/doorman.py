"""Stands beside the program of webhook-platform and says which release and which pod answered.

The program names neither, and the gate reads only the answers of the new release. It takes a request on PORT, hands it to the
program on PROGRAM_PORT of the same pod, once, and gives back what came, with x-release and x-pod. If nothing came, nothing
goes back: the connection just ends, and the front counts it as unanswered. It counts nothing and repeats nothing.
"""

import http.client
import os
import signal
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

# As much as the front lets through (front/nginx.conf).
LARGEST = 256 * 1024
# Longer than the front waits, so that the front decides when it has waited long enough.
PATIENCE = 10.0
# What belongs to one connection, and what only the doorman may say.
NOT_PASSED_ON = {"connection", "keep-alive", "transfer-encoding", "content-length", "server", "date", "x-release", "x-pod"}


class Server(ThreadingHTTPServer):
    daemon_threads = False
    block_on_close = True
    request_queue_size = 128


def server(host, port, program_port, release, pod):
    class Handler(BaseHTTPRequestHandler):
        # HTTP/1.0, so every answer ends its connection, as with the stand-in.
        timeout = PATIENCE

        def log_message(self, *_):
            pass

        def pass_on(self):
            given = self.headers.get("content-length", "0")
            if not (given.isascii() and given.isdigit()) or int(given) > LARGEST:
                return
            body = self.rfile.read(int(given))
            connection = http.client.HTTPConnection("127.0.0.1", program_port, timeout=PATIENCE)
            try:
                connection.putrequest(self.command, self.path, skip_host=True, skip_accept_encoding=True)
                for name, value in self.headers.items():
                    if name.lower() != "connection":
                        connection.putheader(name, value)
                connection.endheaders(body)
                answer = connection.getresponse()
                text = answer.read()
            except (OSError, http.client.HTTPException):
                return
            finally:
                connection.close()
            self.send_response_only(answer.status)
            for name, value in answer.getheaders():
                if name.lower() not in NOT_PASSED_ON:
                    self.send_header(name, value)
            self.send_header("x-release", release)
            self.send_header("x-pod", pod)
            self.send_header("content-length", str(len(text)))
            self.end_headers()
            self.wfile.write(text)

        do_GET = do_POST = pass_on

    return Server((host, port), Handler)


def main(env=os.environ):
    # Without the name the gate would take the answers for the front's own, and measure nothing.
    door = server(env.get("HOST", "0.0.0.0"), int(env.get("PORT", "8080")), int(env["PROGRAM_PORT"]), env["RELEASE"], env.get("HOSTNAME", "local"))

    # Kubernetes asks it to end only after the program has ended (it is a sidecar), so there is nothing to wait for. A process
    # with number 1 ignores the signal unless it says what to do.
    def stop(*_):
        threading.Thread(target=door.shutdown).start()

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    print(f"listening on {door.server_address[1]}", flush=True)
    door.serve_forever(poll_interval=0.1)
    door.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
