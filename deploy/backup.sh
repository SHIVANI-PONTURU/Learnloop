#!/usr/bin/env bash
# Pull the server's research data down to the laptop.
#
#   bash deploy/backup.sh
#
# Everything the study depends on lives in /opt/learnloop/data: the append-only
# traces (one JSONL per session), the per-session cost ledgers, the mutual
# models, distilled memory, per-learner prefs and the SQLite account database.
# None of it is in git, and the EBS volume is deleted when the instance is
# terminated, so this is the only copy that survives teardown.
#
# Run it after every participant session. It is a plain tar over ssh, so it is
# safe to run while the studio is live; a session written mid-copy just appears
# truncated in that snapshot and complete in the next one.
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
source "$HERE/stack.env"

STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
DEST="${ROOT}/backups"
mkdir -p "$DEST"
OUT="${DEST}/learnloop-data-${STAMP}.tar.gz"

echo "pulling /opt/learnloop/data from ${PUBLIC_IP}"
ssh -i "$SSH_KEY" -o StrictHostKeyChecking=accept-new \
  "ec2-user@${PUBLIC_IP}" 'tar czf - -C /opt/learnloop data' > "$OUT"

SIZE="$(du -h "$OUT" | cut -f1)"
SESSIONS="$(tar tzf "$OUT" | grep -c 'data/traces/.*\.jsonl' || true)"
echo "wrote $OUT ($SIZE, ${SESSIONS} session traces)"
echo
echo "Inspect a session without unpacking:"
echo "  tar xzf $OUT -O data/traces/<session-id>.jsonl | head"
