#!/usr/bin/env bash
# Helpers shared by deploy.sh and ssm-deploy.sh. Sourced, never executed.
#
# The two deploy scripts differ only in HOW they reach the instance (SSH, or SSM
# Run Command for networks that block port 22). Everything either of them does on
# the laptop afterwards is identical, and this is where that goes, so the SSH path
# and the SSM path cannot quietly end up doing different things.

# Re-push the CloudWatch dashboard so its header matches the host actually
# deployed.
#
# Why this is on the deploy path at all (author report, 2026-08-04: "My AWS
# cloudwatch still has the previous URL of my deployment"). The dashboard body is
# a SNAPSHOT of deploy/stack.env taken whenever monitoring.sh last ran. Nothing
# else rewrote it, so when the site moved from the sslip.io fallback to the
# registered domain, the dashboard kept advertising a hostname the site no longer
# used, and went on doing so through every redeploy after it. Nothing was
# functionally broken (no panel, alarm or log query keys off the hostname; they
# key off the LearnLoop namespace, the Env/Engine dimensions and /learnloop/app),
# but a monitoring page that misstates what it is monitoring is worth one extra
# API call per deploy to prevent.
#
# NEVER FATAL, and that is the load-bearing part. This runs after the health
# check has already passed, so the deploy has succeeded by the time it is
# reached. A cosmetic dashboard must not be able to turn a good deploy into a
# non-zero exit, and there are ordinary reasons for it to fail that say nothing
# about the deploy: laptop credentials without cloudwatch:PutDashboard, an
# expired SSO session, a throttle. Output is captured and shown ONLY on failure,
# so the success case costs one line and the failure case still tells you
# everything, including how to retry it on its own.
refresh_dashboard() {
  local out
  if out="$(bash "$HERE/monitoring.sh" --dashboard-only 2>&1)"; then
    echo "  dashboard header now points at ${LEARNLOOP_PUBLIC_HOST}"
  else
    echo "  WARNING: could not refresh the CloudWatch dashboard."
    echo "  The deploy itself is fine; only the dashboard header may be stale."
    printf '%s\n' "$out" | sed 's/^/    /'
    echo "  retry on its own with: bash deploy/monitoring.sh --dashboard-only"
  fi
}
