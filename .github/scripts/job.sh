#!/usr/bin/env bash
# One cluster, and the releases that the words name. What was counted is on the page of the run, also if it was not right.
set -euo pipefail
cd "$(dirname "$0")/../.."
mkdir -p build/public
# Which files these are, so that runs can be put together only if they are the same.
git rev-parse 'HEAD^{tree}' > build/public/tree.txt
trap 'cat build/public/summary.md >> "${GITHUB_STEP_SUMMARY:-/dev/null}" 2> /dev/null || true' EXIT
# Which repetition it is says nothing but that.
if [[ "${1:-}" =~ ^run-[0-9]+$ ]]; then shift; fi
# With "real" the program of webhook-platform answers, in a cluster of its own, because the other words try the stand-in.
lab=()
if [ "${1:-}" = real ]; then
  shift
  lab=(LAB=k8s/real)
  # Beside what is counted, so that a release is not taken for the one of the same name with the stand-in.
  echo real > build/public/program.txt
  echo "The next releases are of the program of webhook-platform." >> build/public/summary.md
fi
tries=()
while [ "${1:-}" = cannot ] || [ "${1:-}" = walls ]; do
  tries+=("$1")
  shift
done
# The walls around its database and the look at its signature are only there with it.
if [ ${#lab[@]} -gt 0 ]; then tries+=(signature database-walls); fi
env ${lab[@]+"${lab[@]}"} bash .github/scripts/cluster.sh "$@"
# Written so that an empty list is one for an old bash too.
for one in ${tries[@]+"${tries[@]}"}; do bash ".github/scripts/$one.sh"; done
# Some releases are tried while a part of the cluster is away. Only here, where the cluster is thrown away afterwards.
BREAK=.github/scripts/break.sh bash .github/scripts/releases.sh "$@"
