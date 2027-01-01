"""A script that a workflow starts is red when one of its parts is red, whatever comes after it."""

import os
import pathlib
import re
import shutil
import subprocess
import tempfile
import unittest

SCRIPTS = pathlib.Path(__file__).resolve().parent.parent / ".github" / "scripts"
# It writes down that it was asked, and the one that FAIL names by its number fails.
ASKED = """#!/bin/sh
echo "$(basename "$0")${*:+ }$*${LAB:+ in $LAB}${BREAK:+ while $BREAK}${GITHUB_RUN_ATTEMPT:+ at try $GITHUB_RUN_ATTEMPT}" >> "$LOG"
case "$(basename "$0")" in git) echo "$TREE" ;; python3) echo "python3 said something" ;; esac
[ "$(grep -c . "$LOG")" -ne "$FAIL" ]
"""


class Red(unittest.TestCase):
    def asked(self, script, *words, fail=0, others=()):
        """The real script in a folder of its own. All that it asks for only writes down that it was asked."""
        with tempfile.TemporaryDirectory() as folder:
            place = pathlib.Path(folder)
            (place / ".github" / "scripts").mkdir(parents=True)
            (place / "bin").mkdir()
            (place / "build" / "public").mkdir(parents=True)
            (place / "build" / "public" / "summary.md").write_text("what was seen\n")
            shutil.copy(SCRIPTS / script, place / ".github" / "scripts" / script)
            for file in [place / "bin" / name for name in ("python3", "git")] + [place / ".github" / "scripts" / name for name in others]:
                file.write_text(ASKED)
                file.chmod(0o755)
            done = subprocess.run(["bash", str(place / ".github" / "scripts" / script), *words], cwd="/", capture_output=True, text=True,
                                  env={**os.environ, "PATH": f"{place / 'bin'}:{os.environ['PATH']}", "LOG": str(place / "log"), "FAIL": str(fail),
                                       "GITHUB_STEP_SUMMARY": str(place / "page"), "GITHUB_RUN_ATTEMPT": "2", "CI": "true",
                                       "TREE": place.name})
            # Every part is told which try it is, because the sum has to know it.
            log = (place / "log").read_text().splitlines()
            self.assertEqual([line for line in log if not line.endswith(" at try 2")], [])
            # Nobody can know the tree without having asked for it.
            log = [line.removesuffix(" at try 2").replace(place.name, "THE TREE") for line in log]
            self.tree = place / "build" / "public" / "tree.txt"
            self.tree = self.tree.read_text().replace(place.name, "THE TREE") if self.tree.exists() else ""
            program = place / "build" / "public" / "program.txt"
            self.program = program.read_text() if program.exists() else ""
            page = (place / "page").read_text() if (place / "page").exists() else ""
        return done.returncode, log, page

    def red_at_each(self, script, *words, others=(), all_of_it):
        code, log, page = self.asked(script, *words, others=others)
        self.assertEqual((code, log), (0, all_of_it))
        for number in range(1, len(all_of_it) + 1):
            with self.subTest(all_of_it[number - 1]):
                code, log, page = self.asked(script, *words, fail=number, others=others)
                self.assertNotEqual(code, 0)
                # Nothing after it is done.
                self.assertEqual(log, all_of_it[:number])
        return page

    def test_the_tests(self):
        self.red_at_each("tests.sh", all_of_it=["python3 -W error -m unittest discover --start-directory tests --verbose", "python3 tests/wrong.py"])

    def test_a_job(self):
        others = ("cluster.sh", "cannot.sh", "walls.sh", "releases.sh")
        tree = "git rev-parse HEAD^{tree}"
        page = self.red_at_each("job.sh", "cannot", "walls", "good", "errors", others=others, all_of_it=[
            tree, "cluster.sh good errors", "cannot.sh", "walls.sh", "releases.sh good errors while .github/scripts/break.sh"])
        # What was counted is on the page also then.
        self.assertEqual(page, "what was seen\n")
        self.red_at_each("job.sh", "run-07", "few", others=others, all_of_it=[tree, "cluster.sh few", "releases.sh few while .github/scripts/break.sh"])
        self.red_at_each("job.sh", "walls", "few", others=others, all_of_it=[tree, "cluster.sh few", "walls.sh", "releases.sh few while .github/scripts/break.sh"])
        # Which files these are stands beside what is left behind, and a repetition tries the same things.
        self.assertEqual(self.tree, "THE TREE\n")
        code, log, page = self.asked("job.sh", "run-07", "cannot", "walls", "few", "slow", others=others)
        self.assertEqual(log, [tree, "cluster.sh few slow", "cannot.sh", "walls.sh", "releases.sh few slow while .github/scripts/break.sh"])
        # With the program of webhook-platform another cluster, and the page says so.
        page = self.red_at_each("job.sh", "run-07", "real", "good", "refuses", others=(*others, "signature.sh", "database-walls.sh"), all_of_it=[
            tree, "cluster.sh good refuses in k8s/real", "signature.sh", "database-walls.sh", "releases.sh good refuses while .github/scripts/break.sh"])
        self.assertEqual(page, "what was seen\nThe next releases are of the program of webhook-platform.\n")
        self.assertEqual(self.program, "real\n")

    def test_the_sum(self):
        self.red_at_each("together.sh", "20", all_of_it=["git rev-parse HEAD^{tree}", "python3 count/many.py build/all 20 THE TREE"])
        # What it says is on the page, also when it is red.
        for fail in (0, 2):
            self.assertEqual(self.asked("together.sh", "20", fail=fail)[2], "python3 said something\n")
        self.assertEqual(self.asked("together.sh")[1][1], "python3 count/many.py build/all 1 THE TREE")
        # An empty word is not one time.
        self.assertEqual(self.asked("together.sh", "")[1][1], "python3 count/many.py build/all  THE TREE")


class Cause(unittest.TestCase):
    """"dies" has to die of the file that is not there. A pod that never gets ready for another reason looks the same from outside."""

    def asked(self, said, seconds="1"):
        with tempfile.TemporaryDirectory() as folder:
            place = pathlib.Path(folder)
            docker = place / "docker"
            docker.write_text('#!/bin/sh\ncase "$*" in\n  *"get pod"*) echo pod/one ;;\n  *"logs pod/one --container standin"*) printf "%s\\n" "$SAID" ;;\n'
                              '  *"logs --selector"*) : ;;\n  *) exit 1 ;;\nesac\n')
            docker.chmod(0o755)
            done = subprocess.run(["bash", str(SCRIPTS / "cause.sh"), str(place / "cause"), seconds], capture_output=True, text=True,
                                  env={**os.environ, "PATH": f"{place}:{os.environ['PATH']}", "SAID": said})
            return done.returncode, (place / "cause").read_text() if (place / "cause").exists() else None

    def test_the_missing_file(self):
        line = "Unhandled exception. System.IO.FileNotFoundException: Could not find file '/etc/feeds/diesfeeds.json'."
        self.assertEqual(self.asked(f"before\n{line}\nafter"), (0, line + "\n"))

    def test_any_other_end(self):
        for said in ("", "Unhandled exception. PLATFORM_DATABASE is not set.", "Could not find file '/etc/feeds/feeds.json'."):
            self.assertEqual(self.asked(said), (1, None), said)

    def test_it_is_asked_while_the_release_is_tried(self):
        script = (SCRIPTS / "releases.sh").read_text()
        self.assertIn('if [ "$name" = dies ] && [ -f "$out/program.txt" ]; then\n    bash .github/scripts/cause.sh "$out/$name.cause.txt" &\n    cause=$!\n', script)
        self.assertLess(script.index("python3 clients/clients.py"), script.index('if [ -n "$cause" ]; then wait "$cause" || failed+=("$name, for its cause"); fi'))


class Signature(unittest.TestCase):
    """signature.sh, against a cluster that answers as it is told to."""

    CLUSTER = r"""#!/bin/sh
looked() { echo "denied: failed policy: another-signer: no matching CertificateIdentity found"; exit 1; }
other() { [ -f "$STATE/other" ] && [ "$SEES" != no-signer ]; }
cut() { [ -f "$STATE/cut" ]; }
case "$*" in
  *"create --dry-run=server"*new-release.yaml*)
    if other; then looked; fi
    if cut && [ "$SEES" != no-cut ]; then echo "$CUT"; exit 1; fi ;;
  *"create --dry-run=server"*another-image.yaml*) if cut && [ "$SEES" = hung ]; then echo "$CUT"; exit 1; fi ;;
  *"create --dry-run=server"*pod.yaml*) if other && [ "$SEES" = pods-looked ]; then looked; fi ;;
  *'"replicas":11'*) if other && [ "$SEES" = scaling-looked ]; then looked; fi ;;
  *'"template"'*) if other; then looked; fi ;;
  *"apply"*another-signer*) : > "$STATE/other" ;;
  *"delete"*another-signer*) rm "$STATE/other" ;;
  *"delete networkpolicy registry-and-trust"*) : > "$STATE/cut" ;;
  *"apply"*network.yaml*) rm -f "$STATE/cut" ;;
  *"{.status.currentPodHash}"*) printf new ;;
  *"{.status.stableRS}"*) printf old ;;
  *"{.status.phase}"*) if [ -f "$STATE/asked" ] || [ "$SEES" = early ]; then printf Degraded; else : > "$STATE/asked"; printf Progressing; fi ;;
  *"get replicaset --selector"*) echo replicaset/standin-new ;;
  *"{.status.readyReplicas}"*) if [ "$SEES" = stuck ] || { [ "$SEES" = looked-at-going-back ] && other; }; then printf 9; else printf 10; fi ;;
  *"{.spec.replicas}"*) printf 10 ;;
  *"{.status.replicas}"*) if [ "$SEES" = stays ]; then printf 1; else printf 0; fi ;;
esac
"""
    HUNG = "Internal error occurred: failed calling webhook: context deadline exceeded"

    def asked(self, *words, sees="all", cut=HUNG):
        with tempfile.TemporaryDirectory() as folder:
            place = pathlib.Path(folder)
            (place / ".github" / "scripts").mkdir(parents=True)
            shutil.copy(SCRIPTS / "signature.sh", place / ".github" / "scripts")
            for name, body in (("docker", self.CLUSTER), ("sleep", "#!/bin/sh\n")):
                (place / name).write_text(body)
                (place / name).chmod(0o755)
            done = subprocess.run(["bash", str(place / ".github" / "scripts" / "signature.sh"), *words], capture_output=True, text=True, timeout=60,
                                  env={**os.environ, "PATH": f"{place}:{os.environ['PATH']}", "STATE": str(place), "SEES": sees, "CUT": cut,
                                       "SIGNATURE_SECONDS": "1", "SIGNATURE_IDLE": "0"})
            page = place / "build" / "public" / "summary.md"
            return done.returncode, page.exists()

    def test_all_as_it_has_to_be(self):
        self.assertEqual(self.asked(), (0, True))
        self.assertEqual(self.asked("away"), (0, True))

    def test_what_is_looked_at_and_what_is_not(self):
        for sees in ("no-signer", "pods-looked", "scaling-looked"):
            self.assertEqual(self.asked(sees=sees), (1, False), sees)

    def test_without_the_registry(self):
        # It went back before the cut, not all of the old one is there, the new one stays, a new one gets in, nobody answers.
        for sees in ("early", "stuck", "stays", "no-cut", "hung", "looked-at-going-back", "no-signer"):
            self.assertEqual(self.asked("away", sees=sees), (1, False), sees)

    def test_refused_for_another_reason_is_not_enough(self):
        self.assertEqual(self.asked("away", cut="denied: violates PodSecurity"), (1, False))


class Text(unittest.TestCase):
    def test_every_script_begins_with_the_same_line(self):
        for script in sorted(SCRIPTS.glob("*.sh")):
            lines = [line for line in script.read_text().splitlines() if line and not line.startswith("#")]
            self.assertEqual(lines[0], "set -euo pipefail", script.name)
            self.assertEqual([line for line in lines if re.match(r"\s*set ", line)], ["set -euo pipefail"], script.name)

    def test_only_these_are_followed_by_or_true(self):
        there = {script.name: len(re.findall(r"\|\| (?:true|:)", script.read_text())) for script in SCRIPTS.glob("*.sh")}
        self.assertEqual({name: times for name, times in there.items() if times}, {"cluster.sh": 2, "job.sh": 1, "releases.sh": 6, "signature.sh": 1})


if __name__ == "__main__":
    unittest.main()
