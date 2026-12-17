#!/bin/bash
# EC2 first-boot bootstrap (cloud-init user-data). Runs ONCE, as root, before
# anyone logs in. Everything here is host-level setup that the application image
# cannot do for itself: the Docker daemon, the compose plugin, swap, the sandbox
# images and the CloudWatch agent.
#
# Output lands in /var/log/cloud-init-output.log on the instance. If the first
# deploy fails, read that file first.
set -euxo pipefail

# --- Docker daemon -------------------------------------------------------
# The app container talks to THIS daemon through the mounted socket, and every
# sandbox container is a sibling started on it.
dnf update -y
dnf install -y docker git
systemctl enable --now docker

# Let ec2-user drive Docker without sudo. This is what makes the remote Docker
# context work: `docker --context learnloop ...` connects over SSH as ec2-user
# and needs socket access on arrival.
usermod -aG docker ec2-user

# --- Docker Compose v2 ---------------------------------------------------
# Amazon Linux 2023's docker package ships the engine but not the compose CLI
# plugin, so it is installed by hand into the plugin directory.
COMPOSE_VERSION="v2.32.4"
DOCKER_CONFIG=/usr/local/lib/docker
mkdir -p "${DOCKER_CONFIG}/cli-plugins"
curl -fsSL \
  "https://github.com/docker/compose/releases/download/${COMPOSE_VERSION}/docker-compose-linux-x86_64" \
  -o "${DOCKER_CONFIG}/cli-plugins/docker-compose"
chmod +x "${DOCKER_CONFIG}/cli-plugins/docker-compose"

# --- Swap ----------------------------------------------------------------
# t3.small has 2 GiB. The Java sandbox alone is allowed 512 MiB and the JVM
# spikes on startup, so a burst of concurrent runs can push the box into the
# OOM killer, which would kill the app container rather than the sandbox. 2 GiB
# of swap on the EBS volume turns a hard kill into a brief slowdown. It is a
# safety net, not headroom: if swap is in constant use, move to t3.medium.
if [ ! -f /swapfile ]; then
  dd if=/dev/zero of=/swapfile bs=1M count=2048
  chmod 600 /swapfile
  mkswap /swapfile
  swapon /swapfile
  echo '/swapfile none swap sw 0 0' >> /etc/fstab
  # Prefer reclaiming page cache over swapping processes out.
  sysctl -w vm.swappiness=10
  echo 'vm.swappiness=10' > /etc/sysctl.d/99-learnloop.conf
fi

# --- Sandbox images ------------------------------------------------------
# Pre-pulled because DockerSandbox._ensure_image() pulls on first use, inside
# the learner's turn. gcc:13 is ~1.5 GB; pulling that while a student waits
# would blow the run timeout and look like a broken system.
docker pull python:3.12-slim
docker pull eclipse-temurin:21
docker pull gcc:13
docker pull r-base:4.4.2

# The Python runs actually use `learnloop-sandbox` (python:3.12-slim plus
# numpy/pandas/matplotlib/sympy/pytest). It is not pulled here because it is
# built from source that does not exist on the box yet — deploy.sh and
# ssm-deploy.sh build it from docker/sandbox.Dockerfile on every deploy. The
# pull above is still what makes that first build fast: it is the base layer.

# --- CloudWatch agent ----------------------------------------------------
# EC2 publishes CPU, network and disk I/O for free, but NOT memory or disk
# space, because those need an in-guest reader. On a 2 GiB box running Java
# containers, memory is the number that actually predicts failure.
dnf install -y amazon-cloudwatch-agent
cat > /opt/aws/amazon-cloudwatch-agent/etc/learnloop.json <<'CWCONFIG'
{
  "agent": { "metrics_collection_interval": 60 },
  "metrics": {
    "namespace": "LearnLoop/Host",
    "append_dimensions": { "InstanceId": "${aws:InstanceId}" },
    "aggregation_dimensions": [["InstanceId"]],
    "metrics_collected": {
      "mem": { "measurement": [
        { "name": "mem_used_percent", "unit": "Percent" },
        { "name": "mem_available", "unit": "Bytes" }
      ] },
      "swap": { "measurement": [
        { "name": "swap_used_percent", "unit": "Percent" }
      ] },
      "disk": {
        "resources": ["/"],
        "measurement": [ { "name": "used_percent", "unit": "Percent" } ],
        "ignore_file_system_types": ["sysfs", "devtmpfs", "overlay", "tmpfs"]
      }
    }
  }
}
CWCONFIG
/opt/aws/amazon-cloudwatch-agent/bin/amazon-cloudwatch-agent-ctl \
  -a fetch-config -m ec2 -s \
  -c file:/opt/aws/amazon-cloudwatch-agent/etc/learnloop.json

# --- Application directory ----------------------------------------------
# The compose project lives here. `data/` is the persistent research artefact
# directory bind-mounted into the app container; it must survive every redeploy,
# so nothing in the deploy path is ever allowed to delete it.
mkdir -p /opt/learnloop/data /opt/learnloop/deploy
chown -R ec2-user:ec2-user /opt/learnloop

# Docker's log driver is awslogs in production, but any container started
# outside compose (a sandbox run) uses the default json-file driver. Cap it so
# a runaway loop cannot fill the disk and take the studio down with it.
cat > /etc/docker/daemon.json <<'DAEMONCONFIG'
{
  "log-driver": "json-file",
  "log-opts": { "max-size": "10m", "max-file": "3" }
}
DAEMONCONFIG
systemctl restart docker

echo "learnloop bootstrap complete"
