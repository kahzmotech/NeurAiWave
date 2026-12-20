"""Keyboard capture service. The only part that can see which key was pressed.

For every keystroke it sends a category, a hand and timings, then forgets the
key. It opens keyboards only while the agent is connected, so pausing in the
dashboard really does close them. It keeps no files and prints no key data.
"""
import ctypes
import fcntl
import hashlib
import json
import os
import selectors
import socket
import struct
import sys
import time

from . import netlock

EVENT = struct.Struct("llHHi")
EV_SYN, EV_KEY, SYN_DROPPED = 0, 1, 3
DEFAULT_SOCKET = "/run/neuraiwave/capture.sock"

LEFT = {16, 17, 18, 19, 20, 30, 31, 32, 33, 34, 44, 45, 46, 47, 48}
RIGHT = {21, 22, 23, 24, 25, 35, 36, 37, 38, 49, 50}
DIGITS = set(range(2, 12))
PUNCT = {12, 13, 26, 27, 39, 40, 41, 43, 51, 52, 53, 86}
BACKSPACE, DELETE, SPACE = 14, 111, 57
ENTER = {28, 96}
NAV = {102, 103, 104, 105, 106, 107, 108, 109, 110, 15}
SHIFT = {42, 54}
COMMAND = {29, 97, 56, 125, 126}   # Ctrl, left Alt, Super
OTHER_MOD = {58, 69, 70, 100}      # locks, AltGr


def classify(code):
    """Key code -> (category, hand). This is all that survives of the key."""
    if code in LEFT:
        return "a", "L"
    if code in RIGHT:
        return "a", "R"
    if code == SPACE:
        return "s", "-"
    if code in (BACKSPACE, DELETE):
        return "b", "-"
    if code in DIGITS:
        return "n", "-"
    if code in PUNCT:
        return "p", "-"
    if code in ENTER:
        return "e", "-"
    if code in SHIFT or code in COMMAND or code in OTHER_MOD:
        return "m", "-"
    if code in NAV:
        return "v", "-"
    return "o", "-"


class Pairer:
    """Turns key-down and key-up events into anonymous keystrokes."""

    def __init__(self, kbd):
        self.kbd = kbd
        self.down = {}
        self.last = None

    def event(self, code, value, t_ms):
        if value == 1:
            repeat = int(code == self.last)
            if code not in SHIFT and code not in COMMAND and code not in OTHER_MOD:
                self.last = code
            shortcut = int(any(c in self.down for c in COMMAND))
            self.down[code] = (t_ms, repeat, shortcut)
        elif value == 0 and code in self.down:
            start, repeat, shortcut = self.down.pop(code)
            cat, hand = classify(code)
            return {"k": self.kbd, "p": round(start, 1), "h": round(t_ms - start, 1),
                    "c": cat, "s": hand, "r": repeat, "x": shortcut}
        return None

    def reset(self):
        self.down.clear()
        self.last = None


def _ior(nr, size):
    return (2 << 30) | (size << 16) | (ord("E") << 8) | nr


def is_keyboard(bits):
    """Has every letter and a space bar (so not a mouse or a power button)."""
    return all(bits[c // 8] >> (c % 8) & 1 for c in LEFT | RIGHT | {SPACE})


def open_keyboard(path):
    """Open a device if it is a real keyboard. Returns (fd, id, name) or None."""
    real = os.path.realpath("/sys/class/input/" + os.path.basename(path))
    if "/devices/virtual/input/" in real and not os.environ.get("NEURAIWAVE_ALLOW_VIRTUAL"):
        return None  # software keyboards: typing made by programs, not by you
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_CLOEXEC)
    except OSError:
        return None
    try:
        bits = bytearray(96)
        fcntl.ioctl(fd, _ior(0x20 + EV_KEY, len(bits)), bits)
        if not is_keyboard(bits):
            os.close(fd)
            return None
        ids = bytearray(8)
        fcntl.ioctl(fd, _ior(0x02, 8), ids)
        name = bytearray(128)
        fcntl.ioctl(fd, _ior(0x06, 128), name)
        fcntl.ioctl(fd, (1 << 30) | (4 << 16) | (ord("E") << 8) | 0xA0,
                    struct.pack("i", time.CLOCK_MONOTONIC))
        label = name.split(b"\0")[0].decode("utf-8", "replace")
        return fd, hashlib.sha256(bytes(ids) + label.encode()).hexdigest()[:8], label
    except OSError:
        os.close(fd)
        return None


def active_uid():
    """User ID of whoever is at the screen now, from logind. None if nobody."""
    for name in ("libsystemd.so.0", "libelogind.so.0"):
        try:
            uid = ctypes.c_uint32()
            if ctypes.CDLL(name).sd_seat_get_active(b"seat0", None, ctypes.byref(uid)) >= 0:
                return uid.value
        except (OSError, AttributeError):
            pass
    return None


def drop_root(user, run_dir):
    """Without systemd this starts as root. Keep only the right to read keyboards."""
    import grp
    import pwd
    who, keyboards = pwd.getpwnam(user), grp.getgrnam("input").gr_gid
    os.makedirs(run_dir, mode=0o755, exist_ok=True)
    os.chown(run_dir, who.pw_uid, who.pw_gid)
    os.chmod(run_dir, 0o755)
    os.setgroups([keyboards])
    os.setresgid(who.pw_gid, who.pw_gid, who.pw_gid)
    os.setresuid(who.pw_uid, who.pw_uid, who.pw_uid)
    os.chdir("/")
    if 0 in os.getresuid() + os.getresgid():
        raise RuntimeError("Root rights could not be given up")


class Server:
    def __init__(self, path, allowed_uid, device_dir="/dev/input", whoami=active_uid):
        self.path, self.allowed_uid = path, allowed_uid
        self.device_dir, self.whoami = device_dir, whoami
        self.sel = selectors.DefaultSelector()
        self.clients, self.devices = set(), {}
        self.next_scan = self.next_seat = 0.0
        self.user_active = False
        if os.path.exists(path):
            os.unlink(path)
        self.listener = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.listener.bind(path)
        os.chmod(path, 0o666)  # the kernel-reported user ID below is the gate
        self.listener.listen(4)
        self.listener.setblocking(False)
        self.sel.register(self.listener, selectors.EVENT_READ, self.accept)

    def accept(self, _):
        conn, _addr = self.listener.accept()
        creds = conn.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12)
        # One listener only: while the agent is connected, no other program can listen along
        if struct.unpack("3i", creds)[1] != self.allowed_uid or self.clients:
            conn.close()
            return
        conn.setblocking(False)
        self.clients.add(conn)
        self.sel.register(conn, selectors.EVENT_READ, self.client_gone)
        for dev in self.devices.values():
            self.send({"type": "kbd", "id": dev[1], "name": dev[2]}, conn)
        self.next_scan = 0

    def client_gone(self, conn):
        try:
            if conn.recv(64):
                return
        except BlockingIOError:
            return
        except OSError:
            pass
        self.drop(conn)

    def drop(self, conn):
        if conn in self.clients:
            self.clients.discard(conn)
            self.sel.unregister(conn)
            conn.close()
        if not self.clients:
            for path in list(self.devices):
                self.close_device(path)

    def send(self, obj, only=None):
        data = (json.dumps(obj, separators=(",", ":")) + "\n").encode()
        for conn in [only] if only else list(self.clients):
            try:
                if conn.send(data) != len(data):
                    self.drop(conn)
            except OSError:
                self.drop(conn)

    def scan(self):
        found = {os.path.join(self.device_dir, n) for n in os.listdir(self.device_dir)
                 if n.startswith("event")}
        for path in [p for p in self.devices if p not in found]:
            self.close_device(path)
        for path in found - set(self.devices):
            dev = open_keyboard(path)
            if dev:
                self.add_device(path, *dev)

    def add_device(self, path, fd, kid, name):
        self.devices[path] = (fd, kid, name, Pairer(kid))
        self.sel.register(fd, selectors.EVENT_READ, lambda _fd, p=path: self.read(p))
        self.send({"type": "kbd", "id": kid, "name": name})

    def close_device(self, path):
        fd = self.devices.pop(path)[0]
        self.sel.unregister(fd)
        os.close(fd)

    def read(self, path):
        fd, _kid, _name, pairer = self.devices[path]
        try:
            data = os.read(fd, EVENT.size * 64)
        except BlockingIOError:
            return
        except OSError:
            data = b""
        if not data:
            self.close_device(path)
            return
        for off in range(0, len(data) - EVENT.size + 1, EVENT.size):
            sec, usec, etype, code, value = EVENT.unpack_from(data, off)
            if etype == EV_SYN and code == SYN_DROPPED:
                pairer.reset()
            elif etype == EV_KEY:
                stroke = pairer.event(code, value, sec * 1000 + usec / 1000)
                if stroke and self.user_active:
                    self.send(stroke)

    def step(self, timeout=1.0):
        now = time.monotonic()
        if now >= self.next_seat:
            self.user_active = self.whoami() == self.allowed_uid
            self.next_seat = now + 1
        if self.clients and now >= self.next_scan:
            self.scan()
            self.next_scan = now + 3
        for key, _ in self.sel.select(timeout):
            # An earlier callback in this batch may have closed this one.
            if key.fd in self.sel.get_map() and self.sel.get_key(key.fd) is key:
                key.data(key.fileobj)


def main():
    uid = os.environ.get("NEURAIWAVE_UID", "")
    if not uid.isdigit():
        sys.exit("NEURAIWAVE_UID is not set. Run install.sh again.")
    path = os.environ.get("NEURAIWAVE_CAPTURE_SOCKET", DEFAULT_SOCKET)
    if os.geteuid() == 0:
        try:
            drop_root(os.environ.get("NEURAIWAVE_RUN_AS", "neuraiwave"), os.path.dirname(path))
        except KeyError as e:
            sys.exit(f"{e.args[0]}. Run install.sh again.")
    netlock.engage()
    netlock.protect_memory()
    server = Server(path, int(uid))
    print("NeurAiWave capture is ready. Network: blocked.", flush=True)
    while True:
        server.step()
