#!/usr/bin/env bash
# Run one shell command on the instance over SSM and print its stdout.
#
#   bash deploy/ssm-run.sh 'docker ps'
#   bash deploy/ssm-run.sh < script.sh          # reads a whole script on stdin
#
# Why this exists: deploy/ssm-deploy.sh already reaches the box over SSM (port
# 443, which the university wifi allows where 22 does not), but it only ships a
# full deploy. Inspecting the running system -- reading a trace, listing the
# data volume, checking the container's env -- needed the same transport and had
# no entry point, so every diagnostic was either a guess or a full redeploy.
set -euo pipefail
export MSYS2_ARG_CONV_EXCL='/aws;/learnloop'
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/stack.env"
AWS=(aws --region "$AWS_REGION" --profile "$AWS_PROFILE")
winpath() { if command -v cygpath >/dev/null 2>&1; then cygpath -m "$1"; else printf '%s' "$1"; fi; }

SCRIPT="${1:-}"
[ -n "$SCRIPT" ] || SCRIPT="$(cat)"

TMPD="$(mktemp -d)"; trap 'rm -rf "$TMPD"' EXIT
# One element per LINE. A flattened single string joins the lines and produces
# errors like "set: pipefailncd: invalid option name" (see ssm-deploy.sh).
python3 - "$TMPD/params.json" <<PY
import json, sys
script = """$(printf '%s' "$SCRIPT" | sed 's/\\/\\\\/g; s/"/\\"/g')"""
json.dump({"commands": script.splitlines() or [":"]}, open(sys.argv[1], "w"))
PY

CMD="$("${AWS[@]}" --output text ssm send-command \
  --instance-ids "$INSTANCE_ID" --document-name "AWS-RunShellScript" \
  --comment "learnloop: adhoc" \
  --parameters "file://$(winpath "$TMPD/params.json")" \
  --query Command.CommandId)"

for _ in $(seq 1 240); do
  STATUS="$("${AWS[@]}" --output text ssm get-command-invocation \
    --command-id "$CMD" --instance-id "$INSTANCE_ID" --query Status 2>/dev/null || echo Pending)"
  case "$STATUS" in
    Success)
      "${AWS[@]}" --output text ssm get-command-invocation --command-id "$CMD" \
        --instance-id "$INSTANCE_ID" --query StandardOutputContent
      exit 0 ;;
    Failed|Cancelled|TimedOut)
      echo "FAILED ($STATUS)" >&2
      "${AWS[@]}" --output text ssm get-command-invocation --command-id "$CMD" \
        --instance-id "$INSTANCE_ID" --query StandardOutputContent >&2
      "${AWS[@]}" --output text ssm get-command-invocation --command-id "$CMD" \
        --instance-id "$INSTANCE_ID" --query StandardErrorContent >&2
      exit 1 ;;
  esac
  sleep 2
done
echo "timed out waiting for $CMD" >&2; exit 1
