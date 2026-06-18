# Phase 3 — Tool Use & Sandbox

**Goal (from the proposal):** "Safe code/test execution feeding the Critic and
Debugger."
**Done when:** "Untrusted code runs in an isolated, resource-capped container;
containment validated with test cases."

Phase 1's runner executed code in a host subprocess with only a timeout — fine for
bootstrapping, **not** isolated. Phase 3 replaces it with a pluggable `Sandbox`
whose default backend is a hardened Docker container that treats learner/model code
as hostile (proposal §4.9).

---

## 1. Decisions

| Decision | Choice |
|---|---|
| Sandbox path | **Build the layer now; validate containment after you restart** (WSL + Docker Desktop installed, reboot pending). |
| Isolation tier | **Hardened Docker** — the proposal's recommended baseline. gVisor/Firecracker need a Linux host and are impractical on Windows / overkill for an MSc; documented as a future Linux-deploy option. |
| Default behaviour | `sandbox="docker"` is the secure default. `subprocess` is an explicit, clearly-unsafe dev escape hatch. **We never silently downgrade isolation** — if Docker is selected but unreachable, you get a clear error, not a quiet host execution. |

## 2. The hardening (what the container enforces)

`DockerSandbox` runs each snippet ephemerally (`--rm`) with:

| Flag | Protects against |
|---|---|
| `--network none` | data exfiltration / calling out |
| `--memory 256m --memory-swap 256m` | memory exhaustion (hard cap, no swap) |
| `--cpus 1.0` | CPU monopolisation |
| `--pids-limit 128` | fork bombs |
| `--read-only` + `--tmpfs /tmp` | tampering with the filesystem (only a small scratch tmpfs is writable) |
| `--cap-drop ALL` + `--security-opt no-new-privileges` | Linux privilege escalation |
| `--user 65534:65534` (nobody) | running as root |
| wall-clock kill + `docker kill` | infinite loops (and the container is force-killed, not left running) |

The program is fed via **stdin** (`python -I -`), so no host path is mounted into
the container (clean on Windows/WSL2). All caps are config-driven
(`LEARNLOOP_SANDBOX_*`).

## 3. What was built

```
src/learnloop/execution/
├── runner.py        # the Phase 1 host runner (unchanged) — now wrapped as a backend
└── sandbox.py       # Sandbox ABC + DockerSandbox + SubprocessSandbox + get_sandbox()
scripts/
└── validate_sandbox.py   # the containment suite (network/fs/memory/pids/timeout)
tests/
└── test_sandbox.py       # factory + subprocess backend (Docker-independent)
```

- The **tutor now runs code through the sandbox** (`self.sandbox.run(...)`), and the
  trace records *which* sandbox executed (the `tool_call` payload gains a `sandbox`
  field), so audits show isolation was used.
- `config.py` gains `sandbox`, `sandbox_image`, `sandbox_timeout_s`,
  `sandbox_memory`, `sandbox_cpus`, `sandbox_pids`.

## 4. Containment validation (the acceptance check)

`scripts/validate_sandbox.py` runs adversarial snippets and asserts each is
*contained*:

| Check | Passes when |
|---|---|
| baseline run | `print(2+2)` → `4` |
| network blocked | an outbound connect is refused |
| filesystem read-only | writing outside `/tmp` fails |
| timeout enforced | an infinite loop hits the wall-clock kill |
| memory cap | an over-limit allocation is killed |
| pid / fork cap | a fork storm hits `--pids-limit` |

Running it against `LEARNLOOP_SANDBOX=subprocess` makes the checks **fail** on
purpose — proving the isolation is what's doing the work.

## 5. Setup & how to run (after you restart)

```powershell
# 1. Restart, then make sure Docker Desktop is running (whale icon steady).
conda activate learnloop
cd "C:\Users\dhara\OneDrive\Desktop\Multi-Agent Coding Studio\Learnloop"
pip install -e .

# 2. Docker-independent unit tests (no daemon needed):
pytest

# 3. Validate containment (first run pulls python:3.12-slim, ~150MB, one-time):
python scripts/validate_sandbox.py        # expect: 6/6 contained

# 4. The tutor now executes in the sandbox automatically:
python scripts/tutor_cli.py               # /task factorial -> the run happens in Docker
```

**Acceptance:** `validate_sandbox.py` reports **6/6 contained** under `docker`, and
the tutor still runs tasks (now inside the container).

> Dev without Docker: set `LEARNLOOP_SANDBOX=subprocess`
> (PowerShell: `$env:LEARNLOOP_SANDBOX="subprocess"`) — but that's the **unsafe**
> host runner; it logs a warning and containment checks will fail.

## 6. Design choices flagged (tell me to change any)

1. **Code via stdin, no program-stdin.** Feeding the program through stdin avoids
   Windows bind-mount issues, but means a task can't also read its own stdin. Our
   tasks don't use `input()`; if one needs it later, we switch that path to a
   mounted file.
2. **Memory cap depends on WSL2 cgroup memory.** Usually on by default in recent
   Docker Desktop; if the `memory cap` check is the only one that fails, that's a
   WSL config knob, not a code bug. `validate_sandbox.py` calls this out.
3. **`python:3.12-slim` base image** (official, ~150MB). Configurable; a smaller or
   pre-baked image is an easy swap.
4. **Secure default.** Defaulting to `docker` means the tutor/eval scripts now need
   Docker running (or the explicit `subprocess` escape hatch). That's deliberate —
   the proposal insists untrusted code is never run unsandboxed.

## 7. Not in this phase (on purpose)

This phase only makes execution *safe*; the **Critic and Debugger** that will *use*
it arrive with the supervisor (Phase 4). gVisor defence-in-depth (Linux), per-task
resource profiles, and output-side guardrails (Phase 6) are later.

---

**Next:** Phase 4 — the supervisor and the six agents: bid-and-arbitrate
orchestration with the one-speaker-per-turn guardrail, every decision logged with
its scores (built on LangGraph).
