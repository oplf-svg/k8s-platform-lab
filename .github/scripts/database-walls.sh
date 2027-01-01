#!/usr/bin/env bash
# Tries the walls around the database of the program of webhook-platform (docs/walls.md), as walls.sh tries the others: first
# without them, because a way that was never open proves nothing when it is closed. Only for a cluster that is thrown away.
set -euo pipefail
cd "$(dirname "$0")/../.."

kube() { docker exec --interactive lab-control-plane kubectl --kubeconfig /etc/kubernetes/admin.conf --namespace shop "$@"; }
put_back() { docker exec lab-control-plane kubectl --kubeconfig /etc/kubernetes/admin.conf apply --kustomize /repo/k8s/real > /dev/null; }
name_of() { kube get pod --selector "app=$1" --field-selector status.phase=Running --output name | head -1; }
reach() { # app, container, host, port: says open or closed. With bash, because the database has no Python.
  # shellcheck disable=SC2016
  kube exec "$(name_of "$1")" --container "$2" -- bash -c 'if timeout 4 bash -c "</dev/tcp/$1/$2" 2> /dev/null; then echo open; else echo closed; fi' reach "$3" "$4"
}
ways=(
  "closed|the front to the database|front tally postgres 5432"
  "closed|the walker to the database|walker walker postgres 5432"
  "closed|the database to the internet|postgres postgres 1.1.1.1 443"
  "closed|the database to the front|postgres postgres front 80"
  "closed|the database to the program|postgres postgres standin 80"
  "closed|a pod of the program to the internet|standin doorman 1.1.1.1 443"
  "open|a pod of the program to the database|standin doorman postgres 5432"
)
tried=0
try_all() { # with the wall, or without it
  local way wanted what words is
  # The cluster needs a moment to hear of it, and the first way says when it has.
  for _ in $(seq 15); do
    if [ "$(reach front tally postgres 5432)" = "$([ "$1" = without ] && echo open || echo closed)" ]; then break; fi
    sleep 2
  done
  for way in "${ways[@]}"; do
    IFS='|' read -r wanted what words <<< "$way"
    if [ "$1" = without ]; then wanted=open; fi
    # shellcheck disable=SC2086
    is="$(reach $words)"
    [ "$is" = "$wanted" ] || { echo "$1 the wall, $what is $is, and has to be $wanted"; exit 1; }
    if [ "$1" = with ]; then tried=$((tried + 1)) && echo "$is: $what"; else echo "open without the wall: $what"; fi
  done
}
kube delete networkpolicy --all > /dev/null
try_all without
put_back
try_all with

echo "$tried ways around the database were tried, and each was as it has to be."
mkdir -p build/public
echo "- **walls of the database**: $tried ways were tried, and each was as it has to be." >> build/public/summary.md
