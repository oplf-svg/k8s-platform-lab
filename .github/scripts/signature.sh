#!/usr/bin/env bash
# The signature of the program of webhook-platform, looked at by the cluster itself (k8s/signature), once: when a release with
# a new pod template comes in. Not for a pod, and not for scaling or going back (when.json), which have to work without the
# registry. With "on" it puts policy-controller in, before the first pod of the program. Without a word it tries what gets
# in. With "away", while a bad release runs, it cuts the way to the registry: the release has to go back all the same, and a
# new one has to be kept out. Only for a cluster that is thrown away.
set -euo pipefail
cd "$(dirname "$0")/../.."

kube() { docker exec --interactive lab-control-plane kubectl --kubeconfig /etc/kubernetes/admin.conf "$@"; }
shop() { kube --namespace shop "$@"; }
asked() { kube create --dry-run=server --filename "/repo/k8s/signature/$1.yaml" 2>&1 | tr '\n' ' '; }
changed() { shop patch "$1" --dry-run=server --type=merge --patch "$2" 2>&1 | tr '\n' ' '; }
until_it_is() { # accepted or refused, what, the words of a refusal, and the question
  local wanted="$1" what="$2" words="$3" said="" end=$((SECONDS + ${SIGNATURE_SECONDS:-150}))
  shift 3
  while [ "$SECONDS" -lt "$end" ]; do
    if said="$("$@")"; then
      if [ "$wanted" = accepted ]; then echo "accepted: $what"; return 0; fi
    elif [ "$wanted" = refused ] && grep --quiet --extended-regexp "$words" <<< "$said"; then
      echo "refused: $what"
      echo "$said"
      return 0
    fi
    sleep 3
  done
  echo "Not $wanted: $what. The last answer: $said"
  kube --namespace cosign-system logs deployment/webhook --tail 40 || true
  exit 1
}

if [ "${1:-}" = on ]; then
  # From the side of the server, because the definitions are too long for the note that kubectl would add to them.
  kube apply --server-side --filename - < build/policy-controller.yaml > build/policy-controller.log
  # Pods, scaling and going back are not sent to it at all. The controller writes its rules into these two and leaves this.
  for kind in validatingwebhookconfiguration mutatingwebhookconfiguration; do
    kube patch "$kind" policy.sigstore.dev --type=json --patch-file /repo/k8s/signature/when.json
  done
  kube label namespace cosign-system images=known
  kube apply --filename /repo/k8s/signature/network.yaml
  if ! kube --namespace cosign-system rollout status deployment/webhook --timeout 180s; then
    # Why, before the cluster is gone.
    kube --namespace cosign-system get pod --output wide
    kube --namespace cosign-system logs deployment/webhook --tail 40
    exit 1
  fi
  kube label namespace shop policy.sigstore.dev/include=true
  # It is told what to look at only after it has started, and until then everything gets in. So first it has to refuse.
  until_it_is refused "a release before a rule allows it" "no matching policies" asked new-release
  # Right after its start it may not take a rule yet.
  applied=""
  for _ in $(seq 20); do
    if kube apply --filename /repo/k8s/signature/policy.yaml; then applied=yes && break; fi
    sleep 3
  done
  [ -n "$applied" ] || { echo "The rules were not taken."; exit 1; }
  until_it_is accepted "a release, signed by the workflow of webhook-platform" "" asked new-release
  exit 0
fi

mkdir -p build/public
other="another-signer.*no matching CertificateIdentity"

if [ "${1:-}" = away ]; then
  phase() { shop get rollout standin --output 'jsonpath={.status.phase}'; }
  of() { shop get rollout standin --output "jsonpath={.status.$1}"; }
  let_in() {
    new="$(of currentPodHash)" && old="$(of stableRS)" && [ "$new" != "$old" ] \
      && [ -n "$(shop get replicaset --selector "rollouts-pod-template-hash=$new" --output name)" ]
  }
  gone_back() { # all of the old release is ready again, and nothing of the new one is left
    [ "$(phase)" = Degraded ] \
      && [ "$(shop get replicaset "standin-$old" --output 'jsonpath={.status.readyReplicas}')" = "$(shop get rollout standin --output 'jsonpath={.spec.replicas}')" ] \
      && [ "$(shop get replicaset "standin-$new" --output 'jsonpath={.status.replicas}')" = 0 ]
  }
  wait_until() { # what, the test
    local end=$((SECONDS + ${SIGNATURE_SECONDS:-100}))
    while [ "$SECONDS" -lt "$end" ]; do
      if "$2"; then echo "$(date -u +%T) $1"; return 0; fi
      sleep 1
    done
    echo "It was still not so: $1"
    exit 1
  }
  wait_until "the bad release was let in" let_in
  # The controller has just asked the registry for this release, and its connection may outlive the cut. So while it goes
  # back, a rule that names another signer is on as well: whatever of the program reaches the controller is refused then.
  kube apply --filename /repo/k8s/signature/another-signer.yaml
  until_it_is refused "a new release, under a rule that names another signer" "$other" asked new-release
  kube --namespace cosign-system delete networkpolicy registry-and-trust
  cut=$SECONDS
  [ "$(phase)" != Degraded ] || { echo "The release had gone back before the registry was cut, so nothing was tried."; exit 1; }
  wait_until "it went back, with the registry cut" gone_back
  kube delete --filename /repo/k8s/signature/another-signer.yaml
  # A connection that is open may stay open through a new wall. The program that asks the registry closes one that was not
  # used for 90 seconds (go-containerregistry), so a new release is not asked for before that is over.
  while [ "$SECONDS" -lt $((cut + ${SIGNATURE_IDLE:-100})) ]; do sleep 5; done
  # A release that is refused because nobody answers looks like one that is refused because the registry does not. So first
  # and last, one that needs no registry has to get in.
  until_it_is accepted "another image, with the registry cut" "" asked another-image
  until_it_is refused "a new release, with the registry cut" "deadline exceeded|i/o timeout|handshake timeout|Client\.Timeout" asked new-release
  until_it_is accepted "another image, still" "" asked another-image
  kube apply --filename /repo/k8s/signature/network.yaml
  until_it_is accepted "a new release, with the registry back" "" asked new-release
  echo "- **without the registry**: a bad release that had been let in went back, and a new one was refused." >> build/public/summary.md
  exit 0
fi

old="replicaset/standin-$(shop get rollout standin --output 'jsonpath={.status.stableRS}')"
until_it_is accepted "a new release" "" asked new-release
kube apply --filename /repo/k8s/signature/another-signer.yaml
until_it_is refused "a new release, under a rule that names another signer" "$other" asked new-release
# Under the same rule: what was let in before is scaled without a look, a changed template is looked at, and a pod is not.
until_it_is accepted "more pods of what runs, which is how it goes back" "" changed "$old" '{"spec":{"replicas":11}}'
until_it_is refused "a changed template of what runs" "$other" changed "$old" '{"spec":{"template":{"metadata":{"annotations":{"signature-try":"changed"}}}}}'
until_it_is accepted "a pod made by hand, which only the list holds" "" asked pod
kube delete --filename /repo/k8s/signature/another-signer.yaml
until_it_is accepted "a new release, without that rule" "" asked new-release

echo "- **signature of the program**: looked at when a release comes in, refused under a rule that names another signer, and not looked at for scaling what runs." >> build/public/summary.md
