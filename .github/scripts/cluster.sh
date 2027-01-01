#!/usr/bin/env bash
# Starts a cluster in this machine and puts in what the releases need. Meant for CI: it wants Linux on x86, and Docker.
# Words after it are the list of releases that the walker of this cluster walks through.
set -euo pipefail
cd "$(dirname "$0")/../.."
source .github/parts.env
# Which folder of k8s is put into the cluster. k8s/real is the same with the program of webhook-platform.
lab="${LAB:-k8s/clouds/kind}"
[ $# -gt 0 ] || { echo "Which releases?"; exit 2; }
mkdir -p build

get() { # address, fingerprint, file
  # Asked again when the server has trouble, because that says nothing about a release. What comes has to have its fingerprint.
  curl --fail --silent --show-error --location --proto '=https' --proto-redir '=https' --retry 6 --max-time 180 --output "$3" "$1"
  echo "$2  $3" | sha256sum --check --strict --quiet
}
kube() { docker exec --interactive lab-control-plane kubectl --kubeconfig /etc/kubernetes/admin.conf "$@"; }

get "https://github.com/kubernetes-sigs/kind/releases/download/$KIND_VERSION/kind-linux-amd64" "$KIND_SHA256" build/kind
get "https://github.com/argoproj/argo-rollouts/releases/download/$ROLLOUTS_VERSION/install.yaml" "$ROLLOUTS_SHA256" build/rollouts.yaml
chmod +x build/kind
if [ "$lab" = k8s/real ]; then
  # What looks at the signature of the program, as the files of one commit, with its image named by fingerprint.
  : > build/policy-controller.yaml
  while read -r sum name; do
    get "https://raw.githubusercontent.com/sigstore/policy-controller/$POLICY_COMMIT/config/$name" "$sum" "build/policy-$name"
    { cat "build/policy-$name"; printf '\n---\n'; } >> build/policy-controller.yaml
  done < .github/policy-controller.sha256
  sed "s|image: ko://github.com/sigstore/policy-controller/cmd/webhook$|image: ghcr.io/sigstore/policy-controller/policy-controller@$POLICY_DIGEST|" build/policy-controller.yaml > build/policy-pinned.yaml
  [ "$(grep --count "image: ghcr.io/sigstore/policy-controller/policy-controller@$POLICY_DIGEST" build/policy-pinned.yaml)" = 1 ] || { echo "The image of policy-controller was not found once."; exit 1; }
  mv build/policy-pinned.yaml build/policy-controller.yaml
fi

# kubectl is the one inside of the machine image. The one of the CI machine is too new for this cluster.
build/kind create cluster --image "$NODE_IMAGE" --config k8s/clouds/kind/cluster.yaml --wait 180s
kube version

# The file names its image by tag. What runs here is named by its fingerprint.
image=quay.io/argoproj/argo-rollouts
sed "s|$image:$ROLLOUTS_VERSION|$image@$ROLLOUTS_DIGEST|" build/rollouts.yaml > build/rollouts-pinned.yaml
[ "$(grep --count "image: $image@$ROLLOUTS_DIGEST" build/rollouts-pinned.yaml)" = 1 ] || { echo "The image of Argo Rollouts was not found once."; exit 1; }
kube create namespace argo-rollouts
# Only images from the list, here too: k8s/walls.
kube label namespace argo-rollouts images=known
# From the side of the server, because the definitions are too long for the note that kubectl would add to them.
kube apply --server-side --namespace argo-rollouts --filename - < build/rollouts-pinned.yaml > build/rollouts.log
kube --namespace argo-rollouts rollout status deployment/argo-rollouts --timeout 180s

docker exec lab-control-plane mkdir -p /repo
for part in k8s standin front realapp; do docker cp --quiet "$part" "lab-control-plane:/repo/$part"; done
# The program takes a secret only with this in front (realapp/kustomization.yaml). Only the copy in the cluster gets it.
docker exec lab-control-plane sed -i 's/"secrets": \["/&whsec_/' /repo/realapp/feeds.json /repo/realapp/refusesfeeds.json
# First the list, so that the walker finds it. On a cloud the merged one is there.
kube apply --filename /repo/k8s/base/namespace.yaml
printf '%s\n' "$@" | kube --namespace shop create configmap releases --from-file releases.txt=/dev/stdin
if [ "$lab" = k8s/real ]; then
  # Before the first pod of the program, which is the one that makes the tables: the cluster looks at its signature.
  bash .github/scripts/signature.sh on
  # First the database and its tables. Without them no pod becomes ready, and the first release would be given up after 120
  # seconds, with nothing to go back to.
  kube apply --filename /repo/k8s/real/settings.yaml --filename /repo/k8s/real/database.yaml
  kube --namespace shop rollout status deployment/postgres --timeout 180s
  if ! kube --namespace shop wait --for=condition=complete --timeout=240s job/migrate; then
    # Why, before the cluster is gone.
    kube --namespace shop get pod --output wide
    kube --namespace shop logs --selector app=migrate --prefix --tail 40
    kube --namespace shop logs deployment/postgres --tail 40
    exit 1
  fi
fi
kube apply --kustomize "/repo/$lab"
for part in front prometheus; do kube --namespace shop rollout status "deployment/$part" --timeout 240s; done
kube --namespace shop wait --for=jsonpath='{.status.phase}'=Healthy --timeout=240s rollout/standin

# The gate decides by what Prometheus reads, and nothing read looks like a bad release. So first it has to read both.
read_by_prometheus() {
  curl --fail --silent --max-time 10 http://127.0.0.1:30080/status/up \
    | jq --raw-output '[.data.result[] | select(.value[1] == "1") | .metric.job] | sort | join(" ")'
}
for _ in $(seq 45); do
  if [ "$(read_by_prometheus || true)" = "front rollouts" ]; then exit 0; fi
  sleep 2
done
echo "Prometheus does not read both: $(read_by_prometheus || true)"
kube --namespace shop logs deployment/prometheus --tail 30
exit 1
