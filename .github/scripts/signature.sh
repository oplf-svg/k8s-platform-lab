#!/usr/bin/env bash
# The signature of the program of webhook-platform, looked at by the cluster itself (k8s/signature). With "on" it puts
# policy-controller in, before the first pod of the program. Without a word it tries that a pod of it is kept out under a
# rule that names another signer, and when the registry cannot be reached. Only for a cluster that is thrown away.
set -euo pipefail
cd "$(dirname "$0")/../.."

kube() { docker exec --interactive lab-control-plane kubectl --kubeconfig /etc/kubernetes/admin.conf "$@"; }
asked() { kube create --dry-run=server --filename /repo/k8s/signature/pod.yaml 2>&1 | tr '\n' ' '; }
until_the_pod_is() { # accepted, or refused with words that say why
  local said="" end=$((SECONDS + ${SIGNATURE_SECONDS:-150}))
  while [ "$SECONDS" -lt "$end" ]; do
    if said="$(asked)"; then
      if [ "$1" = accepted ]; then echo "accepted: $2"; return 0; fi
    elif [ "$1" = refused ] && grep --quiet --extended-regexp "$3" <<< "$said"; then
      echo "refused: $2"
      echo "$said"
      return 0
    fi
    sleep 3
  done
  echo "The pod was not $1: $2. The last answer: $said"
  kube --namespace cosign-system logs deployment/webhook --tail 40 || true
  exit 1
}

if [ "${1:-}" = on ]; then
  # From the side of the server, because the definitions are too long for the note that kubectl would add to them.
  kube apply --server-side --filename - < build/policy-controller.yaml > build/policy-controller.log
  kube label namespace cosign-system images=known
  kube apply --filename /repo/k8s/signature/network.yaml
  kube --namespace cosign-system rollout status deployment/webhook --timeout 180s
  kube label namespace shop policy.sigstore.dev/include=true
  # It is told what to look at only after it has started, and until then every pod gets in. So first it has to refuse.
  until_the_pod_is refused "before a rule allows it" "no matching policies"
  kube apply --filename /repo/k8s/signature/policy.yaml
  until_the_pod_is accepted "signed by the workflow of webhook-platform"
  exit 0
fi

until_the_pod_is accepted "signed by the workflow of webhook-platform"
kube apply --filename /repo/k8s/signature/another-signer.yaml
until_the_pod_is refused "under a rule that names another signer" "another-signer.*no matching CertificateIdentity"
kube delete --filename /repo/k8s/signature/another-signer.yaml
until_the_pod_is accepted "without that rule"
kube --namespace cosign-system delete networkpolicy registry-and-trust
until_the_pod_is refused "when the registry cannot be reached" "deadline exceeded|i/o timeout|handshake timeout|Client\.Timeout"
kube apply --filename /repo/k8s/signature/network.yaml
until_the_pod_is accepted "with the registry back"

mkdir -p build/public
echo "- **signature of the program**: a pod of it was refused under a rule that names another signer, and when the registry could not be reached." >> build/public/summary.md
