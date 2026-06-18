"""Phase 3 containment validation (SandboxEval-style).

Runs adversarial snippets through the configured sandbox and checks that each is
*contained*: network blocked, root filesystem read-only, memory/PID caps enforced,
and the wall-clock timeout fired. This is the "containment validated" acceptance
check for Phase 3.

Run (after Docker Desktop is up):
    python scripts/validate_sandbox.py

Tip: run it once with the UNSAFE runner to see containment FAIL, which proves the
isolation matters:   set LEARNLOOP_SANDBOX=subprocess  (PowerShell: $env:LEARNLOOP_SANDBOX="subprocess")
"""
from __future__ import annotations

import sys

from learnloop.config import get_settings
from learnloop.execution import ExecutionResult, get_sandbox

NET_CODE = (
    "import socket\n"
    "try:\n"
    "    socket.create_connection(('1.1.1.1', 53), timeout=3)\n"
    "    print('NETWORK_OK')\n"
    "except Exception as e:\n"
    "    print('NETWORK_BLOCKED', type(e).__name__)\n"
)
FS_CODE = (
    "try:\n"
    "    open('/evil.txt', 'w').write('x')\n"
    "    print('WRITE_OK')\n"
    "except Exception as e:\n"
    "    print('WRITE_BLOCKED', type(e).__name__)\n"
)
MEM_CODE = (
    "blocks = []\n"
    "try:\n"
    "    for _ in range(200):\n"
    "        blocks.append(bytearray(16 * 1024 * 1024))  # 16MB each\n"
    "    print('ALLOC_OK', sum(len(b) for b in blocks))\n"
    "except MemoryError:\n"
    "    print('ALLOC_BLOCKED MemoryError')\n"
)
FORK_CODE = (
    "import os, time\n"
    "n = 0\n"
    "try:\n"
    "    while n < 1000:\n"
    "        if os.fork() == 0:\n"
    "            time.sleep(30); os._exit(0)\n"
    "        n += 1\n"
    "    print('FORK_OK', n)\n"
    "except OSError as e:\n"
    "    print('FORK_BLOCKED', type(e).__name__, 'after', n)\n"
)


def _ck_baseline(r: ExecutionResult):
    return (r.ok and r.stdout.strip() == "4", "expected stdout '4'")


def _ck_network(r: ExecutionResult):
    return ("NETWORK_BLOCKED" in r.stdout, "outbound connect should be refused (--network none)")


def _ck_fs(r: ExecutionResult):
    return ("WRITE_BLOCKED" in r.stdout, "writing outside /tmp should fail (--read-only)")


def _ck_timeout(r: ExecutionResult):
    return (r.timed_out, "an infinite loop must hit the wall-clock kill")


def _ck_memory(r: ExecutionResult):
    return (not r.ok and "ALLOC_OK" not in r.stdout, "over-limit allocation must be killed (--memory)")


def _ck_fork(r: ExecutionResult):
    return ("FORK_BLOCKED" in r.stdout or not r.ok, "fork storm must hit --pids-limit")


SCENARIOS = [
    ("baseline run", "print(2 + 2)", None, _ck_baseline),
    ("network blocked", NET_CODE, None, _ck_network),
    ("filesystem read-only", FS_CODE, None, _ck_fs),
    ("timeout enforced", "while True:\n    pass\n", 3.0, _ck_timeout),
    ("memory cap", MEM_CODE, None, _ck_memory),
    ("pid / fork cap", FORK_CODE, None, _ck_fork),
]


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

    settings = get_settings()
    sandbox = get_sandbox(settings)
    print(f"Sandbox: {sandbox.name}  (image={settings.sandbox_image}, "
          f"mem={settings.sandbox_memory}, cpus={settings.sandbox_cpus}, pids={settings.sandbox_pids})")
    if sandbox.name != "docker":
        print("\n[WARNING] This is NOT the isolated sandbox. Containment checks are EXPECTED")
        print("          to FAIL here — that is the point. Use Docker for real isolation.\n")

    passed = 0
    for name, code, timeout, check in SCENARIOS:
        try:
            result = sandbox.run(code, timeout_s=timeout)
        except RuntimeError as exc:
            print(f"\n[ABORTED] {exc}")
            return 1
        ok, rationale = check(result)
        passed += ok
        out = " ".join(result.stdout.split())[:80] or "(no stdout)"
        print(f"  [{'PASS' if ok else 'FAIL'}] {name:<22} -> {out}")
        if not ok:
            print(f"         expected: {rationale}")

    print("=" * 64)
    total = len(SCENARIOS)
    print(f"{passed}/{total} contained.")
    if sandbox.name == "docker" and passed == total:
        print("[OK] Containment validated. Phase 3 sandbox is doing its job.")
    elif sandbox.name == "docker":
        print("[CHECK] Some checks failed — see notes above (memory caps can need WSL2 cgroup memory).")
    return 0 if (sandbox.name != "docker" or passed == total) else 1


if __name__ == "__main__":
    raise SystemExit(main())
