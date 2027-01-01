"""The doorman stands beside the program of webhook-platform and only adds which release and which pod answered."""

import base64
import contextlib
import http.client
import json
import pathlib
import re
import subprocess
import sys
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = pathlib.Path(__file__).resolve().parent.parent
for part in ("standin", "realapp"):
    sys.path.insert(0, str(ROOT / part))
import app  # noqa: E402
import doorman  # noqa: E402


class Program(BaseHTTPRequestHandler):
    """Writes down what reaches it, and answers as the test says."""

    def log_message(self, *_):
        pass

    def take(self):
        length = int(self.headers.get("content-length", "0"))
        self.server.seen.append((self.command, self.path, self.headers.get_all("webhook-id") or [], self.rfile.read(length)))
        if self.server.status is None:
            return
        self.send_response(self.server.status)
        self.send_header("x-release", "made up by the program")
        self.send_header("x-pod", "made up by the program")
        self.send_header("content-type", "application/json")
        self.send_header("retry-after", "2")
        self.send_header("content-length", "2")
        self.end_headers()
        self.wfile.write(b"{}")

    do_GET = do_POST = take


@contextlib.contextmanager
def serving(server):
    thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True)
    thread.start()
    try:
        yield server.server_address[1]
    finally:
        server.shutdown()
        server.server_close()


class Doorman(unittest.TestCase):
    def setUp(self):
        self.fresh(202)

    def fresh(self, status):
        self.program = ThreadingHTTPServer(("127.0.0.1", 0), Program)
        self.addCleanup(self.program.server_close)
        self.program.seen, self.program.status = [], status

    @contextlib.contextmanager
    def door(self):
        with serving(self.program) as inside, serving(doorman.server("127.0.0.1", 0, inside, "abc123", "pod-7")) as outside:
            yield outside

    def ask(self, port, method="POST", path="/hooks/good", body=b'{"order": 1}', headers=(("webhook-id", "good-1"),)):
        connection = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        try:
            connection.putrequest(method, path)
            for name, value in headers:
                connection.putheader(name, value)
            connection.putheader("content-length", str(len(body)))
            connection.endheaders(body)
            answer = connection.getresponse()
            return answer.status, answer.headers, answer.read()
        finally:
            connection.close()

    def test_it_names_who_answered_whatever_the_program_says(self):
        for status in (202, 401, 500, 503):
            self.fresh(status)
            with self.door() as port:
                given, headers, body = self.ask(port)
            self.assertEqual((given, body), (status, b"{}"))
            self.assertEqual(headers.get_all("x-release"), ["abc123"])
            self.assertEqual(headers.get_all("x-pod"), ["pod-7"])
            self.assertEqual((headers["content-type"], headers["retry-after"]), ("application/json", "2"))

    def test_the_request_reaches_the_program_as_it_came(self):
        with self.door() as port:
            # Twice stays twice: the program refuses that, and the doorman must not repair it.
            self.ask(port, headers=(("webhook-id", "one"), ("webhook-id", "two")), body=b"\x00\xffas it is")
            self.ask(port, method="GET", path="/health/ready", body=b"", headers=())
        self.assertEqual(self.program.seen, [("POST", "/hooks/good", ["one", "two"], b"\x00\xffas it is"), ("GET", "/health/ready", [], b"")])

    def test_no_answer_stays_no_answer_and_is_asked_for_once(self):
        self.program.status = None
        with self.door() as port:
            with self.assertRaises((http.client.HTTPException, ConnectionError)):
                self.ask(port)
        self.assertEqual(len(self.program.seen), 1)

    def test_nobody_inside_is_no_answer(self):
        with serving(doorman.server("127.0.0.1", 0, 1, "abc123", "pod-7")) as port:
            with self.assertRaises((http.client.HTTPException, ConnectionError)):
                self.ask(port)

    def test_a_length_that_is_none_or_too_large_is_not_read(self):
        with self.door() as port:
            for length in ("x", "-1", str(doorman.LARGEST + 1)):
                connection = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
                connection.putrequest("POST", "/hooks/good")
                connection.putheader("content-length", length)
                connection.endheaders()
                with self.assertRaises((http.client.HTTPException, ConnectionError), msg=length):
                    connection.getresponse()
                connection.close()
        self.assertEqual(self.program.seen, [])

    def test_the_front_cannot_send_more_than_it_takes(self):
        self.assertIn("client_max_body_size 256k;", (ROOT / "front" / "nginx.conf").read_text())
        self.assertGreaterEqual(doorman.LARGEST, 256 * 1024)


class Feeds(unittest.TestCase):
    """The program takes a secret as "whsec_" and base64, and the clients sign with the bytes of the stand-in. The files hold the
    base64 alone."""

    def feeds(self, file):
        return {one["name"]: base64.b64decode(one["secrets"][0], validate=True)
                for one in json.loads((ROOT / "realapp" / file).read_text())["feeds"]}

    def test_the_cluster_puts_in_front_what_the_program_wants(self):
        line = re.search(r"^docker exec lab-control-plane sed -i '(.*)' /repo/realapp/feeds\.json /repo/realapp/refusesfeeds\.json$",
                         (ROOT / ".github" / "scripts" / "cluster.sh").read_text(), re.MULTILINE)
        self.assertIsNotNone(line)
        for file in ("feeds.json", "refusesfeeds.json"):
            path = ROOT / "realapp" / file
            self.assertNotIn("whsec_", path.read_text(), file)
            made = subprocess.run(["sed", line[1], str(path)], capture_output=True, text=True, check=True).stdout
            secrets = [secret for one in json.loads(made)["feeds"] for secret in one["secrets"]]
            self.assertEqual(len(secrets), 2, file)
            for secret in secrets:
                self.assertRegex(secret, r"^whsec_(?!whsec_)[A-Za-z0-9+/]+=*$")

    def test_the_clients_can_sign_for_the_good_feed(self):
        feeds = self.feeds("feeds.json")
        self.assertEqual(feeds["good"], app.SECRET)
        self.assertEqual(set(feeds), {"good", "forged"})
        for secret in feeds.values():
            self.assertTrue(24 <= len(secret) <= 64)
        self.assertNotEqual(feeds["good"], feeds["forged"])

    def test_a_release_that_refuses_has_another_secret_for_it(self):
        feeds = self.feeds("refusesfeeds.json")
        self.assertEqual(set(feeds), {"good", "forged"})
        self.assertNotIn(app.SECRET, feeds.values())
        self.assertEqual(len(set(feeds.values())), 2)


if __name__ == "__main__":
    unittest.main()
