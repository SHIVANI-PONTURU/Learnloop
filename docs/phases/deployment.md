# deployment.md

How LearnLoop is containerised and how it runs on AWS. Written after the first
successful deployment on 2026-07-27, so every command here was actually
executed and every number is measured rather than estimated.

Live URL: https://learnloopstudio.com

Contents:

1. What Docker was already doing (the sandbox)
2. Containerising the application itself
3. Why EC2 and not something serverless
4. The AWS architecture
5. Provisioning, step by step
6. The redeploy loop
7. Monitoring: logs, metrics, alarms
8. Cost monitoring and control
9. Operations runbook
10. Failures hit during this deployment, and their root causes
11. Known limitations before running real participants

---

## 1. What Docker was already doing (the sandbox)

Docker has been in this project since Phase 3, but only for one job: running
learner code. Nothing else was containerised. Understanding that job first
matters, because it is the constraint that decided the entire cloud
architecture.

### 1.1 Why a container at all

`SubprocessSandbox` (the Phase 1 runner) executes learner code on the host with
nothing but a timeout. That is fine while bootstrapping and useless the moment
the code is untrusted. The proposal treats learner and model-generated code as
hostile, so Phase 3 introduced `DockerSandbox`, which starts a fresh container
per execution and destroys it immediately afterwards.

The key architectural decision, in `execution/sandbox.py`, is that isolation is
never silently downgraded. If Docker is selected and unreachable, `run()`
raises with an actionable message. It does not quietly fall back to executing
on the host. That property is what makes the containment claim in the
dissertation defensible.

### 1.2 The hardening flags, and what each one stops

Every execution runs `docker run` with this set. They are applied at run time,
not baked into an image, so they apply identically to all four language
runtimes.

| Flag | What it prevents |
|---|---|
| `--rm` | State surviving between runs. Each execution starts from the image, so nothing a previous program wrote can influence the next. |
| `--network none` | All network access. No exfiltration, no downloading a payload, no calling home. This is also why `pip install` inside learner code fails, which is intended. |
| `--memory` + `--memory-swap` (equal) | Memory exhaustion. Setting swap equal to memory means no swap at all, so a runaway allocation is killed rather than dragging the host into thrashing. |
| `--cpus` | One program monopolising the CPU. |
| `--pids-limit` | Fork bombs. A `while True: os.fork()` hits the cap and dies instead of taking the host down. |
| `--read-only` | Writing anywhere in the root filesystem. |
| `--tmpfs /tmp` | Combined with `--read-only`, this gives exactly one writable location, in RAM, size-capped, and destroyed with the container. Only the C runtime mounts it `exec`, because it has to run a binary it just compiled. Python, Java and R get `noexec`. |
| `--cap-drop ALL` | Every Linux capability. No raw sockets, no mount, no ptrace, no changing system time. |
| `--security-opt no-new-privileges` | A setuid binary inside the container escalating back to root. |
| `--user 65534:65534` | Running as root inside the container. 65534 is `nobody`. |

`sandbox_timeout_s` sits outside Docker: the parent process kills the container
by name if `docker run` has not returned in time. That explicit `docker kill` is
necessary because killing the client does not stop the container.

### 1.3 The four language runtimes

`LANGUAGES` in `execution/sandbox.py` holds one recipe per language: which
image, which command, which tmpfs, and overrides for memory and timeout where
the runtime needs them. Java gets 512 MB and 20 seconds because the JVM needs
both; C gets an `exec` tmpfs because it compiles then runs; R and Java get
longer timeouts because startup dominates.

### 1.4 Two ways the program reaches the container

This is a subtlety worth knowing before reading the compose file, because it is
the reason nothing is ever mounted into a sandbox container.

Normally the program text is piped in on the container's stdin. That is clean
and requires no filesystem at all. But it makes interactive code impossible: a
program calling `input()` reads from the same stdin that carried its own source,
so it immediately hits EOF.

The agentic test harness (added 2026-07-26) needs stdin free for test data, so
when `stdin` is supplied the program travels inside the command instead,
base64-encoded:

```
sh -c "echo <base64> | base64 -d > /tmp/main.py && python -I /tmp/main.py"
```

base64 is the security point, not a convenience. Its alphabet is
`[A-Za-z0-9+/=]`, which contains no shell metacharacter, so an arbitrary hostile
program cannot break out of the shell word it is embedded in. No host path is
mounted and no hardening flag changes between the two routes. A test asserts
flag parity between them.

### 1.5 What was NOT containerised before this work

The application. Until now the FastAPI app ran directly under uvicorn on the
host (`python scripts/web.py`) and shelled out to the host's Docker daemon for
sandboxes. The image built by `docker/sandbox.Dockerfile` is a sandbox image
(numpy, pandas, matplotlib, sympy, pytest), not an application image.

---

## 2. Containerising the application itself

### 2.1 The problem this creates

If the app is now inside a container, and the app starts containers, there are
only two ways to arrange that:

Docker-in-Docker runs a second Docker daemon inside the app container. It needs
`--privileged`, which is strictly worse for security than what we chose, it
nests storage drivers (slow, and prone to corruption), and it would need its own
copy of all four sandbox images.

Sibling containers mount the host's Docker socket into the app container. The
app's `docker` CLI then talks to the host daemon, and every sandbox container is
started next to the app container rather than inside it. No second daemon, no
nesting, the images are pulled once on the host, and every hardening flag
behaves exactly as it does on a laptop.

We use siblings. That is the single line in `docker-compose.yml`:

```yaml
volumes:
  - /var/run/docker.sock:/var/run/docker.sock
```

### 2.2 The security consequence, stated plainly

Access to the Docker socket is equivalent to root on the host. Anything that
can talk to that socket can start a container with `--privileged` and the host
root filesystem mounted, and from there own the machine. Mounting it into the
app container means that a remote code execution bug in the FastAPI app becomes
a full host compromise.

This is accepted here for specific reasons, and they should be stated in the
dissertation rather than glossed over:

- The alternative (Docker-in-Docker) requires `--privileged` on the app
  container, which is not better.
- Nothing derived from learner input is ever interpolated into a `docker` argv.
  The program travels on stdin, or base64-encoded, and both `_run_args` and
  `_stdin_argv` build the argument list from code-owned tables. There is no
  string concatenation of user text into a shell command anywhere in that path.
- The host is a single-purpose instance with nothing else on it, no other
  credentials, and an IAM role scoped to Bedrock invocation and CloudWatch
  writes. The blast radius of a compromise is that role, not an AWS account.

A socket proxy that filters the Docker API was considered and rejected: the app
legitimately needs `POST /containers/create`, and any proxy that allows that
call also allows creating a privileged container, so it would add a component
without removing the risk.

### 2.3 The Dockerfile, layer by layer

Three layers, ordered by how often they change. This ordering is what makes
redeploys fast.

Layer 1 installs OS packages: `ca-certificates` and `curl`, plus `docker-ce-cli`
from Docker's own apt repository. Only the CLI, about 15 MB, not the daemon.
This layer changes essentially never.

Layer 2 installs Python dependencies, keyed only on `pyproject.toml`. There is a
trick here worth understanding: `pip install -e ".[web]"` needs a package
directory to exist, but copying `src/` at this point would mean any source
change invalidates the dependency layer. So the Dockerfile creates an empty
`src/learnloop/__init__.py`, installs, and deletes it. The real source arrives
in layer 3 at the same path. The result is that editing a Python file does not
reinstall FastAPI, boto3, langgraph and SQLAlchemy.

Layer 3 copies `src/` and `scripts/`. This is the only layer that rebuilds on a
normal code change.

### 2.4 Two settings in the Dockerfile that are load-bearing

`--proxy-headers --forwarded-allow-ips "*"`. TLS terminates at Caddy, so uvicorn
sees a plain HTTP request arriving from another container. Without these flags
it would build `http://` URLs on an `https://` site and would not know the real
client IP. The wildcard allow-list is safe because the app is published only on
the host's loopback interface; the only thing that can reach it is Caddy.

`--workers 1`. This is not a performance choice and must not be raised. Live
sessions live in `SessionManager._sessions`, groups in `GroupManager._groups`,
and the mutual-model registry is a process-wide singleton
(`shared_coevolution`). A second worker is a second, divergent copy of all
three. Two members of one group could land on different workers and not see each
other's messages, and whichever process saved last would clobber the other's
learner model. The rehydrate layer (`web/rehydrate.py`) repairs a cold miss from
the trace, but it cannot merge two live copies. Scaling out requires shared
state first (Redis or the database), not more workers.

### 2.5 Base compose file plus a production overlay

`docker-compose.yml` is the base: the app alone, published on `127.0.0.1:8000`,
with the socket mount and the data volume. It runs on a laptop, which is how the
image was tested before it ever reached AWS.

`docker-compose.prod.yml` overlays what only works on the server: the Caddy
service, the `awslogs` log driver (which needs an instance role), and the
production environment variables. They combine:

```bash
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build
```

The reason for two files rather than one: neither the `awslogs` driver nor
Caddy's certificate acquisition can work on a laptop, so a single file would be
un-runnable locally and the image could only ever be tested in production.

### 2.6 Where the data lives

`PROJECT_ROOT` in `config.py` resolves two levels up from
`src/learnloop/config.py`, which inside the container is `/app`. So every
runtime path lands under `/app/data`, and compose bind-mounts the host's
`/opt/learnloop/data` there. That directory holds traces, cost ledgers, mutual
models, distilled memory, per-learner prefs and the SQLite database. It is
outside the container, so it survives every redeploy, and it is the one thing
that must be backed up.

---

## 3. Why EC2 and not something serverless

The sandbox decides this. The app must be able to reach a Docker daemon.

AWS Fargate does not expose a Docker socket to tasks, by design. AWS App Runner
is the same. Lambda has no Docker at all. On any of them the studio would boot,
serve the UI, and fail every single code run.

Making the studio work on Fargate would mean writing a third `Sandbox` backend
(per-run Lambda invocation, or CodeBuild) with its own isolation properties to
verify and defend, cold-start latency inside the learner's turn, and a higher
per-run cost. That is a research-relevant change to a load-bearing safety
component, not a deployment detail.

EC2 gives a real Docker daemon, so `execution/sandbox.py` runs unmodified and
the containment argument in the dissertation is the same one that was validated
locally. That is the deciding factor.

Alternatives considered and rejected:

- Lightsail: cheaper and simpler, but weaker CloudWatch integration, and
  practising AWS-native monitoring was an explicit goal here.
- ECS on EC2: the container orchestration is real, but for one container on one
  instance it adds a task definition, a cluster and a service to reason about
  and changes nothing about how the app runs.
- Running uvicorn under systemd with no app container: the same privilege
  reality, slightly simpler, but redeploys are less reproducible and it would
  not exercise the container workflow.

---

## 4. The AWS architecture

```
                          internet
                              |
                              |  443 (and 80 for ACME only)
                              v
                  +-----------------------------+
                  |  EC2 t3.small, us-east-1    |
                  |  Elastic IP 3.216.241.208   |
                  |                             |
   Let's Encrypt  |   +---------------------+   |
   <------------->|   | caddy container     |   |    TLS terminates here
       ACME       |   |  - auto certificate |   |
                  |   |  - reverse proxy    |   |
                  |   +----------+----------+   |
                  |              | app:8000     |
                  |              v              |
                  |   +---------------------+   |
                  |   | app container       |   |
                  |   |  uvicorn, 1 worker  |   |
                  |   |  docker CLI         |   |
                  |   +----+-----------+----+   |
                  |        |           |        |
                  |  /var/run/docker.sock       |
                  |        |           |        |
                  |        v           v        |
                  |  +----------+  /opt/learnloop/data
                  |  | sandbox  |   (traces, ledgers,
                  |  | container|    models, SQLite)
                  |  | per run  |        |        |
                  |  +----------+        |        |
                  +----------------------|-------+
                              |          |
                    stdout    |          | boto3 via
                    (awslogs) |          | instance role
                              v          v
                     CloudWatch Logs    Amazon Bedrock
                     + EMF metrics      (Sonnet 4.6)
```

Components:

- One t3.small (2 vCPU, 2 GiB) running Amazon Linux 2023, with a 30 GiB
  encrypted gp3 root volume and a 2 GiB swap file.
- An Elastic IP, so the address survives stop/start and the URL never changes.
- A security group: 80 and 443 open to the world, 22 restricted to the author's
  current public IP.
- An IAM instance role granting Bedrock invocation and CloudWatch writes, and
  nothing else.
- Two containers under compose: Caddy and the app.
- Sandbox containers started per code run on the host daemon and removed
  immediately.

---

## 5. Provisioning, step by step

All of this is `deploy/provision.sh`, which is idempotent. Re-running it after a
partial failure is the intended recovery path, and it is what happened twice
during this deployment.

### 5.1 Prerequisites

The AWS CLI must be installed and configured with a profile named `learnloop`.
Credentials are typed into `aws configure` directly and never appear in the
repository or in a chat transcript.

```bash
winget install -e --id Amazon.AWSCLI
```

```bash
aws configure --profile learnloop
```

Note that the first deployment used root account credentials. That works, but
root access keys cannot be scoped and cannot be restricted by policy, so a leak
compromises the whole account with no way to limit the damage. Create an IAM
user with only the permissions these scripts need and delete the root key.

### 5.2 SSH key pair

AWS reveals a private key exactly once, at creation. The script writes it to
`deploy/learnloop-key.pem`, which is gitignored.

The permissions step matters more on Windows than it looks. OpenSSH refuses to
use a private key other principals can read, and it aborts rather than warning.
`chmod 600` is a no-op against the real NTFS ACL, so the script also runs:

```bash
icacls <key> /inheritance:r
icacls <key> /grant:r "<user>:(R)"
```

`/inheritance:r` drops inherited grants, of which a OneDrive path has several.

### 5.3 Security group

Three rules:

```
80/tcp   0.0.0.0/0        HTTP: ACME challenge + redirect to HTTPS
443/tcp  0.0.0.0/0        HTTPS: the studio
22/tcp   <your IP>/32     SSH from the author only
```

Port 80 stays open even though the site is HTTPS-only. Let's Encrypt validates
control of a name over plain HTTP, so closing 80 means Caddy can never obtain or
renew a certificate. Caddy serves nothing else on it but a redirect.

The SSH rule is pinned to the public IP the script detects at run time. If your
home IP changes, re-run `provision.sh` to add the new one, or use SSM Session
Manager, whose policy is attached to the role for exactly this case.

### 5.4 IAM role and instance profile

This is where the credentials decision pays off. The instance assumes a role,
the SDK reads short-lived credentials from instance metadata, and they rotate
automatically. No AWS access key ever reaches the server, and revoking access is
deleting a role rather than rotating a key the laptop also depends on.

The policy (`deploy/iam-instance-policy.json`) grants four things:

`bedrock:InvokeModel` and `InvokeModelWithResponseStream` on both
`foundation-model/*` and `inference-profile/*`. Both are needed. The configured
model ids are `global.anthropic.*` cross-region inference profiles, and invoking
one authorises against the profile and the underlying foundation model in
whichever region it routes to. A policy naming only the model produces
AccessDenied at run time, not at deploy time, which is a miserable way to find
out.

Read-only Bedrock list calls, so diagnostics can distinguish "model not enabled"
from "not permitted".

CloudWatch Logs write access, scoped to `log-group:/learnloop/*`.

`cloudwatch:PutMetricData` restricted by a namespace condition to
`LearnLoop/Host`. PutMetricData cannot be scoped by resource ARN, so a namespace
condition is the only way to bound it. Note that the application's own metrics
do not use this API at all (see section 7).

One thing that will waste your time if you try to document a policy inline: IAM
policy JSON is a strict grammar and rejects unknown keys. A `"Comment"` field in
a statement is a `MalformedPolicyDocument` error, not an ignored annotation.

### 5.5 Launching the instance

The AMI is resolved from SSM at run time rather than hardcoded:

```
/aws/service/ami-amazon-linux-latest/al2023-ami-kernel-6.1-x86_64
```

AMI ids are region-specific and are replaced on every patch release, so a
literal goes stale and fails with an error that reads like a permissions
problem.

Two metadata options are set, and the second is the one people miss:

```
--metadata-options "HttpTokens=required,HttpPutResponseHopLimit=2,HttpEndpoint=enabled"
```

`HttpTokens=required` enforces IMDSv2, where a session token must be fetched
before credentials can be read. IMDSv1 is a known SSRF amplifier: any
request-forging bug in the app becomes credential theft.

`HttpPutResponseHopLimit=2` is what makes the instance-role choice work at all
here. The metadata service decrements a TTL on the response, and the default
limit of 1 means only the host itself can read credentials. A process inside a
Docker container is one network hop further away, so with the default the app
container gets a timeout and boto3 reports "unable to locate credentials" on an
instance that visibly has a role attached. Raising it to 2 lets the container
through.

The proof that this worked is in `/health/deep`:

```json
"aws": {"ok": true, "region": "us-east-1", "source": "iam-role"}
```

`"source": "iam-role"` means boto3 resolved credentials from instance metadata.
If it said `"env"`, static keys would be in use.

### 5.6 Cloud-init bootstrap

`deploy/user-data.sh` runs once as root on first boot. Measured duration on
t3.small: 162 seconds.

It installs Docker and enables it at boot, adds `ec2-user` to the `docker`
group, and installs the Compose v2 CLI plugin by hand (Amazon Linux 2023 ships
the engine but not the plugin).

It creates a 2 GiB swap file with `vm.swappiness=10`. This is a safety net, not
headroom. The Java sandbox alone is allowed 512 MiB and the JVM spikes on
startup, so a burst of concurrent runs on a 2 GiB box can invoke the OOM killer,
which would likely kill the app container rather than the sandbox. Swap turns a
hard kill into a brief slowdown. If the swap metric is ever consistently above
zero, move to t3.medium.

It pre-pulls all four sandbox images. This is not optional.
`DockerSandbox._ensure_image()` pulls on first use, inside a learner's turn, and
`gcc:13` is about 1.5 GB. Pulling that while a student waits would blow the run
timeout and look like a broken system.

It installs the CloudWatch agent (section 7.4) and caps Docker's default
json-file logs at 10 MB times 3 files, so a runaway sandbox cannot fill the disk.

### 5.7 Elastic IP and the hostname

Without an Elastic IP the public address changes on every stop/start. The DNS
record would then point at the wrong machine, so the site would go dark until it
was repointed by hand, and every link already given to a participant would break.

A real DNS name is not optional here. ACME will not issue a certificate for a
bare IP address, so without a name there is no free HTTPS at all.

The deployment uses a registered domain, with two A records pointing at the
Elastic IP:

```
learnloopstudio.com      ->  3.216.241.208
www.learnloopstudio.com  ->  3.216.241.208
```

`www` does not serve the app. It issues a permanent redirect to the apex, and
that is a correctness decision rather than a stylistic one: the session cookie
is scoped to the host that set it, so serving both origins would give a learner
who arrived on `www` a different session from the same learner on the apex, and
a group join link shared across the two would land people in different sessions.
Caddy obtains a certificate for both names either way.

The hostname went through three forms on 2026-07-27, which is worth recording
because each failed in an instructive way:

1. `3-216-241-208.sslip.io`, used for the first deployment. sslip.io is a
   stateless public DNS service that answers any query of the form
   `a-b-c-d.sslip.io` with the IP `a.b.c.d`, so it needs no account and no
   record. That makes it the right fallback for a fresh provision, but the URL
   is a bare IP in DNS clothing and reads as untrustworthy to a participant.
2. `learnloop.duckdns.org`, a free dynamic-DNS name, readable but still visibly
   a hobby service, and one more external dependency that can fail
   independently of AWS. It was also blocked in practice: see section 10.6.
3. `learnloopstudio.com`, registered through an external registrar. Note that
   AWS Route 53 could not be used, because domain registration returns
   `AccessDeniedException: Free Tier accounts are not supported for this
   service` on a new account.

`provision.sh` resolves the hostname in priority order:

1. `LEARNLOOP_PUBLIC_HOST` set in the environment, which wins outright.
2. An existing value already in `deploy/stack.env`, which is preserved rather
   than regenerated. Re-running `provision.sh` therefore never silently moves a
   live deployment to a different hostname, which would orphan the certificate
   and break every link already handed out.
3. Failing both, the sslip.io name derived from the IP, so a fresh provision
   always has a working name before anything has been registered.

Changing the hostname on a running deployment is: edit `LEARNLOOP_PUBLIC_HOST`
in `deploy/server.env` and `deploy/stack.env`, then redeploy. Caddy obtains a
certificate for the new name automatically (measured: a few seconds), and the
old URL stops working at that moment.

### 5.8 TLS

Caddy is used rather than nginx for one reason: naming a real hostname in the
site block is the entire TLS configuration. On first boot Caddy registers an
ACME account, solves a challenge, installs the certificate, redirects HTTP to
HTTPS, and renews automatically with no cron job and no certbot.

The certificate for this deployment was issued in about 3 seconds via the
`tls-alpn-01` challenge on port 443. Caddy chose that over `http-01`
automatically.

Certificates and the ACME account key live in the `caddy-data` named volume.
Keeping that volume matters: Let's Encrypt rate-limits duplicate certificates to
5 per week, which is easy to hit while iterating if every deploy re-issues.

Two proxy settings in the Caddyfile are worth calling out. The read and write
timeouts are raised to 300 seconds because a studio turn is several sequential
Bedrock calls plus, on a run, up to four sandbox executions; the default would
cut a slow turn off mid-flight and show a 502 while the turn was still
completing and still being billed. And `X-Forwarded-Proto`/`Host`/`X-Real-IP`
are set explicitly, which is the half of the proxy-header contract that pairs
with uvicorn's `--proxy-headers`.

---

## 6. The redeploy loop

`bash deploy/deploy.sh`. Measured: 13 seconds for a no-op redeploy including the
health checks. A source change adds the layer-3 rebuild, roughly 20 to 40
seconds more.

### 6.1 What it does

Preflight: confirms the instance is running and that the bootstrap finished
(`docker compose version` responds). If this step fails with "Bootstrap has
not finished", do not assume the instance is broken before checking whether
SSH itself is reachable: on a network that blocks outbound port 22, this is
exactly the message you get even though the instance and the bootstrap are
both fine (hit for real on 2026-08-03, section 10.8). Try
`bash deploy/ssm-deploy.sh` before digging further; it deploys over AWS SSM
instead of SSH and needs no open port.

Provenance: records the git SHA and the number of uncommitted files, and prints
both. The working tree is deployed as-is including uncommitted changes, which is
deliberate for a research artefact being iterated on daily, but it means the
deployed state is only reproducible if you also commit. The printed SHA is what
ties a trace back to a version.

Sync: tars the source over SSH into `/opt/learnloop`. `--exclude data` is
load-bearing; without it the laptop's copy would overwrite collected session
data on the server. `.env` and the key are excluded too.

Then it copies `deploy/server.env` to `/opt/learnloop/.env`. Compose reads that
file for two different purposes: variable substitution inside the yml (the
`LEARNLOOP_PUBLIC_HOST` used by the Caddy service) and `env_file` injection into
the app container.

Build and restart: `docker compose up -d --build --remove-orphans`. There is
deliberately no `down` first. Compose recreates only containers whose definition
or image changed, so Caddy usually keeps running and the site stays up through
an app-only deploy, and its certificate volume is never at risk. Then
`docker image prune -f`, because each build leaves a dangling image of about
700 MB and on a 30 GiB volume that is a disk-full outage within a few weeks of
daily deploys.

Verify: waits for `/health` on the loopback, then requests `/health/deep`
through the public URL.

### 6.2 Why sync-then-build rather than a remote Docker context

A remote Docker context (`docker --context X compose up`) evaluates the compose
file locally and hands paths to the remote daemon. The relative bind mount
`./data:/app/data` would be resolved against the Windows path of the compose
file and sent to a Linux daemon, which would silently create an empty volume
instead of using the real data directory. Copying the tree first makes every
path resolve on the machine where it is used. It also leaves the server holding
a complete, inspectable copy of exactly what is running.

### 6.3 Changing configuration without redeploying code

Most tunables are environment variables. Edit `deploy/server.env` and run
`deploy.sh`; the sync and restart happen, the image is reused from cache. This
is how to flip an ablation toggle (`mutual_modelling`, `bid_mode`,
`silence_rescue`, `planner_approval_gate`) on the deployed instance.

### 6.4 Redeploy history

Deploys are frequent enough on this project that they are worth a short,
factual log rather than trusting memory.

2026-07-28: an SSM-based deploy (see 10.7) extracted its tarball as root,
which restored the archive's numeric owner instead of mapping it to
`ec2-user`. The next SSH-based `deploy.sh` run then failed on a wall of
`Cannot open: File exists`, because `ec2-user` no longer owned its own source
tree. Fixed with `--no-same-owner` on the receiving `tar` in both scripts;
recovered with `chown -R ec2-user:ec2-user` on `/opt/learnloop/src` and
`/opt/learnloop/scripts` (never `data/`, which the container itself owns).

2026-07-30: four redeploys via `deploy.sh`, shipping engine and configuration
changes made that day.

2026-08-03: `deploy.sh` failed from the author's network with `ssh: connect to
host 3.216.241.208 port 22: Connection timed out`, even though the instance
was confirmed running and reachable over SSM (10.8). Completed instead with
`bash deploy/ssm-deploy.sh`.

---

## 7. Monitoring: logs, metrics, alarms

Three layers, answering three different questions. Is the box alive and does it
have room? Is the studio behaving? What is it costing?

### 7.1 Logs

Both containers use the `awslogs` Docker log driver, so container stdout goes
straight to CloudWatch Logs with no agent in the path. Log groups:

```
/learnloop/app      application stdout: uvicorn, Python logging, EMF records
/learnloop/caddy    JSON access log: every HTTP request
```

Retention is set to 30 days. Log groups default to never expiring, and these
carry every learner message the agents saw, so a retention policy here is both a
cost control and a data-minimisation measure for a study with human
participants.

### 7.2 Metrics via Embedded Metric Format, and why not PutMetricData

`src/learnloop/monitoring.py` emits CloudWatch Embedded Metric Format records:
JSON lines on stdout carrying an `_aws` block that CloudWatch Logs recognises
and converts into metrics at ingestion.

The alternative, `boto3.put_metric_data`, was rejected for two reasons. It costs
money per call ($0.30 per 1000 requests). More importantly it is a network call
on the turn path: a slow or throttled CloudWatch endpoint would add latency to a
learner's turn, and a failure would need error handling in code that has nothing
to do with tutoring. EMF has neither problem. The process does a buffered
`print`, the log driver was already shipping stdout, and the worst failure mode
is that a line is just a log line.

Two design rules in that module are worth keeping:

Dimensions are kept to `Env` and `Engine` only. In CloudWatch every distinct
combination of dimension values is a separate custom metric with its own charge,
so a dimension with unbounded values (a session id, a learner id) would turn one
metric into thousands. High-cardinality detail (session id, turn number, model,
purpose) rides along as ordinary log fields, which are fully queryable in Logs
Insights and cost nothing extra.

Metrics are off by default (`metrics_enabled: false`). Every laptop run and the
whole test suite passes through these call sites, and none of them should print
metric noise. Nothing about the engine's behaviour depends on monitoring being
on, and a test asserts the disabled emitter writes nothing.

### 7.3 The metric catalogue

Thirteen application metrics, all confirmed present in CloudWatch after the
first live turn.

Cost and usage, emitted from `CostTracker.record_call`, which is the single
choke point every billable call already passes through, so a new call site
cannot forget to report itself:

```
LLMCostUSD          USD for one call, priced from the code-owned table
LLMInputTokens      real usage from the provider response
LLMOutputTokens
LLMCalls
```

Studio behaviour, emitted from the arbitration node with the same decision
object and latency dict that go into the trace event, so a metric can never
disagree with the log it summarises:

```
Turns
TurnSpoken          1 when an agent spoke
TurnSilent          1 when the studio deliberately said nothing
TurnLatencyMs       total system thinking time, the learner's wait
BidCandidates       how many agents were scored
BidRetries          bid JSON that would not parse and had to be retried
GuardrailBlocks     an input or output rail fired
```

`TurnSilent` is an explicit counter rather than an inferred absence, because
deliberate silence is a first-class outcome of this system and you cannot graph
an absence.

Execution:

```
SandboxRuns
SandboxFailures     the learner's program exited non-zero. NORMAL.
SandboxTimeouts
SandboxDurationMs
SandboxErrors       the sandbox could not START. An outage.
```

The split between `SandboxFailures` and `SandboxErrors` is deliberate and is
what makes an alarm possible. In a tutoring system for beginners, code that
crashes is the expected case and alarming on it would be meaningless. Docker
being unreachable is an outage. They are different metrics.

`BidRetries` is the headline reliability number if you trial a cheaper or
open-weight bid model, since the bid drafts are the agent messages (see
`model-choice.md`).

### 7.4 Host metrics

EC2 publishes CPU, network and disk I/O for free but not memory or disk space,
because those need an in-guest reader. The CloudWatch agent is installed by
cloud-init and publishes to `LearnLoop/Host`:

```
mem_used_percent
mem_available
swap_used_percent
disk_used_percent
```

On a 2 GiB box running JVM sandboxes, memory is the number that actually
predicts failure, and swap usage is the early warning that t3.small has been
outgrown.

### 7.5 Alarms

Six, all delivered to the `learnloop-alarms` SNS topic.

| Alarm | Condition | Why |
|---|---|---|
| `instance-unhealthy` | EC2 status check fails 2 minutes | The instance itself is broken, not the app |
| `memory-high` | memory > 85% for 10 min | The failure mode a 2 GiB box actually has |
| `disk-high` | root volume > 80% for 10 min | Accumulated Docker layers from repeated deploys |
| `llm-spend-spike` | > $2 of Bedrock in one hour | Fast detection of a stuck session or a loop |
| `sandbox-broken` | any `SandboxErrors` in 5 min | Docker daemon, socket permissions or disk |
| `turn-latency-high` | p90 turn latency > 45s for 15 min | A slow turn is invisible in HTTP status codes |

`turn-latency-high` uses p90 rather than average on purpose: one 40-second turn
matters to the learner who waited even when the mean looks fine.

A freshly created alarm sits in INSUFFICIENT_DATA until its evaluation window
fills. That is expected, not a failure.

### 7.6 Dashboard

One dashboard, `learnloop`:

https://us-east-1.console.aws.amazon.com/cloudwatch/home?region=us-east-1#dashboards:name=learnloop

Spend, tokens and speak-vs-silence across the top; latency percentiles, the
sandbox breakdown, and bid reliability in the middle; host CPU/memory/swap and a
live error log at the bottom.

### 7.7 Querying the logs directly

`deploy/logs.sh` wraps both live tailing and canned Logs Insights queries:

```bash
bash deploy/logs.sh app        # live tail of the application container
bash deploy/logs.sh caddy      # live tail of the proxy, where TLS problems appear
bash deploy/logs.sh cost       # spend grouped by purpose and model, last 24h
bash deploy/logs.sh turns      # recent turns: winner, reason, latency
bash deploy/logs.sh errors     # tracebacks in the last hour
```

Because EMF records are ordinary JSON log lines, their fields are queryable
directly. The metric view is for graphs and alarms; the query view answers
"which calls, on what, at what turn". Real output from this deployment:

```
batched_bid |  claude-sonnet-4-6 |  0.02293 |  4212 |  686 |  2
```

---

## 8. Cost monitoring and control

### 8.1 What this costs

| Item | Running | Stopped |
|---|---|---|
| t3.small, us-east-1 | ~$15.20/month | $0 |
| 30 GiB gp3 root volume | ~$2.40/month | ~$2.40/month |
| Elastic IP | $0 while attached to a running instance | ~$3.60/month |
| CloudWatch logs, metrics, alarms | ~$1 to $3/month at pilot volume | minimal |
| Bedrock | measured: about $0.011 per studio turn on Sonnet 4.6 | $0 |

Roughly $19 to $21 a month running continuously, or about $6 a month if the
instance is stopped between test sessions. Note the Elastic IP inverts: AWS
charges for an address that is allocated but not attached to a running instance,
so stopping the box starts a small charge on the IP. That is the price of
keeping the URL and the certificate stable, and it is worth paying while
iterating.

The Bedrock figure is measured from the live deployment: two turns of a real
session cost $0.022926 total, at 4212 input and 686 output tokens.

### 8.2 Two independent layers of cost monitoring

Both are wanted, because they fail differently.

The application ledger (`costs.py` plus the `LLMCostUSD` metric) is immediate,
per-call and per-session, but it only knows about tokens. It cannot see an idle
volume or a forgotten Elastic IP.

AWS Budgets watches what AWS actually bills, which is authoritative but lags by
hours.

Configured here: a $40/month budget with email alerts at 50%, 80% and 100% of
actual spend, plus one at 100% of the forecast. The forecast alert is the
important one. Actual alerts tell you money is already spent; the forecast warns
while there is still time to stop the instance.

Cost anomaly detection is subscribed at a $5 daily impact threshold. It learns
the normal daily shape and flags departures from it, catching the failure a
fixed threshold misses: spend that is still within budget but has tripled
overnight.

Note that AWS now auto-creates a `Default-Services-Monitor` on new accounts, and
an account may only have one DIMENSIONAL/SERVICE monitor, so `monitoring.sh`
reuses the existing one rather than failing to create a second.

### 8.3 Cost allocation tags

Every resource is tagged `Project=LearnLoop` and `CostCentre=dissertation`.
These do nothing until activated in the console under Cost Explorer, Cost
allocation tags, and AWS cannot backfill, so activate them now if you want a
per-project breakdown later.

### 8.4 The cheapest control

`bash deploy/stop.sh` when you are not testing. It stops the containers cleanly
first, so SQLite is not interrupted mid-write, then stops the instance. Data,
address, URL and certificate all survive. `bash deploy/start.sh` brings it back.

---

## 9. Operations runbook

```bash
bash deploy/provision.sh    # once: create all AWS resources (idempotent)
bash deploy/deploy.sh       # often: ship the working tree and restart
bash deploy/ssm-deploy.sh   # same, over SSM instead of SSH (port 22 blocked)
bash deploy/monitoring.sh   # after first deploy: dashboard, alarms, budgets
bash deploy/logs.sh [what]  # app | caddy | cost | turns | errors
bash deploy/backup.sh       # pull research data down to backups/
bash deploy/stop.sh         # stop compute billing, keep everything else
bash deploy/start.sh        # bring it back on the same URL
bash deploy/teardown.sh     # delete everything (destructive, asks twice)
```

`monitoring.sh` needs an alert address:

```bash
LEARNLOOP_ALERT_EMAIL=you@example.com bash deploy/monitoring.sh
```

### 9.1 Backups

Run `backup.sh` after every participant session. Everything the study depends on
is in `/opt/learnloop/data`, none of it is in git, and the EBS volume is deleted
when the instance is terminated (`DeleteOnTermination=true`), so this is the only
copy that survives teardown. It is a plain tar over SSH and is safe to run while
the studio is live: a session written mid-copy appears truncated in that
snapshot and complete in the next one.

### 9.2 Shell access

```bash
ssh -i deploy/learnloop-key.pem ec2-user@3.216.241.208
```

If your home IP has changed, either re-run `provision.sh` to authorise the new
one, or use SSM Session Manager, which needs no open port and whose policy is
already attached to the instance role.

### 9.3 Files in the deployment

```
Dockerfile                    application image
.dockerignore                 keeps the build context small
docker-compose.yml            base stack (runnable on a laptop)
docker-compose.prod.yml       server overlay: Caddy + awslogs
deploy/Caddyfile              TLS and reverse proxy
deploy/iam-instance-policy.json   the instance role's permissions
deploy/user-data.sh           cloud-init first-boot bootstrap
deploy/provision.sh           create AWS resources
deploy/deploy.sh              the redeploy loop
deploy/ssm-deploy.sh          the redeploy loop over SSM, when port 22 is blocked
deploy/monitoring.sh          dashboard, alarms, budgets
deploy/logs.sh                tail and query
deploy/backup.sh              pull research data
deploy/stop.sh, start.sh      cost control
deploy/teardown.sh            delete everything
deploy/stack.env              generated: resource ids (gitignored)
deploy/server.env             server config, no AWS keys (gitignored)
deploy/learnloop-key.pem      SSH private key (gitignored)
src/learnloop/monitoring.py   EMF metrics emitter
```

---

## 10. Failures hit during this deployment, and their root causes

These all happened. They are recorded because every one of them produced an
error message that pointed somewhere other than the actual cause.

### 10.1 IAM rejected the policy document

`MalformedPolicyDocument`. The policy file had `"Comment"` fields explaining
each statement. IAM policy JSON is a strict grammar and rejects unknown keys
rather than ignoring them. Explanations moved to this document.

### 10.2 file:// arguments "not found" for files that exist

```
Unable to load paramfile file:///c/Users/.../iam-instance-policy.json:
[Errno 2] No such file or directory
```

The AWS CLI on Windows is a native binary and cannot resolve Git Bash's MSYS
path form. `/c/Users/...` is not a path Windows knows. Fixed with a `winpath()`
helper using `cygpath -m`, which produces `C:/Users/...`, understood by both.

### 10.3 The SSM AMI lookup returned a path inside Git

```
InvalidParameters: ["C:/Program Files/Git/aws/service/ami-amazon-linux-latest/..."]
```

Git Bash's MSYS layer rewrites any argument that looks like a Unix absolute path
into a Windows path before handing it to a native binary. The SSM parameter name
`/aws/service/...` was mangled into a filesystem path. The same bug would have
silently broken every CloudWatch log group argument (`/learnloop/app`).

The fix is `MSYS2_ARG_CONV_EXCL`. Two follow-on lessons: setting it to `*` is
wrong, because it also disables conversion for `git.exe`, which then cannot read
`-C /c/Users/...` and exits 128; under `set -o pipefail` that killed the deploy
script silently mid-run. And the prefix list must not have trailing slashes, or
`/learnloop` (a log-group prefix argument) fails while `/learnloop/app` works.
Final value: `MSYS2_ARG_CONV_EXCL='/aws;/learnloop'`.

### 10.4 ssh rejected its own options

```
command-line: line 0: Bad configuration option: strictmodes
```

`StrictModes` is an sshd (server) option. I had passed it to the ssh client
hoping to sidestep Windows key-permission checks. Removed, and the real fix
applied instead: lock the key's NTFS ACL with `icacls` (section 5.2).

### 10.5 The public health check failed on a working deployment

```
curl: (35) schannel: next InitializeSecurityContext failed: SEC_E_INTERNAL_ERROR
```

Windows ships a curl built against schannel, the OS TLS stack, rather than
OpenSSL, and it failed this handshake even though the certificate was valid,
Caddy's logs showed a clean issuance, and both PowerShell and a browser reached
the site fine. `deploy.sh` now runs the public check from the instance instead.
That is not a workaround so much as a better test: the request still leaves the
host, resolves the public hostname, comes back in through Caddy on 443 and is
proxied to the app, and it no longer depends on the developer machine's TLS
stack.

---

### 10.6 The whole site failed on the university network

Two separate failures on the University of Exeter wifi, on a personal laptop.

The browser refused the site with `NET::ERR_CERT_AUTHORITY_INVALID`, naming
Fortinet. Probing the certificate from that network showed why:

```
subject: CN=learnloop.duckdns.org
issuer : O=Fortinet, CN=F6KF51T019900006, OU=Certificate Authority
```

That is not the real certificate. The campus FortiGate intercepts TLS, forges a
certificate for the requested name, and signs it with its own CA. Managed
university machines trust that CA, so it is invisible on them; a personal device
does not, so the browser correctly refuses. The server was never at fault: the
genuine Let's Encrypt certificate verified cleanly from the instance itself.

FortiGuard categorises destinations, and dynamic-DNS providers are a category
routinely subjected to full inspection because malware uses them for
command-and-control. That is the most likely reason this site was intercepted
while ordinary sites were not, and it applies to both `duckdns.org` and
`sslip.io`. It is a substantive argument for a normal registered domain when
participants will be on campus.

Separately, outbound port 22 is blocked, so every SSH-based script (`deploy.sh`,
`backup.sh`, `stop.sh`, `start.sh`, log tailing) times out on campus. The
workaround is `deploy/ssm-deploy.sh`, which reaches the instance through AWS
Systems Manager Run Command over 443 instead. It needs no open port and no SSH
key, because the instance role already carries `AmazonSSMManagedInstanceCore`
and the SSM agent ships with Amazon Linux 2023. Confirm the instance is
reachable that way with:

```bash
aws ssm describe-instance-information --profile learnloop --region us-east-1
```

`PingStatus: Online` means Run Command will work. `ssm-deploy.sh` ships the
same tree `deploy.sh` does (`Dockerfile`, both compose files,
`pyproject.toml`, `README.md`, `src/`, `scripts/`), then rebuilds the image
and restarts the stack exactly as `deploy.sh` does: it is a full substitute,
code changes included, not a configuration-only push. Run Command caps a
single invocation's parameters at roughly 100 KB, and the deployable tree is
about 210 KB once base64-encoded, so the script splits the payload into
chunks and uploads them one Run Command call at a time, appended server-side
and reassembled before extraction. The trade-off is several round trips
instead of one, so prefer `deploy.sh` whenever port 22 is reachable.

One trap when writing Run Command payloads: `commands` is an ARRAY OF LINES.
Flattening a multi-line script into a single escaped string silently joins the
lines together, producing errors like `set: pipefailncd: invalid option name`.
Build the parameter document as real JSON rather than by shell-escaping a
heredoc.

### 10.7 Tar ownership broke the next SSH deploy (2026-07-28)

An SSM-based deploy extracts its tarball as root. GNU tar running as root
restores the archive's NUMERIC owner rather than mapping it to the local
account, and the tarball is built on Windows, where the effective uid is
197609. That uid does not exist on the instance, so after the SSM deploy
`ec2-user` no longer owned its own source tree, and the next SSH-based
`deploy.sh` run died on a wall of `Cannot open: File exists` trying to
overwrite files it could no longer write.

Fixed with `--no-same-owner` on the receiving `tar` in both `deploy.sh` and
`ssm-deploy.sh` (already the default for a non-root extract, so this only
mattered for the SSM path, which runs as root). Recovery on an already-broken
tree: `sudo chown -R ec2-user:ec2-user /opt/learnloop/src
/opt/learnloop/scripts` (never `data/`, which the container owns because it
is the one that writes there).

### 10.8 SSH timed out from a normal network, and the preflight message pointed the wrong way (2026-08-03)

`bash deploy/deploy.sh` failed with `ssh: connect to host 3.216.241.208 port
22: Connection timed out`. This was not the university network from 10.6; it
was the author's ordinary network, with no obvious reason to expect SSH to be
blocked. The EC2 API said the instance was fine: `State=running`, the public
IP unchanged, and `aws ssm describe-instance-information --profile learnloop
--region us-east-1` reported `PingStatus: Online`, so only port 22 was
unreachable from that network, not the instance itself.

`deploy.sh`'s own preflight failure message, "Bootstrap has not finished", is
misleading in exactly this case: it reads as though the instance never
finished booting, when the real cause was a blocked port. If you hit that
message, check the instance state and the SSM ping status before assuming the
box is broken (the commands are in 10.6), and try `ssm-deploy.sh` before
digging further.

Completed with `bash deploy/ssm-deploy.sh`: it packed 404295 bytes into 12
chunks, uploaded them over SSM Run Command on 443, rebuilt the app image and
restarted the stack. Verified afterwards from the laptop over the public URL
(section 12.1).

## 11. Known limitations before running real participants

Ordered by how much they matter.

No outbound email works. Without `LEARNLOOP_RESEND_API_KEY` the app selects the
console mailer (`web/mail.py::get_mailer`), which prints messages to the
container log instead of sending them. This is not limited to verification: the
same mailer instance serves group invitations and password resets, so an emailed
invite never reaches a teammate's inbox either, and since iteration 12 made
invites automatic on project creation that is the more visible half of the
problem. Registration succeeds and signs the user in regardless, and groups can
still be joined with the six-character join code, so neither blocks a pilot, but
set the Resend key before recruiting properly. Verified in the source on
2026-08-03: `web/app.py` builds one `_mailer` at import for verification and
calls `get_mailer(_settings)` again on the invite path, both resolving to the
console fallback when the key is unset.

Registration is open to anyone who finds the URL. The site is public, and
Certificate Transparency publishes every issued certificate, so scanners find a
new hostname within minutes of it going live; unknown clients were hitting this
one within the hour. `LEARNLOOP_MAX_SESSION_LLM_CALLS` caps spend per session
but nothing caps the number of sessions, so an open registration form in front
of a paid model is the largest uncontrolled cost risk here. Before leaving this
running unattended, consider an invite code, HTTP basic auth in the Caddyfile,
or narrowing the security group to known IPs during participant sessions.

The domain is registered for one year only. `https://learnloopstudio.com` is a
real registered `.com` with a Let's Encrypt certificate, which resolves the
presentation problem the two earlier free hostnames had. The remaining exposure
is renewal: if it lapses, the URL dies and the name becomes available to anyone.
Check the registrar's auto-renew setting is on, and note the expiry date
somewhere the dissertation timeline will actually surface it.

Root credentials. The first deployment used root account access keys. Root keys
cannot be scoped or restricted by policy. Create an IAM user, re-run
`aws configure --profile learnloop` against it, and delete the root key.

One instance, no redundancy. If it dies, the studio is down until it restarts.
Acceptable for a dissertation pilot, and the alarm will tell you.

Single worker, so no horizontal scaling. See section 2.4. This is a correctness
constraint, not a tuning choice, and it caps concurrency at whatever one uvicorn
worker can serve. For a pilot of 2 to 10 users that is ample; the sandbox and
Bedrock latency dominate long before the worker does.

The deployed database is SQLite, not the configured PostgreSQL. `database_url`
defaults to a `postgresql+psycopg://` URL, but neither compose file defines a
database service, so Postgres has never actually been reachable on this
instance; `db_sqlite_fallback` (on by default) lets the app fall back silently
to SQLite at `data/learnloop.db`, logging a warning rather than refusing to
start. Confirmed on `/health/deep`: `database` reports ok at
`sqlite:////app/data/learnloop.db` (2026-08-03, section 12.1). The file lives
under `/opt/learnloop/data` like everything else, so `backup.sh` already
captures it, but it means scaling past one worker needs a real Postgres
instance first (RDS, or a containerised one with its own volume), not just
relaxing the `--workers 1` constraint above: SQLite does not support
concurrent writers safely either.

In-memory sessions still never expire, and a pending HITL approval still dies
with the process (the LangGraph checkpointer is in-memory). Both were already
true locally and are unchanged by this deployment; the rehydrate layer covers
the session case on restart.

Docker socket access is root-equivalent on the host. Discussed in section 2.2.

Log retention is 30 days and the logs contain learner messages. Confirm this is
consistent with whatever the ethics approval says about data handling and
retention, and note that CloudWatch is a second location for participant data
alongside the trace files.

Bedrock model invocation logging is deliberately NOT enabled. AWS can log every
prompt and completion to CloudWatch or S3, which is the most complete form of
model monitoring available. It is left off because it would create a third copy
of participant text, in full, including anything a learner typed. If you want it
for the dissertation, enable it into an encrypted S3 bucket with a short
lifecycle policy and say so in the ethics documentation.

---

## 12. Deployment record

First successful deployment, 2026-07-27.

```
account            047597258562 (us-east-1)
instance           i-0771a251f39be25a5, t3.small, 30 GiB gp3 encrypted
elastic IP         3.216.241.208
hostname           learnloopstudio.com
security group     sg-06ca09e0ab05c3814
role               learnloop-instance-role
deployed commit    abfecbb (81 uncommitted files)
```

Verified end to end on the live URL:

- TLS certificate issued by Let's Encrypt, `ssl_verify_result 0`.
- Credentials resolved from the instance role, `"source": "iam-role"`.
- Account registered over HTTPS with a Secure session cookie.
- Buggy code executed in a sibling sandbox container, producing a real
  `ZeroDivisionError`.
- Eligibility triggered the Debugger, arbitration scored it 0.9 and selected it,
  turn latency 5489 ms.
- The Debugger answered Socratically, grounded in the actual interpreter output,
  without giving the fix.
- Trace written to the persistent volume: 17 events across the expected types.
- Cost ledger written, $0.022926 for the session.
- 13 application metrics and 4 host metrics present in CloudWatch.
- 6 alarms, 1 dashboard, 1 budget, 1 anomaly subscription created.
- Redeploy completed in 13 seconds with traces and database intact.

Offline test suite at time of deployment: 182 passing (175 before this work,
plus 7 covering the metrics emitter).

### 12.1 Verified again, 2026-08-03

The SSH deploy path was blocked from the author's network (10.8); the release
was shipped over SSM instead and checked end to end from the laptop, over the
public URL:

```json
GET https://learnloopstudio.com/health
{"ok": true, "version": "0.4", "env": "ec2", "engine": "studio"}
```

`GET /health/deep` reported overall `ok`, with `database` ok at
`sqlite:////app/data/learnloop.db`, `sandbox` ok on the docker backend in
0.4s, and `aws` ok in `us-east-1` with `source: "iam-role"`. The database line
is the SQLite fallback described in section 11, not the configured
PostgreSQL, worth knowing before reading that line as "the database is
production-ready".

Offline test suite: 442 passing, run the same day with pytest on Python 3.12
in the `learnloop` conda environment.
