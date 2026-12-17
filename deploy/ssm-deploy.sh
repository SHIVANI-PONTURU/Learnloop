#!/usr/bin/env bash
# Full deploy over AWS SSM instead of SSH.
#
#   bash deploy/ssm-deploy.sh
#
# Why this exists: some networks block outbound port 22 (the University of
# Exeter wifi does), which makes deploy.sh unusable. SSM Run Command reaches the
# instance through the AWS API on 443, which those networks allow. It needs no
# open port and no SSH key: the instance role carries
# AmazonSSMManagedInstanceCore and the SSM agent ships with Amazon Linux 2023.
#
# Run Command caps a single invocation's parameters at roughly 100 KB, and the
# deployable tree is about 210 KB once base64-encoded, so the payload is split
# into chunks that are appended server-side and reassembled before extraction.
# That is the whole trick; everything else mirrors deploy.sh.
#
# Prefer deploy.sh when SSH is available: it is one round trip instead of six.
set -euo pipefail
export MSYS2_ARG_CONV_EXCL='/aws;/learnloop'

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$HERE/.." && pwd)"
source "$HERE/stack.env"
# shellcheck disable=SC1091
source "$HERE/lib.sh"     # refresh_dashboard, shared with deploy.sh
AWS=(aws --region "$AWS_REGION" --profile "$AWS_PROFILE")

say() { printf '\n\033[1m==> %s\033[0m\n' "$*"; }
winpath() {
  if command -v cygpath >/dev/null 2>&1; then cygpath -m "$1"; else printf '%s' "$1"; fi
}

TMPD="$(mktemp -d)"
trap 'rm -rf "$TMPD"' EXIT

[ -f "$HERE/server.env" ] || { echo "deploy/server.env missing. Run deploy.sh once first."; exit 1; }

# Run one AWS-RunShellScript invocation from an array of command lines held in a
# JSON file. `commands` must be an ARRAY OF LINES: flattening a script into one
# escaped string silently joins the lines together and produces errors like
# "set: pipefailncd: invalid option name".
run_lines() {   # $1 = path to a JSON file {"commands": [...]}, $2 = label
  local params="$1" label="$2" cmd status
  cmd="$("${AWS[@]}" --output text ssm send-command \
    --instance-ids "$INSTANCE_ID" --document-name "AWS-RunShellScript" \
    --comment "learnloop: $label" \
    --parameters "file://$(winpath "$params")" \
    --query Command.CommandId)"
  for _ in $(seq 1 200); do
    status="$("${AWS[@]}" --output text ssm get-command-invocation \
      --command-id "$cmd" --instance-id "$INSTANCE_ID" --query Status 2>/dev/null || echo Pending)"
    case "$status" in
      Success) "${AWS[@]}" --output text ssm get-command-invocation --command-id "$cmd" \
                 --instance-id "$INSTANCE_ID" --query StandardOutputContent; return 0 ;;
      Failed|Cancelled|TimedOut)
        echo "FAILED ($label / $status):" >&2
        "${AWS[@]}" --output text ssm get-command-invocation --command-id "$cmd" \
          --instance-id "$INSTANCE_ID" --query StandardErrorContent >&2
        return 1 ;;
    esac
    sleep 3
  done
  echo "timed out waiting for $label" >&2; return 1
}

# Build the JSON parameter document with python: json.dumps quotes correctly,
# which hand-rolled sed escaping does not.
mk_params() {   # stdin = one command per line -> stdout = params file path
  local out="$TMPD/params-$RANDOM.json"
  python -c '
import json, sys
print(json.dumps({"commands": [l.rstrip("\n") for l in sys.stdin if l.strip()]}))
' > "$out"
  printf '%s' "$out"
}

# --- 1. pack the same tree deploy.sh ships ---------------------------------
say "Packing source"
tar czf "$TMPD/src.tgz" -C "$ROOT" \
  --exclude='__pycache__' --exclude='*.pyc' --exclude='.pytest_cache' \
  Dockerfile docker-compose.yml docker-compose.prod.yml pyproject.toml README.md \
  src scripts docker
base64 -w0 < "$TMPD/src.tgz" > "$TMPD/src.b64"
split -b 45000 "$TMPD/src.b64" "$TMPD/chunk."
CHUNKS=("$TMPD"/chunk.*)
echo "$(wc -c < "$TMPD/src.tgz") bytes, ${#CHUNKS[@]} chunks"

# --- 2. stream the chunks --------------------------------------------------
say "Uploading"
FIRST=1
for c in "${CHUNKS[@]}"; do
  # `> ` on the first chunk truncates any leftover from a failed run; `>> `
  # afterwards appends. Without the truncate, a retry would concatenate onto a
  # stale half-upload and the tarball would fail to extract.
  REDIR=">>"; [ "$FIRST" = 1 ] && REDIR=">"
  { echo "printf '%s' '$(cat "$c")' $REDIR /tmp/ll-src.b64"; } | mk_params > "$TMPD/p.txt"
  run_lines "$(cat "$TMPD/p.txt")" "chunk" >/dev/null
  printf '.'
  FIRST=0
done
echo " done"

# --- 3. unpack, write config, rebuild, verify ------------------------------
say "Unpacking and restarting"
CADDY_B64="$(base64 -w0 < "$HERE/Caddyfile")"
ENV_B64="$(base64 -w0 < "$HERE/server.env")"
{
  echo "set -euo pipefail"
  echo "cd /opt/learnloop"
  echo "base64 -d < /tmp/ll-src.b64 > /tmp/ll-src.tgz"
  # --exclude data is not needed here (it is not in the tarball) but the server's
  # data directory must survive regardless, so extraction is scoped explicitly.
  #
  # --no-same-owner IS LOAD-BEARING HERE. SSM runs this as root, and GNU tar as
  # root restores the archive's NUMERIC owner. The tarball is built on Windows,
  # where the uid is 197609, so without this every extracted file lands owned by
  # a uid that does not exist on the instance. The files still work (the app
  # runs as root in the container) but ec2-user can no longer write them, which
  # silently breaks the SSH path in deploy.sh on its next run: tar there reports
  # a screen of "Cannot open: File exists" and "Permission denied" and exits
  # before rebuilding. Hit for real on 2026-07-28; the recovery is
  # `sudo chown -R ec2-user:ec2-user /opt/learnloop/src /opt/learnloop/scripts`
  # (never data/, which is root-owned because the container writes it).
  echo "tar xzf /tmp/ll-src.tgz --no-same-owner -C /opt/learnloop"
  echo "chown -R ec2-user:ec2-user /opt/learnloop/src /opt/learnloop/scripts"
  echo "printf '%s' '$CADDY_B64' | base64 -d > deploy/Caddyfile"
  echo "printf '%s' '$ENV_B64' | base64 -d > .env"
  echo "rm -f /tmp/ll-src.b64 /tmp/ll-src.tgz"
  # BEFORE compose, not after. The app reads LEARNLOOP_SANDBOX_IMAGE from the
  # .env just written, and that tag exists on no registry, so if the app came up
  # first a learner's run could reach _ensure_image() before the build finished
  # and die on a `docker pull` that can never succeed. Cheap on a no-op rebuild.
  echo "docker build -t learnloop-sandbox -f docker/sandbox.Dockerfile ."
  echo "docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build --remove-orphans"
  echo "docker image prune -f > /dev/null"
  echo "sleep 6"
  echo "curl -fsS http://127.0.0.1:8000/health"
} | mk_params > "$TMPD/p.txt"
run_lines "$(cat "$TMPD/p.txt")" "deploy"

refresh_dashboard

say "Live at https://${LEARNLOOP_PUBLIC_HOST}"
