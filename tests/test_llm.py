import hashlib, json, os, stat, sys, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from neuraiwave import llm

GOOD = {"summary": "Your keys are held longer than usual.", "everyday_causes": ["poor sleep"],
        "medical_context": "This kind of change has been seen in studies of movement disorders.",
        "questions_for_doctor": ["Could my new medicine do this?"]}
TREND = {"level": "steady", "features": {}, "patterns": []}
FAKE = '''#!%s
import http.server, json, socketserver, sys
ANSWER = %r
class H(http.server.BaseHTTPRequestHandler):
    def address_string(self): return "x"
    def log_message(self, *a): pass
    def reply(self, d):
        b = json.dumps(d).encode(); self.send_response(200)
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self): self.reply({})
    def do_POST(self):
        q = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        assert q["response_format"]["type"] == "json_schema"
        self.reply({"choices": [{"message": {"content": ANSWER}}]})
if ANSWER is None: sys.exit(1)
socketserver.UnixStreamServer(sys.argv[sys.argv.index("--host") + 1], H).serve_forever()
'''


class Checks(unittest.TestCase):
    def test_good_answer(self):
        self.assertEqual(llm.check(json.dumps(GOOD)), GOOD)

    def test_forbidden_answers(self):
        for text in ("You have Parkinson's disease.", "You likely have MS.", "You may have Parkinson's.",
                     "You don't have anything serious.", "You are diagnosed with MCI.", "Take 100 mg daily.",
                     "There is no need to see a doctor.", "Levodopa can help."):
            with self.assertRaises(llm.ModelError, msg=text):
                llm.check(json.dumps(dict(GOOD, summary=text)))

    def test_ordinary_sentences_pass(self):
        for text in ("If you have noticed a tremor, mention it.", "You have been typing more slowly.",
                     "Do you have any questions for them?"):
            llm.check(json.dumps(dict(GOOD, summary=text)))

    def test_broken_shapes(self):
        for raw in ("", "hello", "[]", "{}", json.dumps(dict(GOOD, summary="")),
                    json.dumps(dict(GOOD, everyday_causes="sleep")), json.dumps(dict(GOOD, summary="x" * 5000))):
            with self.assertRaises(llm.ModelError):
                llm.check(raw)


class Running(unittest.TestCase):
    def model(self, answer, sha=None):
        self.d = tempfile.TemporaryDirectory()
        self.addCleanup(self.d.cleanup)
        with open(os.path.join(self.d.name, llm.MODEL_FILE), "wb") as f:
            f.write(b"weights")
        server = os.path.join(self.d.name, "server")
        with open(server, "w") as f:
            f.write(FAKE % (sys.executable, answer))
        os.chmod(server, stat.S_IRWXU)
        return llm.LocalModel(self.d.name, self.d.name, sha or hashlib.sha256(b"weights").hexdigest(), server)

    def test_round_trip_and_cleanup(self):
        m = self.model("<think>hm</think>" + json.dumps(GOOD))
        r = m.explain(TREND, [], 20)
        self.assertEqual((r["summary"], r["source"]), (GOOD["summary"], llm.MODEL_NAME))
        self.assertFalse(os.path.exists(m.sock))

    def test_wrong_file_is_never_run(self):
        with self.assertRaisesRegex(llm.ModelError, "checksum"):
            self.model(json.dumps(GOOD), "0" * 64).explain(TREND, [], 20)

    def test_crash_is_reported(self):
        with self.assertRaisesRegex(llm.ModelError, "stopped"):
            self.model(None).explain(TREND, [], 20)


if __name__ == "__main__":
    unittest.main()
