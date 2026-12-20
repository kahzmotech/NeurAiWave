"""Make this process, and everything it starts, unable to open a network socket.

A seccomp filter in the kernel refuses every socket() that is not AF_UNIX.
It cannot be removed once installed, and child processes inherit it.
io_uring is refused as well, because it can create sockets without calling
socket(). 32-bit and x32 system calls are refused so they cannot dodge the check.
"""
import ctypes
import errno
import platform
import socket
import struct

AF_UNIX = 1
PR_SET_DUMPABLE = 4
PR_SET_NO_NEW_PRIVS = 38
PR_SET_SECCOMP = 22
SECCOMP_MODE_FILTER = 2
ALLOW = 0x7FFF0000
DENY = 0x00050000  # SECCOMP_RET_ERRNO, low bits carry the errno

# machine: (audit arch, socket syscall, io_uring_setup syscall)
ARCHES = {
    "x86_64": (0xC000003E, 41, 425),
    "aarch64": (0xC00000B7, 198, 425),
    "riscv64": (0xC00000F3, 198, 425),
}

LD, JEQ, JGE, RET = 0x20, 0x15, 0x35, 0x06


class _Prog(ctypes.Structure):
    _fields_ = [("len", ctypes.c_ushort), ("filter", ctypes.c_void_p)]


def _program(arch, nr_socket, nr_uring):
    # (code, jump if true, jump if false, value). Jumps are relative.
    return [
        (LD, 0, 0, 4),                          # 0 architecture
        (JEQ, 0, 8, arch),                      # 1 other -> 10
        (LD, 0, 0, 0),                          # 2 system call number
        (JGE, 6, 0, 0x40000000),                # 3 x32 -> 10
        (JEQ, 5, 0, nr_uring),                  # 4 io_uring -> 10
        (JEQ, 0, 2, nr_socket),                 # 5 not socket -> 8
        (LD, 0, 0, 16),                         # 6 socket family
        (JEQ, 0, 1, AF_UNIX),                   # 7 not unix -> 9
        (RET, 0, 0, ALLOW),                     # 8
        (RET, 0, 0, DENY | errno.EAFNOSUPPORT),  # 9
        (RET, 0, 0, DENY | errno.EPERM),        # 10
    ]


def _prctl(libc, *args):
    padded = [ctypes.c_ulong(a) if isinstance(a, int) else a for a in args]
    padded += [ctypes.c_ulong(0)] * (5 - len(padded))
    if libc.prctl(*padded) != 0:
        code = ctypes.get_errno()
        raise OSError(code, "prctl failed: " + errno.errorcode.get(code, str(code)))


def engage():
    """Install the block. Raises if the kernel refuses: never run unprotected."""
    machine = platform.machine()
    if machine not in ARCHES:
        raise RuntimeError(f"NeurAiWave has no network lock for {machine} yet")
    code = b"".join(struct.pack("=HBBI", *i) for i in _program(*ARCHES[machine]))
    buf = ctypes.create_string_buffer(code, len(code))
    prog = _Prog(len(code) // 8, ctypes.cast(buf, ctypes.c_void_p))
    libc = ctypes.CDLL(None, use_errno=True)
    _prctl(libc, PR_SET_NO_NEW_PRIVS, 1)
    _prctl(libc, PR_SET_SECCOMP, SECCOMP_MODE_FILTER, ctypes.byref(prog))
    if not is_locked():
        raise RuntimeError("Network lock was installed but does not hold")


def is_locked():
    """Try to open real network sockets. True only if the kernel refuses all."""
    for family in (socket.AF_INET, socket.AF_INET6):
        for kind in (socket.SOCK_STREAM, socket.SOCK_DGRAM):
            try:
                socket.socket(family, kind).close()
                return False
            except OSError:
                pass
    return True


def protect_memory():
    """No core dumps, and other programs of this user cannot read our memory."""
    import resource
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    _prctl(ctypes.CDLL(None, use_errno=True), PR_SET_DUMPABLE, 0)


def computer_online():
    """Does this computer have a default route? Read locally, nothing is sent."""
    try:
        with open("/proc/net/route") as f:
            if any(l.split()[1] == "00000000" for l in f.readlines()[1:] if l.strip()):
                return True
    except OSError:
        pass
    try:
        with open("/proc/net/ipv6_route") as f:
            for line in f:
                p = line.split()
                if p[0] == "0" * 32 and p[1] == "00" and p[-1] != "lo":
                    return True
    except OSError:
        pass
    return False
