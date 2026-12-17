#!/usr/bin/env bash
# Ship the current working tree to the EC2 instance and restart the stack.
#
#   bash deploy/deploy.sh
#
# This is the loop you run repeatedly while iterating. It takes roughly 40-90
# seconds: a few seconds to sync source, and the rest rebuilding the app image
# layer. Dependencies are a separate, cached layer (see the Dockerfile), so a
# code-only change never reinstalls FastAPI or boto3.
#
# Why sync-then-build-on-the-server rather than a remote Docker context:
# a remote context evaluates the compose file locally but hands paths to the
# remote daemon, so the relative bind mount ./data:/app/data would be sent as a
# Windows path that means nothing on Linux, and the data volume would silently
# be created empty. Copying the tree first makes every path resolve where it is
# actually used. It also means the server holds a complete, inspectable copy of
# what is running.
#
# The working tree is shipped as-is, including uncommitted changes. That is
# deliberate for a research artefact being iterated on daily, but it means the
# deployed state is only reproducible if you also commit. The script prints the
# git SHA and dirty-state it deployed from, so the trace can be tied back.
set -euo pipefail
# Git Bash (MSYS2) rewrites any argument that looks like a Unix absolute path
# into a Windows path before handing it to a NATIVE Windows binary. That breaks
# two kinds of AWS argument: an SSM parameter name like /aws/service/... arrives
# at aws.exe as C:/Program Files/Git/aws/service/..., and a CloudWatch log group
# like /learnloop/app is mangled the same way. Both fail with an error that
# blames the value rather than the shell.
#
# The exclusion is deliberately a PREFIX LIST and not '*'. A blanket '*' also
# disables conversion for git.exe, which then cannot read `-C /c/Users/...` and
# exits 128 -- and under `set -o pipefail` that kills this script with no
# message. Naming only the two prefixes that need protecting leaves every other
# native binary working normally. file:// arguments are unaffected either way,
# because winpath() has already put them in C:/ form.
export MSYS2_ARG_CONV_EXCL='/aws;/learnloop'

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$HERE/.." && pwd)"

[ -f "$HERE/stack.env" ] || { echo "deploy/stack.env not found. Run: bash deploy/provision.sh"; exit 1; }
# shellcheck disable=SC1091
source "$HERE/stack.env"
# shellcheck disable=SC1091
source "$HERE/lib.sh"     # refresh_dashboard, shared with ssm-deploy.sh

say() { printf '\n\033[1m==> %s\033[0m\n' "$*"; }
SSH=(ssh -i "$SSH_KEY" -o StrictHostKeyChecking=accept-new
     -o ServerAliveInterval=30 "ec2-user@${PUBLIC_IP}")

# --- 1. the server's own .env -------------------------------------------
# Kept separate from the laptop's .env for one reason: the laptop authenticates
# to Bedrock with static access keys, and the server must NOT. It uses the IAM
# instance role, so this file contains no AWS credentials at all.
if [ ! -f "$HERE/server.env" ]; then
  say "First deploy: writing deploy/server.env"
  cat > "$HERE/server.env" <<EOF
# Server configuration. NOT committed (deploy/*.env is gitignored).
# No AWS_ACCESS_KEY_ID here on purpose: the EC2 instance role supplies
# short-lived credentials via instance metadata, and the SDK finds them itself.
AWS_REGION=${AWS_REGION}
LEARNLOOP_PUBLIC_HOST=${LEARNLOOP_PUBLIC_HOST}

# Let's Encrypt uses this only to warn you about expiry. Required by Caddy.
LEARNLOOP_ACME_EMAIL=CHANGE_ME@example.com

# Study validity: both conditions must speak with the same model, because the
# winning bid's draft IS the agent message (see model-choice.md).
LEARNLOOP_MODEL=global.anthropic.claude-sonnet-4-6
LEARNLOOP_BID_MODEL=global.anthropic.claude-sonnet-4-6

# Hard ceiling on LLM calls per session. Lower on a public URL than on a laptop:
# this one is reachable by anyone who has the link.
LEARNLOOP_MAX_SESSION_LLM_CALLS=200

# Verification emails are printed to the container log unless a Resend key is
# set. On a public deployment that means nobody can verify an account from a
# real inbox, so set this before running participants.
# LEARNLOOP_RESEND_API_KEY=re_...
# LEARNLOOP_MAIL_FROM=LearnLoop <onboarding@resend.dev>
EOF
  echo "Edit deploy/server.env (at minimum LEARNLOOP_ACME_EMAIL), then re-run."
  exit 1
fi

if grep -q "CHANGE_ME" "$HERE/server.env"; then
  echo "deploy/server.env still contains CHANGE_ME. Set LEARNLOOP_ACME_EMAIL first."
  echo "Caddy will refuse to request a certificate without a contact address."
  exit 1
fi

# --- 2. preflight --------------------------------------------------------
say "Checking the instance is reachable"
STATE="$(aws --region "$AWS_REGION" --profile "$AWS_PROFILE" --output text \
  ec2 describe-instances --instance-ids "$INSTANCE_ID" \
  --query 'Reservations[0].Instances[0].State.Name')"
if [ "$STATE" != "running" ]; then
  echo "Instance is '$STATE'. Start it with:  bash deploy/start.sh"
  exit 1
fi
"${SSH[@]}" 'docker compose version >/dev/null' \
  || { echo "Bootstrap has not finished. Watch: ssh -i $SSH_KEY ec2-user@$PUBLIC_IP 'tail -f /var/log/cloud-init-output.log'"; exit 1; }

# Provenance only: which commit, and how far the working tree has drifted from
# it. Never allowed to fail the deploy, hence the `|| true` on the pipeline as
# well as the redirects. Under `set -o pipefail` a failing git in the middle of
# a pipe takes the whole script down silently, which is exactly what happened
# the first time this ran.
GIT_SHA="$( { git -C "$ROOT" rev-parse --short HEAD; } 2>/dev/null || echo unknown)"
GIT_DIRTY="$( { git -C "$ROOT" status --porcelain 2>/dev/null || true; } | wc -l | tr -d ' ')"
echo "deploying ${GIT_SHA} (${GIT_DIRTY} uncommitted files)"

# --- 3. sync the source tree --------------------------------------------
# tar over ssh rather than rsync: Git Bash on Windows ships tar but not rsync.
# --exclude data/ IS LOAD-BEARING. That directory holds the server's traces,
# cost ledgers and mutual models; copying the laptop's copy over it would
# destroy collected session data.
#
# --no-same-owner on the RECEIVING tar is load-bearing too. It is already the
# default for a non-root extract, so this is belt-and-braces for the SSH path,
# but it documents the rule that broke a deploy on 2026-07-28: the SSM path
# (ssm-deploy.sh) extracts as root, and GNU tar as root restores the archive's
# NUMERIC owner. Built on Windows, that uid is 197609, which does not exist on
# the instance, so afterwards ec2-user could not overwrite its own source tree
# and this script died on a wall of "Cannot open: File exists".
say "Syncing source to /opt/learnloop"
tar czf - -C "$ROOT" \
  --exclude='.git' \
  --exclude='data' \
  --exclude='__pycache__' \
  --exclude='*.pyc' \
  --exclude='.pytest_cache' \
  --exclude='deploy/*.pem' \
  --exclude='deploy/stack.env' \
  --exclude='.env' \
  --exclude='*.docx' \
  Dockerfile docker-compose.yml docker-compose.prod.yml pyproject.toml README.md \
  src scripts deploy docker \
  | "${SSH[@]}" 'tar xzf - --no-same-owner -C /opt/learnloop'

# The server's .env is copied last, under the name compose expects. Compose
# reads .env from the project directory for BOTH variable substitution in the
# yml (LEARNLOOP_PUBLIC_HOST in the Caddy service) and env_file injection into
# the app container.
scp -i "$SSH_KEY" -o StrictHostKeyChecking=accept-new \
  "$HERE/server.env" "ec2-user@${PUBLIC_IP}:/opt/learnloop/.env"

# --- 4. build and restart -----------------------------------------------
say "Building and restarting"
"${SSH[@]}" bash -s <<'REMOTE'
set -euo pipefail
cd /opt/learnloop
export LEARNLOOP_GIT_SHA="${LEARNLOOP_GIT_SHA:-}"

# The learner sandbox image, built BEFORE compose. It carries numpy/pandas/
# matplotlib/sympy/pytest and is referenced by tag from the .env copied above.
# That tag is on no registry, so DockerSandbox._ensure_image()'s `docker pull`
# fallback cannot rescue a missing build — it would surface as a failed run
# inside a learner's turn. Layer-cached, so a no-op rebuild costs a second.
docker build -t learnloop-sandbox -f docker/sandbox.Dockerfile .

# --remove-orphans cleans up a service that was deleted from the compose file.
# Note there is no `down` first: compose recreates only the containers whose
# definition or image changed, so Caddy usually keeps running and the site stays
# up (and its certificate volume is never at risk) through an app-only deploy.
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build --remove-orphans

# Dangling images from previous builds accumulate about 700 MB each. On a 30 GiB
# volume that is a disk-full outage within a few weeks of daily deploys.
docker image prune -f >/dev/null
REMOTE

# --- 5. verify -----------------------------------------------------------
say "Waiting for the app to report healthy"
for i in $(seq 1 30); do
  if "${SSH[@]}" 'curl -fsS http://127.0.0.1:8000/health' >/dev/null 2>&1; then
    echo "healthy after ${i}s"
    break
  fi
  [ "$i" = 30 ] && { echo "did not become healthy; logs:"; "${SSH[@]}" 'cd /opt/learnloop && docker compose logs --tail 50 app'; exit 1; }
  sleep 1
done

say "Checking dependencies through the public URL"
# Run the public check FROM THE INSTANCE, not from this laptop. Windows ships a
# curl built against schannel (the OS TLS stack) rather than OpenSSL, and it
# fails this handshake with SEC_E_INTERNAL_ERROR even when the certificate is
# valid and every other client succeeds. Checking from the box turns a false
# negative on the developer's machine into a real end-to-end assertion: the
# request still leaves the host, resolves the public hostname, comes back in
# through Caddy on 443 and is proxied to the app.
#
# The first request after a fresh deploy can take ~15s while Caddy completes the
# ACME handshake and installs the certificate, hence the retries.
"${SSH[@]}" "curl -fsS --retry 5 --retry-delay 5 --retry-connrefused \
    https://${LEARNLOOP_PUBLIC_HOST}/health/deep" || {
    echo "public health check failed. TLS may still be provisioning; check:"
    echo "  ssh -i $SSH_KEY ec2-user@$PUBLIC_IP 'cd /opt/learnloop && docker compose logs caddy'"
    exit 1
  }
echo

refresh_dashboard

cat <<EOF


  LIVE: https://${LEARNLOOP_PUBLIC_HOST}

  deployed  ${GIT_SHA} (${GIT_DIRTY} uncommitted files)
  logs      bash deploy/logs.sh
  stop      bash deploy/stop.sh      (stops billing for compute, keeps data)
EOF
