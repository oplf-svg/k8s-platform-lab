#!/usr/bin/env bash
# With the program of webhook-platform, "dies" names a file of feeds that is not there. Counted from outside, a pod that never
# gets ready for any other reason looks the same, so the new pod has to say that this file was missing. It only reads.
#
#   cause.sh FILE [TIMES]    writes the line into FILE, or ends with 1. It looks every 5 seconds, so as to disturb little.
set -euo pipefail
kube() { docker exec lab-control-plane kubectl --kubeconfig /etc/kubernetes/admin.conf --namespace shop "$@"; }
missing="Could not find file '/etc/feeds/diesfeeds.json'"

# While the release is tried. When it has gone back, the pod and what it said are gone.
for left in $(seq "${2:-40}" -1 1); do
  for pod in $(kube get pod --selector app=standin --output name); do
    # A pod that is not there yet, or not any more, has said nothing.
    if said="$(kube logs "$pod" --container standin 2> /dev/null)" && line="$(grep -m1 -F "$missing" <<< "$said")"; then
      echo "$line" | tee "$1"
      exit 0
    fi
  done
  [ "$left" = 1 ] || sleep 5
done
echo "No pod said: $missing. What the pods of the program said last:" >&2
kube logs --selector app=standin --container standin --prefix --tail 5 >&2
exit 1
