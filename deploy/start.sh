#!/usr/bin/env bash
# Start a stopped instance and bring the stack back up.
#
# Docker is enabled at boot and both services use `restart: unless-stopped`, so
# the stack normally comes back by itself; the explicit `up -d` below is the
# safety net for the case where a previous `stop.sh` left them in `exited`.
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
source "$HERE/stack.env"

aws --region "$AWS_REGION" --profile "$AWS_PROFILE" \
  ec2 start-instances --instance-ids "$INSTANCE_ID" --output text >/dev/null
echo "starting $INSTANCE_ID"
aws --region "$AWS_REGION" --profile "$AWS_PROFILE" \
  ec2 wait instance-running --instance-ids "$INSTANCE_ID"

# SSH is not accepting connections the moment the instance reports 'running';
# sshd still has to start. Retry rather than sleep on a guess.
for i in $(seq 1 30); do
  ssh -i "$SSH_KEY" -o StrictHostKeyChecking=accept-new \
      -o ConnectTimeout=5 "ec2-user@${PUBLIC_IP}" true 2>/dev/null && break
  sleep 5
done

ssh -i "$SSH_KEY" -o StrictHostKeyChecking=accept-new \
  "ec2-user@${PUBLIC_IP}" \
  'cd /opt/learnloop && docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d'

echo "waiting for health"
curl -fsS --retry 20 --retry-delay 3 --retry-connrefused \
  "https://${LEARNLOOP_PUBLIC_HOST}/health" && echo
echo "LIVE: https://${LEARNLOOP_PUBLIC_HOST}"
