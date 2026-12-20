import json, os, socket, sys, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from neuraiwave import capture as C


def ev(code, value, ms, etype=C.EV_KEY):
    return C.EVENT.pack(ms // 1000, ms % 1000 * 1000, etype, code, value)


class Pairing(unittest.TestCase):
    def test_rollover_and_categories(self):
        p = C.Pairer("k")
        self.assertIsNone(p.event(30, 1, 0))
        p.event(36, 1, 80)
        a, j = p.event(30, 0, 100), p.event(36, 0, 190)
        self.assertEqual((a["h"], a["c"], a["s"]), (100, "a", "L"))
        self.assertEqual((j["p"], j["h"], j["s"]), (80, 110, "R"))

    def test_autorepeat_and_lost_release_ignored(self):
        p = C.Pairer("k")
        p.event(30, 1, 0)
        self.assertIsNone(p.event(30, 2, 300))
        self.assertIsNone(p.event(31, 0, 310))
        p.reset()
        self.assertIsNone(p.event(30, 0, 400))

    def test_shortcut_is_marked(self):
        p = C.Pairer("k")
        p.event(29, 1, 0)
        p.event(46, 1, 10)
        self.assertEqual(p.event(46, 0, 60)["x"], 1)

    def test_different_letters_look_the_same(self):
        seen = set()
        for code in C.LEFT:
            p = C.Pairer("k")
            p.event(code, 1, 0)
            seen.add(json.dumps(p.event(code, 0, 90)))
        self.assertEqual(len(seen), 1)

    def test_every_letter_has_one_hand(self):
        self.assertEqual(len(C.LEFT | C.RIGHT), 26)
        self.assertFalse(C.LEFT & C.RIGHT)


class Service(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.dev = os.path.join(self.d.name, "dev")
        os.mkdir(self.dev)
        self.ev0 = os.path.join(self.dev, "event0")
        open(self.ev0, "w").close()
        self.uid = os.getuid()
        self.make(self.uid)

    def make(self, allowed):
        self.path = os.path.join(self.d.name, "s")
        self.srv = C.Server(self.path, allowed, self.dev, whoami=lambda: self.uid)

    def connect(self):
        c = socket.socket(socket.AF_UNIX)
        c.connect(self.path)
        c.settimeout(1)
        self.addCleanup(c.close)
        self.srv.step(.1)
        self.srv.step(.01)
        return c

    def plug(self):
        r, self.w = os.pipe()
        os.set_blocking(r, False)
        self.srv.add_device(self.ev0, r, "kid", "Test keyboard")
        return r

    def type_a(self):
        os.write(self.w, ev(30, 1, 1000) + ev(30, 0, 1090))
        self.srv.step(.1)

    def test_stream(self):
        c = self.connect()
        self.plug()
        self.type_a()
        lines = [json.loads(l) for l in c.recv(4096).splitlines()]
        self.assertEqual(lines[0]["type"], "kbd")
        self.assertEqual(lines[1], {"k": "kid", "p": 1000.0, "h": 90.0, "c": "a", "s": "L", "r": 0, "x": 0})

    def test_other_users_are_refused(self):
        self.make(self.uid + 1)
        self.assertEqual(self.connect().recv(10), b"")
        self.assertFalse(self.srv.clients)

    def test_silent_while_another_user_is_at_the_screen(self):
        c = self.connect()
        self.plug()
        c.recv(4096)
        self.uid += 1
        self.srv.next_seat = 0
        self.srv.step(.01)
        self.type_a()
        c.settimeout(.2)
        with self.assertRaises(TimeoutError):
            c.recv(10)

    def test_keyboard_closes_when_the_agent_leaves(self):
        c = self.connect()
        fd = self.plug()
        c.close()
        self.srv.step(.1)
        self.assertFalse(self.srv.devices)
        with self.assertRaises(OSError):
            os.fstat(fd)

    def test_unplugging(self):
        c = self.connect()
        self.plug()
        os.close(self.w)
        self.srv.step(.1)
        self.assertFalse(self.srv.devices)
        self.srv.step(.01)
        c.close()


if __name__ == "__main__":
    unittest.main()
