#!/usr/bin/env bash
# One-time AWS provisioning for LearnLoop. Idempotent: every step checks whether
# the resource already exists, so re-running after a partial failure is safe and
# is the intended way to recover.
#
#   bash deploy/provision.sh
#
# Creates, in dependency order:
#   1. an SSH key pair              (the private key lands in deploy/, gitignored)
#   2. a security group             (22 from your IP only; 80/443 public)
#   3. an IAM role + instance profile (Bedrock invoke + CloudWatch writes)
#   4. a t3.small EC2 instance      (Amazon Linux 2023, 30 GiB gp3, bootstrapped)
#   5. an Elastic IP                (a stable address, so the URL never changes)
#
# It does NOT deploy the application. That is deploy.sh, which you will run many
# times; this script you run once.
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

# --- configuration -------------------------------------------------------
REGION="${AWS_REGION:-us-east-1}"
PROFILE="${AWS_PROFILE:-learnloop}"
NAME="${LEARNLOOP_STACK:-learnloop}"
# t3.small = 2 vCPU / 2 GiB, ~$15/month running, ~$0 stopped (you still pay for
# the EBS volume, about $2.40/month at 30 GiB). t3.micro's 1 GiB cannot hold the
# app plus a JVM sandbox; t3.medium is the upgrade if memory metrics show swap
# in constant use.
INSTANCE_TYPE="${LEARNLOOP_INSTANCE_TYPE:-t3.small}"
VOLUME_GB="${LEARNLOOP_VOLUME_GB:-30}"

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
AWS=(aws --region "$REGION" --profile "$PROFILE" --output text)

say() { printf '\n\033[1m==> %s\033[0m\n' "$*"; }

# The AWS CLI on Windows is a native binary and cannot resolve the MSYS-style
# paths Git Bash hands it (/c/Users/... is not a path Windows knows), so every
# file:// argument fails with a misleading "No such file or directory" for a
# file that plainly exists. cygpath -m rewrites it to C:/Users/..., which both
# Git Bash and Windows accept. On Linux and macOS cygpath is absent and the
# path is already correct, so it falls through unchanged.
winpath() {
  if command -v cygpath >/dev/null 2>&1; then cygpath -m "$1"; else printf '%s' "$1"; fi
}

# --- 0. preflight --------------------------------------------------------
say "Checking credentials"
ACCOUNT_ID="$("${AWS[@]}" sts get-caller-identity --query Account)"
CALLER="$("${AWS[@]}" sts get-caller-identity --query Arn)"
echo "account $ACCOUNT_ID as $CALLER"

# The security group opens SSH to one address only. Everything else about this
# host is reachable from the internet by design, but the shell is not.
MY_IP="$(curl -fsS https://checkip.amazonaws.com | tr -d '[:space:]')"
echo "your public IP: $MY_IP (SSH will be restricted to this)"

# --- 1. SSH key pair -----------------------------------------------------
# Used by the remote Docker context during deploys, and for a shell when
# something needs investigating. AWS only ever reveals the private key at
# creation time, so if deploy/learnloop-key.pem is lost the key pair has to be
# deleted and recreated.
KEY_NAME="${NAME}-key"
KEY_FILE="${HERE}/${KEY_NAME}.pem"
if "${AWS[@]}" ec2 describe-key-pairs --key-names "$KEY_NAME" >/dev/null 2>&1; then
  say "Key pair $KEY_NAME already exists"
  [ -f "$KEY_FILE" ] || echo "WARNING: $KEY_FILE is missing and cannot be re-downloaded."
else
  say "Creating key pair $KEY_NAME"
  "${AWS[@]}" ec2 create-key-pair --key-name "$KEY_NAME" \
    --query KeyMaterial > "$KEY_FILE"
  # OpenSSH refuses to use a private key that other principals can read, and it
  # does not warn, it aborts. On Linux/macOS chmod 600 is the whole story. On
  # Windows chmod is a no-op against the real NTFS ACL, so the file has to be
  # locked down with icacls: /inheritance:r drops the inherited grants (on a
  # OneDrive path there are several) and /grant:r re-grants read to this user
  # alone. Without it every ssh and scp in the deploy path fails with
  # "UNPROTECTED PRIVATE KEY FILE".
  chmod 600 "$KEY_FILE" 2>/dev/null || true
  if command -v icacls >/dev/null 2>&1; then
    icacls "$(winpath "$KEY_FILE")" /inheritance:r >/dev/null 2>&1 || true
    icacls "$(winpath "$KEY_FILE")" /grant:r "${USERNAME}:(R)" >/dev/null 2>&1 || true
  fi
  echo "private key written to $KEY_FILE"
fi

# --- 2. security group ---------------------------------------------------
SG_NAME="${NAME}-sg"
SG_ID="$("${AWS[@]}" ec2 describe-security-groups \
  --filters "Name=group-name,Values=$SG_NAME" \
  --query 'SecurityGroups[0].GroupId' 2>/dev/null || echo "None")"

if [ "$SG_ID" = "None" ] || [ -z "$SG_ID" ]; then
  say "Creating security group $SG_NAME"
  SG_ID="$("${AWS[@]}" ec2 create-security-group \
    --group-name "$SG_NAME" \
    --description "LearnLoop studio: public web, restricted SSH" \
    --query GroupId)"
fi
echo "security group $SG_ID"

authorize() {  # port cidr description
  "${AWS[@]}" ec2 authorize-security-group-ingress --group-id "$SG_ID" \
    --ip-permissions "IpProtocol=tcp,FromPort=$1,ToPort=$1,IpRanges=[{CidrIp=$2,Description='$3'}]" \
    >/dev/null 2>&1 || true   # already-exists is not an error worth stopping for
}
# 80 stays open even though the site is https-only: Let's Encrypt validates
# domain control over plain http (the ACME HTTP-01 challenge), so closing 80
# means Caddy can never obtain or renew a certificate.
authorize 80  "0.0.0.0/0"     "HTTP: ACME challenge + redirect to HTTPS"
authorize 443 "0.0.0.0/0"     "HTTPS: the studio"
authorize 22  "${MY_IP}/32"   "SSH from the author only"

# --- 3. IAM role + instance profile -------------------------------------
# The point of this section: no long-lived AWS keys ever reach the server. The
# instance assumes this role, the SDK reads temporary credentials from instance
# metadata, and they rotate automatically. Revoking access is deleting a role,
# not rotating a key that a laptop also depends on.
ROLE_NAME="${NAME}-instance-role"
PROFILE_NAME="${NAME}-instance-profile"

if "${AWS[@]}" iam get-role --role-name "$ROLE_NAME" >/dev/null 2>&1; then
  say "IAM role $ROLE_NAME already exists"
else
  say "Creating IAM role $ROLE_NAME"
  "${AWS[@]}" iam create-role --role-name "$ROLE_NAME" \
    --description "LearnLoop EC2: invoke Bedrock, write CloudWatch logs/metrics" \
    --assume-role-policy-document '{
      "Version": "2012-10-17",
      "Statement": [{
        "Effect": "Allow",
        "Principal": {"Service": "ec2.amazonaws.com"},
        "Action": "sts:AssumeRole"
      }]
    }' >/dev/null
fi

# Inline rather than managed: this policy is specific to this app and should be
# versioned in the repo next to the code that depends on it.
say "Applying inline policy from deploy/iam-instance-policy.json"
"${AWS[@]}" iam put-role-policy --role-name "$ROLE_NAME" \
  --policy-name "${NAME}-app-policy" \
  --policy-document "file://$(winpath "${HERE}/iam-instance-policy.json")"

# SSM Session Manager: a browser/CLI shell that needs no SSH key and no open
# port. Attached as a fallback for the day the SSH key or your IP changes.
"${AWS[@]}" iam attach-role-policy --role-name "$ROLE_NAME" \
  --policy-arn "arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore" >/dev/null 2>&1 || true

if ! "${AWS[@]}" iam get-instance-profile --instance-profile-name "$PROFILE_NAME" >/dev/null 2>&1; then
  say "Creating instance profile $PROFILE_NAME"
  "${AWS[@]}" iam create-instance-profile --instance-profile-name "$PROFILE_NAME" >/dev/null
  "${AWS[@]}" iam add-role-to-instance-profile \
    --instance-profile-name "$PROFILE_NAME" --role-name "$ROLE_NAME" >/dev/null
  # IAM is eventually consistent and RunInstances fails if the profile is not
  # yet visible. This wait is not superstition; without it the first run fails
  # perhaps half the time.
  echo "waiting 15s for IAM propagation"
  sleep 15
fi

# --- 4. EC2 instance -----------------------------------------------------
INSTANCE_ID="$("${AWS[@]}" ec2 describe-instances \
  --filters "Name=tag:Name,Values=$NAME" "Name=instance-state-name,Values=pending,running,stopping,stopped" \
  --query 'Reservations[0].Instances[0].InstanceId' 2>/dev/null || echo "None")"

if [ "$INSTANCE_ID" != "None" ] && [ -n "$INSTANCE_ID" ]; then
  say "Instance $INSTANCE_ID already exists"
else
  # Resolve the current Amazon Linux 2023 AMI from SSM rather than hardcoding an
  # id: AMI ids are region-specific and are replaced on every patch release, so
  # a literal goes stale and fails in a way that reads like a permissions error.
  say "Resolving latest Amazon Linux 2023 AMI"
  AMI_ID="$("${AWS[@]}" ssm get-parameters \
    --names /aws/service/ami-amazon-linux-latest/al2023-ami-kernel-6.1-x86_64 \
    --query 'Parameters[0].Value')"
  echo "AMI $AMI_ID"

  say "Launching $INSTANCE_TYPE instance"
  INSTANCE_ID="$("${AWS[@]}" ec2 run-instances \
    --image-id "$AMI_ID" \
    --instance-type "$INSTANCE_TYPE" \
    --key-name "$KEY_NAME" \
    --security-group-ids "$SG_ID" \
    --iam-instance-profile "Name=$PROFILE_NAME" \
    --user-data "file://$(winpath "${HERE}/user-data.sh")" \
    --block-device-mappings "[{
        \"DeviceName\": \"/dev/xvda\",
        \"Ebs\": {\"VolumeSize\": ${VOLUME_GB}, \"VolumeType\": \"gp3\", \"DeleteOnTermination\": true, \"Encrypted\": true}
      }]" \
    --metadata-options "HttpTokens=required,HttpPutResponseHopLimit=2,HttpEndpoint=enabled" \
    --tag-specifications \
      "ResourceType=instance,Tags=[{Key=Name,Value=$NAME},{Key=Project,Value=LearnLoop},{Key=CostCentre,Value=dissertation}]" \
      "ResourceType=volume,Tags=[{Key=Name,Value=$NAME},{Key=Project,Value=LearnLoop},{Key=CostCentre,Value=dissertation}]" \
    --query 'Instances[0].InstanceId')"
  echo "instance $INSTANCE_ID"
fi

# Two metadata options above are worth calling out, because getting either wrong
# produces a confusing failure much later:
#
#   HttpTokens=required     enforces IMDSv2 (a session token must be fetched
#                           before credentials can be read). IMDSv1 is a known
#                           SSRF amplifier: any request-forging bug becomes
#                           credential theft.
#
#   HttpPutResponseHopLimit=2   THE ONE PEOPLE MISS. The metadata service
#                           decrements a TTL, and the default limit of 1 means
#                           only the host itself can read credentials. A process
#                           inside a Docker container is one network hop further
#                           away, so with the default the app container gets a
#                           connection timeout and boto3 reports "unable to
#                           locate credentials" on an instance that plainly has
#                           a role attached. Raising it to 2 is what makes the
#                           instance-role choice work at all here.

say "Waiting for the instance to reach 'running'"
"${AWS[@]}" ec2 wait instance-running --instance-ids "$INSTANCE_ID"

# --- 5. Elastic IP -------------------------------------------------------
# Without this the public IP changes on every stop/start. The DNS record would
# then point at the wrong machine, so the site would go dark until it was
# repointed by hand, and every link already handed to a participant would break.
# Free while attached to a running instance;
# AWS charges for an EIP that is allocated but idle, so teardown must release it.
EIP_ALLOC="$("${AWS[@]}" ec2 describe-addresses \
  --filters "Name=tag:Name,Values=$NAME" \
  --query 'Addresses[0].AllocationId' 2>/dev/null || echo "None")"

if [ "$EIP_ALLOC" = "None" ] || [ -z "$EIP_ALLOC" ]; then
  say "Allocating Elastic IP"
  EIP_ALLOC="$("${AWS[@]}" ec2 allocate-address --domain vpc \
    --tag-specifications "ResourceType=elastic-ip,Tags=[{Key=Name,Value=$NAME},{Key=Project,Value=LearnLoop}]" \
    --query AllocationId)"
fi

"${AWS[@]}" ec2 associate-address \
  --instance-id "$INSTANCE_ID" --allocation-id "$EIP_ALLOC" >/dev/null

PUBLIC_IP="$("${AWS[@]}" ec2 describe-addresses --allocation-ids "$EIP_ALLOC" \
  --query 'Addresses[0].PublicIp')"
# The public hostname. ACME will not issue a certificate for a bare IP address,
# so a real DNS name is what makes free HTTPS possible at all.
#
# This deployment uses a DuckDNS name (learnloopstudio.com), a free dynamic-DNS
# record pointed by hand at the Elastic IP. Set LEARNLOOP_PUBLIC_HOST to keep it,
# or to switch to a bought domain later.
#
# The fallback, used when no host is given, derives a name from the IP via
# sslip.io, which answers any query of the form a-b-c-d.sslip.io with the IP
# a.b.c.d. That needs no account and no DNS record, so a fresh provision always
# has a working name even before anyone has registered anything.
#
# IMPORTANT: re-running this script never silently changes a hostname that is
# already in use. If stack.env already has one, it is preserved, because
# overwriting it would move Caddy to a new name, orphan the existing
# certificate, and break every link already given to a participant.
if [ -n "${LEARNLOOP_PUBLIC_HOST:-}" ]; then
  HOSTNAME="$LEARNLOOP_PUBLIC_HOST"
elif [ -f "${HERE}/stack.env" ] \
     && EXISTING="$(grep -m1 '^LEARNLOOP_PUBLIC_HOST=' "${HERE}/stack.env" | cut -d= -f2-)" \
     && [ -n "$EXISTING" ]; then
  HOSTNAME="$EXISTING"
  echo "keeping the existing hostname $HOSTNAME (set LEARNLOOP_PUBLIC_HOST to change it)"
else
  HOSTNAME="${PUBLIC_IP//./-}.sslip.io"
fi

# --- summary -------------------------------------------------------------
cat > "${HERE}/stack.env" <<EOF
# Written by provision.sh. Sourced by deploy.sh and monitoring.sh.
AWS_REGION=$REGION
AWS_PROFILE=$PROFILE
LEARNLOOP_STACK=$NAME
INSTANCE_ID=$INSTANCE_ID
SECURITY_GROUP_ID=$SG_ID
EIP_ALLOCATION_ID=$EIP_ALLOC
PUBLIC_IP=$PUBLIC_IP
LEARNLOOP_PUBLIC_HOST=$HOSTNAME
SSH_KEY=$KEY_FILE
EOF

say "Provisioned"
cat <<EOF
  instance   $INSTANCE_ID  ($INSTANCE_TYPE, ${VOLUME_GB} GiB gp3, $REGION)
  public IP  $PUBLIC_IP    (Elastic, survives stop/start)
  hostname   $HOSTNAME
  will serve https://$HOSTNAME
  ssh        ssh -i $KEY_FILE ec2-user@$PUBLIC_IP

Details written to deploy/stack.env.

The instance is running but still bootstrapping (Docker, compose, swap, four
sandbox images, the CloudWatch agent). That takes 3-6 minutes, mostly pulling
gcc:13. Watch it finish with:

  ssh -i $KEY_FILE ec2-user@$PUBLIC_IP 'tail -f /var/log/cloud-init-output.log'

Then deploy the application:

  bash deploy/deploy.sh
EOF
