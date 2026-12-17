#!/usr/bin/env bash
# Stop the instance. THE MAIN COST CONTROL while iterating.
#
# A stopped t3.small bills nothing for compute (~$15/month saved). You keep
# paying for the EBS volume, about $2.40/month at 30 GiB, which is what holds
# the traces, the cost ledgers, the mutual models and the SQLite database.
#
# The Elastic IP stays associated, so the public IP keeps pointing at this
# machine and the DNS record, hostname and TLS certificate all survive
# untouched. Starting again gives back the
# same URL. (AWS bills for an Elastic IP that is allocated but NOT attached to a
# running instance, so leaving it associated to a stopped instance does incur a
# small hourly charge, roughly $3.60/month. If the box will be off for weeks,
# release it with teardown.sh and accept a new URL later.)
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

# Stop the containers cleanly first so the SQLite database is not interrupted
# mid-write and in-flight traces are flushed.
ssh -i "$SSH_KEY" -o StrictHostKeyChecking=accept-new \
  "ec2-user@${PUBLIC_IP}" 'cd /opt/learnloop && docker compose -f docker-compose.yml -f docker-compose.prod.yml stop' \
  || echo "could not stop containers cleanly; stopping the instance anyway"

aws --region "$AWS_REGION" --profile "$AWS_PROFILE" \
  ec2 stop-instances --instance-ids "$INSTANCE_ID" --output text >/dev/null
echo "stopping $INSTANCE_ID; compute billing ends once it reaches 'stopped'"
echo "restart with: bash deploy/start.sh"
