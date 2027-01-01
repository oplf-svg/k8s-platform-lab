"""What starts the cluster, with one that is only pretended."""

import pathlib
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from pretended import ROOT, Pretended  # noqa: E402


class Cluster(Pretended):
    """The cluster and what is put into it."""
    script = "cluster.sh"
    programs = {"curl": r"""#!/bin/sh
echo "curl $*" >> "$PLACE/asked"
file="$*"; file="${file#*--output }"; file="${file%% *}"
case "$*" in
  *"/status/up") printf '{"data":{"result":[{"metric":{"job":"front"},"value":[1,"1"]},{"metric":{"job":"rollouts"},"value":[1,"%s"]}]}}' "${UP:-1}" ;;
  *kind-linux-amd64*) printf '#!/bin/sh\necho "kind $*" >> "$PLACE/asked"\n[ "$FAILS" != kind ]\n' > "$file" ;;
  *raw.githubusercontent.com*)
    echo "part: ${file#build/policy-}" > "$file"
    case "$file" in */policy-webhook.yaml) for _ in $(seq "${WEBHOOKS:-1}"); do echo "image: ko://github.com/sigstore/policy-controller/cmd/webhook" >> "$file"; done ;; esac ;;
  *install.yaml*) for _ in $(seq "${TIMES:-1}"); do echo "image: quay.io/argoproj/argo-rollouts:$VERSION"; done > "$file" ;;
  *) exit 9 ;;
esac
[ "$FAILS" != get ]
""", "sha256sum": r"""#!/bin/sh
echo "sha256sum $* $(cat)" >> "$PLACE/asked"
[ "$(grep -c '^sha256sum' "$PLACE/asked")" -ne "${WRONG:-0}" ]
""", "docker": r"""#!/bin/sh
echo "docker $*" >> "$PLACE/asked"
case "$*" in *"--filename -"* | *"/dev/stdin"*) cat > "$PLACE/put-in" ; cat "$PLACE/put-in" >> "$PLACE/all" ;; esac
case "$*" in *"$STOPS"*) [ -z "$STOPS" ] ;; esac
"""}

    def more(self, place):
        shutil.copy(ROOT / ".github" / "parts.env", place / ".github" / "parts.env")
        for part in ("k8s", "standin", "front", "realapp"):
            (place / part).mkdir()
        shutil.copy(ROOT / ".github" / "policy-controller.sha256", place / ".github" / "policy-controller.sha256")
        # The real one is tried in test_scripts.py. This one keeps the file that it would put into the cluster.
        (place / ".github" / "scripts" / "signature.sh").write_text('echo "signature $1" >> "$PLACE/asked"\ncp build/policy-controller.yaml "${KEPT:-$PLACE/controller}"\n[ "$FAILS" != signature ]\n')
        self.parts = dict(line.split("=", 1) for line in (ROOT / ".github" / "parts.env").read_text().splitlines() if line and not line.startswith("#"))

    def done(self, *words, files=(), **settings):
        parts = dict(line.split("=", 1) for line in (ROOT / ".github" / "parts.env").read_text().splitlines() if line and not line.startswith("#"))
        # What is set on the machine that runs the tests does not count.
        settings.setdefault("LAB", "")
        return super().done(*words, files=files, VERSION=parts["ROLLOUTS_VERSION"], **settings)

    def test_all_of_it_is_put_in(self):
        self.right("errors", "good")
        sums = [line for line in self.asked if line.startswith("sha256sum")]
        self.assertEqual(sums, [f"sha256sum --check --strict --quiet {self.parts[name]}  build/{file}" for name, file in (("KIND_SHA256", "kind"), ("ROLLOUTS_SHA256", "rollouts.yaml"))])
        self.assertTrue(any(line.startswith(f"kind create cluster --image {self.parts['NODE_IMAGE']} ") for line in self.asked))
        # The controller by its fingerprint, and every release into the walker's list, in this order.
        self.assertEqual(self.put_in, f"image: quay.io/argoproj/argo-rollouts@{self.parts['ROLLOUTS_DIGEST']}\nerrors\ngood\n")

    def test_a_file_that_is_another_one(self):
        for number in (1, 2):
            self.red("", "errors", WRONG=number)
            # Nothing of it is started.
            self.assertFalse(any(line.startswith(("kind", "docker")) for line in self.asked))

    def test_a_file_that_does_not_come(self):
        self.red("", "errors", FAILS="get")
        self.assertFalse(any(line.startswith(("kind", "docker")) for line in self.asked))

    def test_the_image_of_the_controller_is_not_there_once(self):
        for times in (0, 2):
            self.red("The image of Argo Rollouts was not found once.\n", "errors", TIMES=times)

    def test_a_part_of_it_fails(self):
        self.red("", "errors", FAILS="kind")
        self.assertFalse(any(line.startswith("docker") for line in self.asked))
        for part in ("apply --server-side", "rollout status deployment/argo-rollouts", "cp --quiet front", "apply --filename /repo/k8s/base/namespace.yaml", "create configmap releases",
                     "apply --kustomize /repo/k8s/clouds/kind", "rollout status deployment/front", "rollout status deployment/prometheus", "wait --for=jsonpath", "label namespace argo-rollouts"):
            self.red("", "errors", STOPS=part)
            self.assertIn(part, self.asked[-1])

    def test_the_numbers_are_never_read(self):
        self.red("Prometheus does not read both: front\n", "errors", UP="0")

    def at(self, part):
        """Where in what was asked it stands, and that it stands there once."""
        there = [number for number, line in enumerate(self.asked) if part in line]
        self.assertEqual(len(there), 1, part)
        return there[0]

    def started(self):
        return [line for line in self.asked if line.startswith(("kind", "docker", "signature"))]

    def test_the_program_of_webhook_platform(self):
        # What looks at the signature: every file of the list with its fingerprint, and the image by its fingerprint.
        policy = [line.split() for line in (ROOT / ".github" / "policy-controller.sha256").read_text().splitlines()]
        self.right("good", LAB="k8s/real")
        sums = [line for line in self.asked if line.startswith("sha256sum") and "/policy-" in line]
        self.assertEqual(sums, [f"sha256sum --check --strict --quiet {fingerprint}  build/policy-{name}" for fingerprint, name in policy])
        # It is there before the database, and the tables are there before the program.
        order = [self.at(part) for part in ("signature on", "apply --filename /repo/k8s/real/settings.yaml", "condition=complete", "apply --kustomize /repo/k8s/real")]
        self.assertEqual(order, sorted(order))

    def test_the_file_of_the_controller_that_is_put_in(self):
        policy = [line.split()[1] for line in (ROOT / ".github" / "policy-controller.sha256").read_text().splitlines()]
        with tempfile.TemporaryDirectory() as folder:
            kept = pathlib.Path(folder) / "controller"
            # The folder of the script is gone after the run, so the stand-in for signature.sh is asked to put a copy here.
            self.right("good", LAB="k8s/real", KEPT=kept)
            text = kept.read_text()
        self.assertEqual([line.removeprefix("part: ") for line in text.splitlines() if line.startswith("part: ")], policy)
        self.assertEqual([line for line in text.splitlines() if line.startswith("image: ")],
                         [f"image: ghcr.io/sigstore/policy-controller/policy-controller@{self.parts['POLICY_DIGEST']}"])

    def test_the_stand_in_has_no_signature(self):
        self.right("good")
        self.assertFalse([line for line in self.asked if "signature" in line or "policy-" in line or "postgres" in line])

    def test_a_file_of_the_controller_that_is_another_one(self):
        self.red("", "good", LAB="k8s/real", WRONG=3)
        self.assertEqual(self.started(), [])

    def test_the_image_that_looks_at_signatures_is_not_there_once(self):
        for times in (0, 2):
            self.red("The image of policy-controller was not found once.\n", "good", LAB="k8s/real", WEBHOOKS=times)
            self.assertEqual(self.started(), [])

    def test_without_the_signature_or_the_tables_no_program(self):
        for settings in ({"FAILS": "signature"}, {"STOPS": "rollout status deployment/postgres"}, {"STOPS": "condition=complete"}):
            with self.subTest(settings):
                self.red("", "good", LAB="k8s/real", **settings)
                self.assertFalse([line for line in self.asked if "apply --kustomize" in line])

    def test_a_migration_that_fails_says_why(self):
        self.red("", "good", LAB="k8s/real", STOPS="condition=complete")
        for part in ("get pod --output wide", "logs --selector app=migrate", "logs deployment/postgres"):
            self.at(part)

    def test_no_release(self):
        self.assertEqual(self.done()[0], 2)
        self.assertEqual(self.asked, [])


if __name__ == "__main__":
    unittest.main()
