"""THE BENCH'S GUARD, loaded as `sitecustomize` by every replayed Python process through `PYTHONPATH` (plan A8 rev. 2, §4,
second layer): no connection beyond loopback — refused and written —, every request to an outside host sent to the fake
Hyperliquid (`fake.py`, third layer) instead, and on exit what the process cost: its CPU, its peak memory, its bytes
(`/proc/self/io`). In the second environment, the `systemctl` its code runs names that environment's units. Inert
without `OI_BENCH_ROOT`."""
import atexit
import errno
import http.client
import ipaddress
import json
import os
import socket
import sys
import time
import urllib.request
from urllib.parse import urlsplit

ROOT, ENV, UNIT = os.environ.get("OI_BENCH_ROOT"), os.environ.get("OI_BENCH_ENV", "a"), os.environ.get("OI_BENCH_UNIT")
FAKE = ("127.0.0.1", int(os.environ.get("OI_BENCH_FAKE_PORT", "8799")))


def record(kind: str, **row) -> None:
    path = os.path.join(ROOT, "registry", f"proc-{ENV}-{UNIT}-{os.getpid()}.jsonl")
    with open(path, "a") as f:
        f.write(json.dumps({"kind": kind, "t": time.time(), "env": ENV, "unit": UNIT, "pid": os.getpid(), **row}) + "\n")


def loopback(host) -> bool:
    try:
        return ipaddress.ip_address(str(host).split("%")[0]).is_loopback
    except ValueError:
        return host == "localhost"


def _guarded(real):
    def connect(self, address):
        if self.family in (socket.AF_INET, socket.AF_INET6) and not loopback(address[0]):
            record("refused", address=str(address))
            raise OSError(errno.ENETUNREACH, f"bench: no connection beyond loopback ({address[0]})")
        return real(self, address)
    return connect


def _tags(host: str) -> dict:
    return {"X-Bench-Host": host, "X-Bench-Env": ENV, "X-Bench-Unit": str(UNIT), "X-Bench-Pid": str(os.getpid())}


_urlopen = urllib.request.urlopen


def urlopen(url, data=None, timeout=socket._GLOBAL_DEFAULT_TIMEOUT, **_kw):
    req = url if isinstance(url, urllib.request.Request) else urllib.request.Request(url, data)
    u = urlsplit(req.full_url)
    if loopback(u.hostname):
        return _urlopen(req, data, timeout)
    to = f"http://{FAKE[0]}:{FAKE[1]}{u.path}" + (f"?{u.query}" if u.query else "")
    fake = urllib.request.Request(to, data if data is not None else req.data, method=req.get_method(),
                                  headers={**dict(req.header_items()), **_tags(u.hostname)})
    return _urlopen(fake, timeout=timeout)


class Kept(http.client.HTTPConnection):
    """`http.client.HTTPSConnection` as the code holds it: to the fake, the real host in a header."""

    def __init__(self, host, port=None, timeout=socket._GLOBAL_DEFAULT_TIMEOUT, **_kw):
        super().__init__(*FAKE, timeout=timeout)
        self.real_host = host

    def putrequest(self, method, url, *a, **kw):
        super().putrequest(method, url, *a, **kw)
        for k, v in _tags(self.real_host).items():
            self.putheader(k, v)


def _exit() -> None:
    def read(path):
        try:
            return open(path).read()
        except OSError:
            return ""
    io = dict(line.split(": ") for line in read("/proc/self/io").splitlines())
    hwm = [line.split()[1] for line in read("/proc/self/status").splitlines() if line.startswith("VmHWM")]
    cg = read("/proc/self/cgroup").strip().split("::")[-1]
    peak = read(f"/sys/fs/cgroup{cg}/memory.peak").strip() if cg else ""
    peak = int(peak) if peak.isdigit() else None
    t = os.times()
    record("exit", cpu_s=t.user + t.system, children_cpu_s=t.children_user + t.children_system,
           vmhwm_kb=int(hwm[0]) if hwm else None, cgroup=cg, cgroup_peak=peak,
           io={k: int(v) for k, v in io.items()}, argv=sys.argv[:2], ideas=IDEAS)


#: THE IDEAS' CPU, per call (plan A8, L1): {name: [calls, CPU seconds, the longest]}
IDEAS: dict = {}


def _timed(name, fn):
    def call(*a, **kw):
        t = time.thread_time()
        try:
            return fn(*a, **kw)
        finally:
            s, row = time.thread_time() - t, IDEAS.setdefault(name, [0, 0.0, 0.0])
            row[0], row[1], row[2] = row[0] + 1, row[1] + s, max(row[2], s)
    return call


class _Ideas:
    """When `openinterests.ideas.trade_ideas` is imported, its judge, `update` and `save` are timed."""

    def find_spec(self, fullname, path=None, target=None):
        if fullname != "openinterests.ideas.trade_ideas":
            return None
        sys.meta_path.remove(self)
        import importlib.util
        spec = importlib.util.find_spec(fullname)
        run = spec.loader.exec_module

        def exec_module(module):
            run(module)
            module.update, module.save = _timed("update", module.update), _timed("save", module.save)
            module.Judge.__call__ = _timed("judge", module.Judge.__call__)
        spec.loader.exec_module = exec_module
        return spec


def _renamed(real):
    def init(self, args, *a, **kw):
        if isinstance(args, (list, tuple)) and args and os.path.basename(str(args[0])) == "systemctl":
            args = [f"openinterests-{ENV}-{x[len('openinterests-'):]}" if str(x).startswith("openinterests-") else x
                    for x in args]
        real(self, args, *a, **kw)
    return init


def install() -> None:
    socket.socket.connect = _guarded(socket.socket.connect)
    socket.socket.connect_ex = _guarded(socket.socket.connect_ex)
    urllib.request.urlopen = urlopen
    http.client.HTTPSConnection = Kept
    if ENV != "a":
        import subprocess
        subprocess.Popen.__init__ = _renamed(subprocess.Popen.__init__)
    sys.meta_path.insert(0, _Ideas())
    record("start", argv=getattr(sys, "argv", [])[:2])
    atexit.register(_exit)


if ROOT:
    install()
