#!/usr/bin/env bash
# Delete the AWS resources. Destructive and mostly irreversible.
#
#   bash deploy/teardown.sh
#
# Terminating the instance destroys its EBS volume (DeleteOnTermination=true),
# and with it every trace, cost ledger and mutual model the server collected.
# The script refuses to run until you have pulled that data down, because for a
# dissertation it IS the result.
#
# If you only want to stop paying for compute, this is the wrong script: use
# stop.sh, which keeps the volume, the address and the URL.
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
AWS=(aws --region "$AWS_REGION" --profile "$AWS_PROFILE" --output text)

echo "This will PERMANENTLY DELETE:"
echo "  instance         $INSTANCE_ID (and its EBS volume, including all session data)"
echo "  Elastic IP       $PUBLIC_IP (the URL https://${LEARNLOOP_PUBLIC_HOST} stops working forever)"
echo "  security group   $SECURITY_GROUP_ID"
echo "  IAM role         ${LEARNLOOP_STACK}-instance-role + instance profile"
echo
echo "It will NOT delete: CloudWatch logs, alarms, the dashboard, or the budget."
echo
read -r -p "Have you run 'bash deploy/backup.sh' to pull the research data? (yes/no) " backed_up
[ "$backed_up" = "yes" ] || { echo "Run backup.sh first."; exit 1; }
read -r -p "Type the instance id to confirm: " confirm
[ "$confirm" = "$INSTANCE_ID" ] || { echo "Mismatch, aborting."; exit 1; }

echo "terminating instance"
"${AWS[@]}" ec2 terminate-instances --instance-ids "$INSTANCE_ID" >/dev/null
"${AWS[@]}" ec2 wait instance-terminated --instance-ids "$INSTANCE_ID"

# An allocated-but-unattached Elastic IP is billed hourly, so releasing it is
# the step people forget and then find on next month's bill.
echo "releasing Elastic IP"
"${AWS[@]}" ec2 release-address --allocation-id "$EIP_ALLOCATION_ID" || true

echo "deleting security group"
"${AWS[@]}" ec2 delete-security-group --group-id "$SECURITY_GROUP_ID" || true

echo "deleting IAM role"
ROLE="${LEARNLOOP_STACK}-instance-role"
PROF="${LEARNLOOP_STACK}-instance-profile"
"${AWS[@]}" iam remove-role-from-instance-profile --instance-profile-name "$PROF" --role-name "$ROLE" || true
"${AWS[@]}" iam delete-instance-profile --instance-profile-name "$PROF" || true
"${AWS[@]}" iam delete-role-policy --role-name "$ROLE" --policy-name "${LEARNLOOP_STACK}-app-policy" || true
"${AWS[@]}" iam detach-role-policy --role-name "$ROLE" \
  --policy-arn arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore || true
"${AWS[@]}" iam delete-role --role-name "$ROLE" || true

"${AWS[@]}" ec2 delete-key-pair --key-name "${LEARNLOOP_STACK}-key" || true
rm -f "$HERE/stack.env"

echo
echo "Torn down. Still costing money if you leave them: CloudWatch log groups"
echo "(/learnloop/app, /learnloop/caddy) and the dashboard. Delete them in the"
echo "console once you no longer need the deployment history."
