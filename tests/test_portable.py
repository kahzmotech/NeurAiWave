"""Systems other than the one this was written on."""
import base64, contextlib, io, json, os, pathlib, socket, subprocess, sys, tempfile, unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_agent import Base  # noqa: E402
from neuraiwave import capture, doctor, keys, llm, service  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
WORDS = "correct horse battery"


class CannotSeal(keys.MachineSealer):
    def _run(self, args, data):
        raise keys.SealError("unrecognized option '--user'")


class NoSealing(Base):
    def setUp(self):
        super().setUp()
        self.sealer = CannotSeal()
        self.a = self.make()

    def test_passphrase_is_required_and_is_the_only_key(self):
        self.assertTrue(self.ask("status")["need_passphrase"])
        self.assertFalse(self.ask("consent", emergency="112")["ok"])
        self.assertFalse(self.ask("consent", emergency="112", passphrase="short")["ok"])
        self.assertFalse(self.a.keys.exists())
        self.assertTrue(self.ask("consent", emergency="112", passphrase=WORDS)["ok"])
        self.assertEqual(self.ask("status")["key"], {"seal": "none", "passphrase": True})
        self.assertFalse(self.ask("passphrase", old=WORDS, new="")["ok"])  # cannot be removed
        self.assertTrue(self.ask("passphrase", old=WORDS, new=WORDS + "2")["ok"])
        self.ask("note", text="kept")
        self.a.store.close()
        self.a = self.make()
        self.assertEqual(self.ask("status")["state"], "locked")
        self.assertFalse(self.ask("unlock", passphrase=WORDS)["ok"])
        self.assertTrue(self.ask("unlock", passphrase=WORDS + "2")["ok"])
        self.assertEqual(self.ask("status")["notes"][0]["text"], "kept")


class Sealing(Base):
    def test_tpm_is_only_claimed_when_it_was_used(self):
        blob = lambda h: base64.b64encode(bytes.fromhex(h) + b"rest")
        tpm, host = blob("ef4ac13679a9480ea7db68897f9f165d"), blob("55b9ed1d38594d43a8319d2ebb332ac6")
        for b, kind in ((tpm, "tpm2"), (host, "host"), (b"not base64!", "host")):
            s = keys.MachineSealer()
            s._run = lambda args, data, b=b: b
            self.assertEqual(s.seal(b"x"), (kind, b))
        path = pathlib.Path(self.d.name, "key.json")
        path.write_text(json.dumps({"v": 1, "seal": "tpm2", "pass": None, "blob": base64.b64encode(host).decode()}))
        self.assertEqual(self.a.keys.info()["seal"], "host")  # the wrong label of version 0.1 is corrected

    def test_not_asked_for_where_sealing_works(self):
        self.assertFalse(self.ask("status")["need_passphrase"])

    def test_a_sealed_key_is_never_downgraded(self):
        self.ask("consent", emergency="112")
        before = pathlib.Path(self.a.keys.path).read_text()
        self.a.keys.sealer = CannotSeal()
        with self.assertRaises(keys.SealError):
            self.a.keys._write(b"x" * 32, WORDS, True)
        self.assertEqual(pathlib.Path(self.a.keys.path).read_text(), before)


class Root(unittest.TestCase):
    def test_root_is_given_up_in_the_right_order(self):
        calls = []
        names = ("makedirs", "chown", "chmod", "setgroups", "setresgid", "setresuid", "chdir")
        with contextlib.ExitStack() as s:
            for n in names:
                s.enter_context(mock.patch.object(capture.os, n, lambda *a, n=n, **k: calls.append(n)))
            s.enter_context(mock.patch.object(capture.os, "getresuid", lambda: (9, 9, 9)))
            s.enter_context(mock.patch.object(capture.os, "getresgid", lambda: (9, 9, 9)))
            s.enter_context(mock.patch("pwd.getpwnam", lambda n: mock.Mock(pw_uid=9, pw_gid=9)))
            s.enter_context(mock.patch("grp.getgrnam", lambda n: mock.Mock(gr_gid=8)))
            capture.drop_root("neuraiwave", "/run/x")
            self.assertEqual(calls, list(names))
            s.enter_context(mock.patch.object(capture.os, "getresuid", lambda: (9, 9, 0)))
            with self.assertRaises(RuntimeError):
                capture.drop_root("neuraiwave", "/run/x")


class Commands(unittest.TestCase):
    def test_doctor_explains_every_problem(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            bad = doctor.show([("ok", "fine", "unused"), ("warn", "meh", "do this"), ("FAIL", "broken", "do that")])
        self.assertEqual(bad, 1)
        self.assertIn("do that", out.getvalue())
        self.assertNotIn("unused", out.getvalue())
        with mock.patch("platform.machine", lambda: "i686"):
            self.assertIn(doctor.BAD, [x[0] for x in doctor.needs()])

    def test_a_leftover_socket_file_is_not_a_running_service(self):
        with tempfile.TemporaryDirectory() as d:
            path = d + "/s"
            s = socket.socket(socket.AF_UNIX)
            s.bind(path)
            s.listen()
            self.assertTrue(doctor.answers(path))
            s.close()
            self.assertTrue(os.path.exists(path))
            self.assertFalse(doctor.answers(path))

    def test_help_and_version(self):
        run = lambda *a: subprocess.run([sys.executable, "-I", ROOT / "run.py", *a], capture_output=True, text=True)
        self.assertRegex(run("version").stdout, r"^NeurAiWave \d+\.\d+\.\d+\nCopyright .* Minhajul Hossain")
        self.assertIn("doctor", run("help").stdout)
        self.assertEqual(run("nonsense").returncode, 2)

    def test_own_llama_server_is_found(self):
        with mock.patch.dict(os.environ, NEURAIWAVE_LLAMA_SERVER="/opt/x/llama-server"):
            self.assertEqual(llm.find_server(), "/opt/x/llama-server")

    def test_start_reports_why_it_failed(self):
        with mock.patch.object(service, "running", lambda: False), \
             mock.patch.object(service, "has_systemd", lambda: False), \
             mock.patch.object(service.subprocess, "Popen", side_effect=OSError("no python")):
            self.assertIn("no python", service.start(0))


class Scripts(unittest.TestCase):
    def run_sh(self, script, *args, **env):
        return subprocess.run(["sh", ROOT / script, *args], capture_output=True, text=True,
                              env={**os.environ, **env}, stdin=subprocess.DEVNULL)

    def test_syntax_help_and_bad_options(self):
        for s in ("install.sh", "uninstall.sh", "get-model.sh"):
            self.assertEqual(subprocess.run(["sh", "-n", ROOT / s]).returncode, 0, s)
            self.assertIn("Usage", self.run_sh(s, "--help").stdout, s)
            self.assertEqual(self.run_sh(s, "--nonsense").returncode, 2, s)

    def plan(self, os_release, **env):
        with tempfile.NamedTemporaryFile("w", suffix=".os") as f:
            f.write(os_release)
            f.flush()
            return self.run_sh("install.sh", "--dry-run", NEURAIWAVE_OS_RELEASE=f.name, **env)

    def test_every_family_gets_its_packages(self):
        for ids, package in (("ID=ubuntu", "gir1.2-adw-1"), ("ID=linuxmint\nID_LIKE=\"ubuntu debian\"", "gir1.2-adw-1"),
                             ("ID=fedora", "python3-gobject"), ("ID=cachyos\nID_LIKE=arch", "python-gobject"),
                             ("ID=\"opensuse-tumbleweed\"\nID_LIKE=\"opensuse suse\"", "typelib-1_0-Adw-1"),
                             ("ID=alpine", "py3-gobject3"), ("ID=void", "python3-cryptography")):
            r = self.plan(ids)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn(package, r.stdout, ids)

    def test_unknown_and_unsupported_systems_are_told_what_to_do(self):
        r = self.plan("ID=somethingelse")
        self.assertIn("PyGObject", r.stdout)
        r = self.plan("ID=nixos")
        self.assertEqual(r.returncode, 1)
        self.assertIn("NixOS", r.stderr)


if __name__ == "__main__":
    unittest.main()
