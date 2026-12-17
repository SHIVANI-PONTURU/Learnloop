#!/usr/bin/env bash
# Tail the running containers, or query what CloudWatch has already stored.
#
#   bash deploy/logs.sh              live tail of the app container
#   bash deploy/logs.sh caddy        live tail of the proxy (TLS issues live here)
#   bash deploy/logs.sh cost         today's Bedrock spend, from the EMF records
#   bash deploy/logs.sh turns        recent turns: who spoke, why, how slow
#   bash deploy/logs.sh errors       tracebacks in the last hour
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

WHAT="${1:-app}"
SSH=(ssh -i "$SSH_KEY" -o StrictHostKeyChecking=accept-new "ec2-user@${PUBLIC_IP}")
AWS=(aws --region "$AWS_REGION" --profile "$AWS_PROFILE")

# Logs Insights is asynchronous: start a query, poll until Complete. Formatting
# is done with JMESPath inside the AWS CLI rather than piping through python,
# because Git Bash on Windows has no python on PATH (the interpreter lives in
# the conda env) and this script must run from a bare shell.
run_query() {  # <log-group> <query-string> <hours-back>
  local group="$1" query="$2" hours="${3:-24}"
  local start end qid status
  end="$(date +%s)"; start="$((end - hours * 3600))"
  qid="$("${AWS[@]}" --output text logs start-query \
    --log-group-name "$group" --start-time "$start" --end-time "$end" \
    --query-string "$query" --query queryId)"
  while :; do
    status="$("${AWS[@]}" --output text logs get-query-results \
      --query-id "$qid" --query status)"
    case "$status" in
      Complete)
        # results is a list of rows, each a list of {field,value} pairs. @ptr is
        # an internal row pointer Insights always returns, so it is filtered out.
        # join() collapses each row's values into one string; --output text then
        # separates the ROWS with tabs, hence the final tr to put one row per
        # line. Doing the formatting in JMESPath keeps this dependency-free:
        # Git Bash has no python or jq on PATH.
        "${AWS[@]}" --output text logs get-query-results --query-id "$qid" \
          --query 'results[*].join(`  |  `, [?field!=`@ptr`].value)' \
        | tr '\t' '\n'
        return ;;
      Failed|Cancelled|Timeout) echo "query $status"; return 1 ;;
      *) sleep 1 ;;
    esac
  done
}

case "$WHAT" in
  app|caddy)
    "${SSH[@]}" "cd /opt/learnloop && docker compose -f docker-compose.yml -f docker-compose.prod.yml logs -f --tail 100 $WHAT"
    ;;
  cost)
    # The EMF records are ordinary JSON log lines, so their fields are queryable
    # directly. This is the same data the CloudWatch metric is built from; the
    # query view is for "which calls, on what, at what turn", the metric view is
    # for graphs and alarms.
    run_query /learnloop/app \
      'fields @timestamp, model, purpose, LLMCostUSD, LLMInputTokens, LLMOutputTokens
       | filter ispresent(LLMCostUSD)
       | stats sum(LLMCostUSD) as total_usd, sum(LLMInputTokens) as in_tok,
               sum(LLMOutputTokens) as out_tok, count(*) as calls by purpose, model
       | sort total_usd desc' 24
    ;;
  turns)
    run_query /learnloop/app \
      'fields @timestamp, winner, reason, TurnLatencyMs, BidCandidates, session_id
       | filter ispresent(TurnSpoken)
       | sort @timestamp desc
       | limit 40' 24
    ;;
  errors)
    run_query /learnloop/app \
      'fields @timestamp, @message
       | filter @message like /Traceback|ERROR|CRITICAL|Exception/
       | sort @timestamp desc
       | limit 40' 1
    ;;
  *)
    echo "unknown target '$WHAT'. Use: app | caddy | cost | turns | errors"; exit 1 ;;
esac
