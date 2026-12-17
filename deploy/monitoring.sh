#!/usr/bin/env bash
# Build the CloudWatch dashboard, the alarms and the budget guards.
#
#   bash deploy/monitoring.sh
#
# Idempotent: every call is a put/create-or-update, so re-run it after changing
# a threshold. Run it AFTER the first successful deploy, because the metrics it
# graphs only exist once the app has emitted them at least once. (An alarm on a
# metric that has never reported sits in INSUFFICIENT_DATA, which is expected
# and not a failure.)
#
# Three layers, answering three different questions:
#   host      is the box alive and does it have room?      (EC2 + CW agent)
#   app       is the studio behaving?                      (EMF from monitoring.py)
#   money     what is this costing, and is it accelerating? (Budgets + Cost Explorer)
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

# Budgets and Cost Explorer are global services pinned to us-east-1 regardless
# of where the instance runs.
AWSG=(aws --region us-east-1 --profile "$AWS_PROFILE" --output text)

# Resolved lazily rather than at the top, because only the Budgets calls need it
# and --dashboard-only now runs on every deploy: an unconditional
# sts get-caller-identity would put a second API call on the deploy path for a
# value that path never reads.
ACCOUNT_ID=""
account_id() {
  [ -n "$ACCOUNT_ID" ] || ACCOUNT_ID="$("${AWS[@]}" sts get-caller-identity --query Account)"
  printf '%s' "$ACCOUNT_ID"
}
say() { printf '\n\033[1m==> %s\033[0m\n' "$*"; }

# See provision.sh: the Windows AWS CLI cannot read Git Bash's /c/... paths, so
# every file:// argument is converted first. TMP is resolved the same way
# because Git Bash's /tmp is a virtual mount that Windows cannot see either.
winpath() {
  if command -v cygpath >/dev/null 2>&1; then cygpath -m "$1"; else printf '%s' "$1"; fi
}
TMPD="$(mktemp -d)"
trap 'rm -rf "$TMPD"' EXIT

MONTHLY_BUDGET="${LEARNLOOP_MONTHLY_BUDGET:-40}"   # USD/month across EC2 + Bedrock
ALERT_EMAIL="${LEARNLOOP_ALERT_EMAIL:-}"

# --dashboard-only re-pushes section 5 and nothing else.
#
# Why it exists (author report, 2026-08-04: the dashboard header still showed the
# sslip.io hostname the site stopped using when the domain was registered). The
# dashboard is a SNAPSHOT of stack.env taken whenever this script last ran, and
# neither deploy.sh nor ssm-deploy.sh calls it, so the header sat stale through
# every redeploy since. Re-running the whole script fixes it, but that also
# re-subscribes SNS and rewrites the budget, so it demands an alert address for a
# job that needs none, which is enough friction to make nobody do it.
#
# The alarm thresholds and the budget are the parts worth changing rarely and
# deliberately. The dashboard is the part that goes stale, so it gets the cheap
# path: no email required, and nothing touched but put-dashboard.
DASHBOARD_ONLY=false
if [ "${1:-}" = "--dashboard-only" ]; then
  DASHBOARD_ONLY=true
elif [ -z "$ALERT_EMAIL" ]; then
  echo "Set LEARNLOOP_ALERT_EMAIL first, e.g."
  echo "  LEARNLOOP_ALERT_EMAIL=you@example.com bash deploy/monitoring.sh"
  echo
  echo "Or, to refresh only the dashboard (no email needed, no alarms touched):"
  echo "  bash deploy/monitoring.sh --dashboard-only"
  exit 1
fi

if ! $DASHBOARD_ONLY; then

# --- 1. log retention ----------------------------------------------------
# Log groups default to "never expire". Ingestion is cheap but storage is
# forever, and these groups carry every learner message the agents saw. A
# 30-day retention is both a cost control and a data-minimisation measure for a
# study involving human participants.
say "Setting 30-day log retention"
for group in /learnloop/app /learnloop/caddy; do
  "${AWS[@]}" logs put-retention-policy --log-group-name "$group" --retention-in-days 30 \
    2>/dev/null || echo "  ($group does not exist yet; it is created on first deploy)"
done

# --- 2. alarm delivery ---------------------------------------------------
say "Creating SNS topic for alarms"
TOPIC_ARN="$("${AWS[@]}" sns create-topic --name "${LEARNLOOP_STACK}-alarms" --query TopicArn)"
"${AWS[@]}" sns subscribe --topic-arn "$TOPIC_ARN" \
  --protocol email --notification-endpoint "$ALERT_EMAIL" >/dev/null
echo "$TOPIC_ARN"
echo "CONFIRM THE SUBSCRIPTION in the email AWS just sent, or no alarm will reach you."

alarm() {  # name description namespace metric statistic period evals threshold operator [dimensions]
  local name="$1" desc="$2" ns="$3" metric="$4" stat="$5" period="$6" evals="$7" threshold="$8" op="$9"
  shift 9
  "${AWS[@]}" cloudwatch put-metric-alarm \
    --alarm-name "${LEARNLOOP_STACK}-${name}" \
    --alarm-description "$desc" \
    --namespace "$ns" --metric-name "$metric" --statistic "$stat" \
    --period "$period" --evaluation-periods "$evals" \
    --threshold "$threshold" --comparison-operator "$op" \
    --treat-missing-data notBreaching \
    --alarm-actions "$TOPIC_ARN" --ok-actions "$TOPIC_ARN" \
    "$@" >/dev/null
  echo "  alarm: ${LEARNLOOP_STACK}-${name}"
}

# --- 3. host alarms ------------------------------------------------------
say "Host alarms"
# StatusCheckFailed covers both the AWS-side check (hardware/network) and the
# instance-side check (kernel wedged, no route). Two consecutive minutes avoids
# alerting on a single blip.
alarm instance-unhealthy \
  "EC2 status check failing: the instance itself is broken, not the app" \
  AWS/EC2 StatusCheckFailed Maximum 60 2 0.9 GreaterThanThreshold \
  --dimensions "Name=InstanceId,Value=${INSTANCE_ID}"

# Memory is the resource that actually fails first on a 2 GiB box running JVM
# sandboxes, and it is the one EC2 does not report without the CloudWatch agent.
alarm memory-high \
  "Memory over 85% for 10 minutes: a JVM sandbox burst may trigger the OOM killer" \
  LearnLoop/Host mem_used_percent Average 300 2 85 GreaterThanThreshold \
  --dimensions "Name=InstanceId,Value=${INSTANCE_ID}"

# Disk fills from accumulated Docker layers on every rebuild. deploy.sh prunes,
# but this catches the case where it stops being run or a log escapes the cap.
alarm disk-high \
  "Root volume over 80%: usually orphaned Docker images from repeated deploys" \
  LearnLoop/Host disk_used_percent Average 300 2 80 GreaterThanThreshold \
  --dimensions "Name=InstanceId,Value=${INSTANCE_ID}"

# --- 4. application alarms ----------------------------------------------
say "Application alarms"
# Hourly Bedrock spend. This is the fast-moving cost: EC2 is a predictable ~$0.02
# an hour, while a runaway loop calling the bid model can spend that in a minute.
# The Budgets alert below is the slow safety net; this is the fast one.
alarm llm-spend-spike \
  "Over \$2 of Bedrock spend in one hour: check for a stuck session or a loop" \
  LearnLoop LLMCostUSD Sum 3600 1 2 GreaterThanThreshold \
  --dimensions "Name=Env,Value=ec2" "Name=Engine,Value=studio"

# The sandbox failing to START is an outage (Docker died, socket permissions
# lost, disk full). A learner's program crashing is NOT this metric, which is
# exactly why the two were separated in monitoring.py.
alarm sandbox-broken \
  "Sandbox could not start: Docker daemon, socket permissions or disk" \
  LearnLoop SandboxErrors Sum 300 1 0 GreaterThanThreshold \
  --dimensions "Name=Env,Value=ec2" "Name=Engine,Value=studio"

# A slow turn is a real usability failure in a tutoring system, and it is
# invisible in HTTP status codes because the request succeeds. p90 rather than
# average: one 40-second turn matters even when the mean looks fine.
"${AWS[@]}" cloudwatch put-metric-alarm \
  --alarm-name "${LEARNLOOP_STACK}-turn-latency-high" \
  --alarm-description "p90 turn latency over 45s for 15 minutes" \
  --namespace LearnLoop --metric-name TurnLatencyMs \
  --extended-statistic p90 --period 300 --evaluation-periods 3 \
  --threshold 45000 --comparison-operator GreaterThanThreshold \
  --treat-missing-data notBreaching \
  --dimensions "Name=Env,Value=ec2" "Name=Engine,Value=studio" \
  --alarm-actions "$TOPIC_ARN" >/dev/null
echo "  alarm: ${LEARNLOOP_STACK}-turn-latency-high"

fi   # end of the sections --dashboard-only skips (retention, SNS, alarms)

# --- 5. dashboard --------------------------------------------------------
say "Dashboard"
# PERIOD, and why every studio panel now uses 300 rather than 3600.
#
# Author report, 2026-08-04: "I can't see LLM calls, and Sandbox: learner
# failures vs system faults didn't show any ticks." The metrics were all being
# emitted correctly. `aws cloudwatch list-metrics --namespace LearnLoop` returned
# all 14 of them, and `get-metric-statistics` for LLMCalls over that morning
# returned 1-minute datapoints at 08:09, 08:14, 08:16, 08:17, 08:20, 08:23,
# 08:24 and 08:25 BST. The dashboard was screenshotted at 08:26. So the data
# existed and the panel still said "No data available".
#
# The cause is bucket alignment. CloudWatch aligns a 3600s period to the wall
# clock hour and only plots buckets that fall INSIDE the selected range. On a 1h
# view ending 07:26 UTC the only candidate buckets are 06:00-07:00, which starts
# before the range, and 07:00-08:00, which ends after it. Neither fits, so the
# widget returns nothing, no matter how much traffic there was. This is why
# "Turn latency" was the one studio panel that worked: it was already on 300.
#
# A 300s period gives 12 buckets in a 1h view and 36 in a 3h view, and CloudWatch
# still rolls up automatically at 1d/1w. The counters also move to "bar", because
# a line chart cannot draw a single isolated datapoint -- an hour with exactly one
# turn in it rendered as an empty chart even once the period was right.
cat > $TMPD/learnloop-dashboard.json <<DASH
{
  "periodOverride": "auto",
  "widgets": [
    { "type": "text", "x": 0, "y": 0, "width": 24, "height": 2,
      "properties": { "markdown": "# LearnLoop: https://${LEARNLOOP_PUBLIC_HOST}\nHost health on the left, studio behaviour in the middle, spend on the right. Every studio panel is derived from Embedded Metric Format records in /learnloop/app; the append-only trace on the instance remains the source of truth. Studio panels bucket at 5 minutes, so a single turn is visible at the 1h and 3h ranges." } },

    { "type": "metric", "x": 0, "y": 2, "width": 8, "height": 6,
      "properties": {
        "title": "Bedrock spend (USD)",
        "region": "${AWS_REGION}", "stat": "Sum", "period": 300, "view": "bar",
        "metrics": [
          [ "LearnLoop", "LLMCostUSD", "Env", "ec2", "Engine", "studio", { "label": "USD per 5 min" } ]
        ],
        "yAxis": { "left": { "min": 0 } },
        "annotations": { "horizontal": [ { "label": "spike alarm rate (\$2/h)", "value": 0.1667 } ] } } },

    { "type": "metric", "x": 8, "y": 2, "width": 8, "height": 6,
      "properties": {
        "title": "Tokens by direction",
        "region": "${AWS_REGION}", "stat": "Sum", "period": 300, "view": "bar",
        "metrics": [
          [ "LearnLoop", "LLMInputTokens", "Env", "ec2", "Engine", "studio", { "label": "input" } ],
          [ ".", "LLMOutputTokens", ".", ".", ".", ".", { "label": "output" } ]
        ] } },

    { "type": "metric", "x": 16, "y": 2, "width": 8, "height": 6,
      "properties": {
        "title": "Who spoke, and how often nobody did",
        "region": "${AWS_REGION}", "stat": "Sum", "period": 300, "view": "bar",
        "metrics": [
          [ "LearnLoop", "TurnSpoken", "Env", "ec2", "Engine", "studio", { "label": "an agent spoke" } ],
          [ ".", "TurnSilent", ".", ".", ".", ".", { "label": "deliberate silence" } ]
        ] } },

    { "type": "metric", "x": 0, "y": 8, "width": 8, "height": 6,
      "properties": {
        "title": "Turn latency (learner wait)",
        "region": "${AWS_REGION}", "period": 300,
        "metrics": [
          [ "LearnLoop", "TurnLatencyMs", "Env", "ec2", "Engine", "studio", { "stat": "p50", "label": "p50" } ],
          [ "...", { "stat": "p90", "label": "p90" } ],
          [ "...", { "stat": "Maximum", "label": "worst" } ]
        ],
        "annotations": { "horizontal": [ { "label": "alarm", "value": 45000 } ] } } },

    { "type": "metric", "x": 8, "y": 8, "width": 8, "height": 6,
      "properties": {
        "title": "Sandbox: learner failures vs system faults",
        "region": "${AWS_REGION}", "stat": "Sum", "period": 300, "view": "bar",
        "metrics": [
          [ "LearnLoop", "SandboxRuns", "Env", "ec2", "Engine", "studio", { "label": "runs" } ],
          [ ".", "SandboxFailures", ".", ".", ".", ".", { "label": "code failed (normal)" } ],
          [ ".", "SandboxTimeouts", ".", ".", ".", ".", { "label": "timed out" } ],
          [ ".", "SandboxErrors", ".", ".", ".", ".", { "label": "SANDBOX BROKEN" } ]
        ] } },

    { "type": "metric", "x": 16, "y": 8, "width": 8, "height": 6,
      "properties": {
        "title": "LLM calls, bid retries and rails",
        "region": "${AWS_REGION}", "stat": "Sum", "period": 300, "view": "bar",
        "metrics": [
          [ "LearnLoop", "LLMCalls", "Env", "ec2", "Engine", "studio", { "label": "LLM calls (all purposes)" } ],
          [ ".", "BidRetries", ".", ".", ".", ".", { "label": "unparseable JSON retries" } ],
          [ ".", "GuardrailBlocks", ".", ".", ".", ".", { "label": "rail blocks" } ]
        ] } },

    { "type": "metric", "x": 0, "y": 14, "width": 12, "height": 6,
      "properties": {
        "title": "Host: CPU and memory",
        "region": "${AWS_REGION}", "period": 300,
        "metrics": [
          [ "AWS/EC2", "CPUUtilization", "InstanceId", "${INSTANCE_ID}", { "stat": "Average", "label": "CPU %" } ],
          [ "LearnLoop/Host", "mem_used_percent", "InstanceId", "${INSTANCE_ID}", { "stat": "Average", "label": "memory %" } ],
          [ "LearnLoop/Host", "swap_used_percent", "InstanceId", "${INSTANCE_ID}", { "stat": "Average", "label": "swap % (should stay near 0)" } ]
        ],
        "yAxis": { "left": { "min": 0, "max": 100 } } } },

    { "type": "log", "x": 12, "y": 14, "width": 12, "height": 6,
      "properties": {
        "title": "Recent errors",
        "region": "${AWS_REGION}",
        "query": "SOURCE '/learnloop/app' | fields @timestamp, @message | filter @message like /Traceback|ERROR|CRITICAL/ | sort @timestamp desc | limit 20" } },

    { "type": "log", "x": 0, "y": 20, "width": 12, "height": 6,
      "properties": {
        "title": "LLM calls by purpose (which call spent the money)",
        "region": "${AWS_REGION}",
        "query": "SOURCE '/learnloop/app' | filter ispresent(LLMCalls) | stats sum(LLMCalls) as calls, sum(LLMInputTokens) as tokens_in, sum(LLMOutputTokens) as tokens_out, sum(LLMCostUSD) as usd by purpose, model | sort usd desc" } },

    { "type": "log", "x": 12, "y": 20, "width": 12, "height": 6,
      "properties": {
        "title": "Who won each turn (and why)",
        "region": "${AWS_REGION}",
        "query": "SOURCE '/learnloop/app' | filter ispresent(Turns) | stats count(*) as turns by winner, reason | sort turns desc" } }
  ]
}
DASH

"${AWS[@]}" cloudwatch put-dashboard \
  --dashboard-name "${LEARNLOOP_STACK}" \
  --dashboard-body "file://$(winpath "$TMPD/learnloop-dashboard.json")" >/dev/null
echo "  https://${AWS_REGION}.console.aws.amazon.com/cloudwatch/home?region=${AWS_REGION}#dashboards:name=${LEARNLOOP_STACK}"

if $DASHBOARD_ONLY; then
  echo
  echo "Dashboard refreshed against deploy/stack.env (host: ${LEARNLOOP_PUBLIC_HOST})."
  echo "Alarms and budgets were left untouched."
  exit 0
fi

# --- 6. budgets ----------------------------------------------------------
say "Budget guards (\$${MONTHLY_BUDGET}/month)"
# CloudWatch alarms watch the app's own accounting; Budgets watches what AWS
# actually bills, which is the number that matters and the only one that catches
# a cost the app does not know it is causing (data transfer, a forgotten volume,
# an idle Elastic IP). Both are wanted: the app ledger is immediate but only
# knows about tokens, the bill is authoritative but lags by hours.
#
# FORECASTED at 100% is the important one. ACTUAL alerts tell you money is
# already spent; the forecast warns while there is still time to stop the box.
cat > $TMPD/learnloop-budget.json <<BUDGET
{
  "BudgetName": "${LEARNLOOP_STACK}-monthly",
  "BudgetLimit": { "Amount": "${MONTHLY_BUDGET}", "Unit": "USD" },
  "TimeUnit": "MONTHLY",
  "BudgetType": "COST",
  "CostFilters": {}
}
BUDGET

cat > $TMPD/learnloop-budget-notifications.json <<NOTIFS
[
  { "Notification": { "NotificationType": "ACTUAL", "ComparisonOperator": "GREATER_THAN",
      "Threshold": 50, "ThresholdType": "PERCENTAGE" },
    "Subscribers": [ { "SubscriptionType": "EMAIL", "Address": "${ALERT_EMAIL}" } ] },
  { "Notification": { "NotificationType": "ACTUAL", "ComparisonOperator": "GREATER_THAN",
      "Threshold": 80, "ThresholdType": "PERCENTAGE" },
    "Subscribers": [ { "SubscriptionType": "EMAIL", "Address": "${ALERT_EMAIL}" } ] },
  { "Notification": { "NotificationType": "ACTUAL", "ComparisonOperator": "GREATER_THAN",
      "Threshold": 100, "ThresholdType": "PERCENTAGE" },
    "Subscribers": [ { "SubscriptionType": "EMAIL", "Address": "${ALERT_EMAIL}" } ] },
  { "Notification": { "NotificationType": "FORECASTED", "ComparisonOperator": "GREATER_THAN",
      "Threshold": 100, "ThresholdType": "PERCENTAGE" },
    "Subscribers": [ { "SubscriptionType": "EMAIL", "Address": "${ALERT_EMAIL}" } ] }
]
NOTIFS

"${AWSG[@]}" budgets create-budget --account-id "$(account_id)" \
  --budget "file://$(winpath "$TMPD/learnloop-budget.json")" \
  --notifications-with-subscribers "file://$(winpath "$TMPD/learnloop-budget-notifications.json")" \
  2>/dev/null \
  || "${AWSG[@]}" budgets update-budget --account-id "$(account_id)" \
       --new-budget "file://$(winpath "$TMPD/learnloop-budget.json")"
echo "  budget ${LEARNLOOP_STACK}-monthly at \$${MONTHLY_BUDGET} (alerts at 50/80/100% actual, 100% forecast)"

# Anomaly detection learns the normal daily shape and flags departures from it,
# which catches the failure a fixed threshold misses: spend that is within
# budget but has tripled overnight.
say "Cost anomaly detection"
# An account may only have ONE DIMENSIONAL/SERVICE monitor, and AWS now creates
# a "Default-Services-Monitor" automatically on new accounts. Creating a second
# fails, so reuse whatever SERVICE monitor already exists and only create one if
# there is genuinely none. Without this the create fails quietly and the
# subscription (the part that actually emails you) is never made.
MONITOR_ARN="$("${AWSG[@]}" ce get-anomaly-monitors \
  --query 'AnomalyMonitors[?MonitorDimension==`SERVICE`]|[0].MonitorArn' 2>/dev/null || echo "None")"
if [ "$MONITOR_ARN" = "None" ] || [ -z "$MONITOR_ARN" ]; then
  MONITOR_ARN="$("${AWSG[@]}" ce create-anomaly-monitor --anomaly-monitor '{
      "MonitorName": "'"${LEARNLOOP_STACK}"'-services",
      "MonitorType": "DIMENSIONAL",
      "MonitorDimension": "SERVICE"
    }' --query MonitorArn 2>/dev/null || echo "")"
  echo "  created a new SERVICE monitor"
else
  echo "  reusing existing SERVICE monitor"
fi
if [ -n "$MONITOR_ARN" ] && [ "$MONITOR_ARN" != "None" ]; then
  "${AWSG[@]}" ce create-anomaly-subscription --anomaly-subscription '{
      "SubscriptionName": "'"${LEARNLOOP_STACK}"'-anomalies",
      "MonitorArnList": ["'"$MONITOR_ARN"'"],
      "Subscribers": [{"Type": "EMAIL", "Address": "'"$ALERT_EMAIL"'"}],
      "Frequency": "DAILY",
      "ThresholdExpression": {
        "Dimensions": {
          "Key": "ANOMALY_TOTAL_IMPACT_ABSOLUTE",
          "Values": ["5"],
          "MatchOptions": ["GREATER_THAN_OR_EQUAL"]
        }
      }
    }' >/dev/null 2>&1 && echo "  anomaly alerts on >= \$5 daily impact" \
    || echo "  (anomaly subscription already exists)"
else
  echo "  (monitor already exists)"
fi

cat <<EOF

Monitoring is up. Two manual steps remain, both in the AWS console:

  1. Confirm the SNS subscription email, or no alarm can reach you.
  2. Cost Explorer > Cost allocation tags > activate "Project" and "CostCentre".
     AWS only starts attributing cost to a tag AFTER it is activated, and it
     cannot backfill, so do it now if you want per-project cost breakdowns later.
EOF
