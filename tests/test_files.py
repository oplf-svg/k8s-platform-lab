"""What has to stand in the files that only a cluster reads. Plain text is enough for it."""

import hashlib
import json
import pathlib
import re
import subprocess
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / ".github" / "scripts"))
import places  # noqa: E402

K8S = ROOT / "k8s"
# The program of webhook-platform and the database that it was tested with, each as its own repository names it.
PROGRAM = "ghcr.io/oplf-svg/webhook-platform@sha256:fee9de2202932d196665648d5de0f67fe64598c3e1ce0cd12758ffc1a56059e4"
DATABASE = "docker.io/library/postgres:18.7@sha256:c699303802144847d238196173655dbbecf7a96aeca1565f2b02eb671a1f0b6b"
GATE = json.loads((ROOT / "gate.json").read_text())
CLOUDS = json.loads((K8S / "clouds" / "clouds.json").read_text())


def text(*parts):
    return ROOT.joinpath(*parts).read_text()


def yaml_files(place):
    return sorted(place.rglob("*.y*ml"))


class Name(unittest.TestCase):
    def test_whose_portfolio_this_is_and_who_wrote_it(self):
        # Typed in NOTICE. Everywhere else it has to be the same.
        name = re.search(r"^Copyright 2026 (.+)$", text("NOTICE"), re.MULTILINE)[1]
        readme = text("README.md")
        self.assertEqual(readme.splitlines()[2:4], [f"Part of the public portfolio of {name}.", "[The other parts](https://github.com/oplf-svg)."])
        self.assertIn(f"\n## Who made this\n\nDirected and approved by {name}. Code, tests and texts are written by Claude, an AI agent that "
                      "proposes its changes under an identity of its own.\n", readme)

    def test_the_licence_is_the_whole_one(self):
        self.assertEqual(hashlib.sha256(ROOT.joinpath("LICENSE").read_bytes()).hexdigest(), "c71d239df91726fc519c6eb72d318ec65820627232b2f796219e87dcf35d0ab4")


class Images(unittest.TestCase):
    def test_every_image_has_its_fingerprint(self):
        found = [line.strip() for path in yaml_files(K8S) for line in path.read_text().splitlines() if re.match(r"\s*(- )?image:", line)]
        self.assertGreaterEqual(len(found), 3)
        for line in found:
            # The program has no tag that means something, only its fingerprint.
            self.assertRegex(line, r"^(- )?image: (docker\.io/[a-z0-9/]+:[A-Za-z0-9.-]+|ghcr\.io/oplf-svg/webhook-platform)@sha256:[0-9a-f]{64}$")

    def test_every_part_of_the_cluster_has_its_fingerprint(self):
        parts = dict(line.split("=", 1) for line in text(".github", "parts.env").splitlines() if line and not line.startswith("#"))
        for name in ("KIND_SHA256", "ROLLOUTS_SHA256"):
            self.assertRegex(parts[name], r"^[0-9a-f]{64}$")
        self.assertRegex(parts["NODE_IMAGE"], r"^kindest/node:v1\.35\.\d+@sha256:[0-9a-f]{64}$")
        self.assertRegex(parts["ROLLOUTS_DIGEST"], r"^sha256:[0-9a-f]{64}$")
        self.assertRegex(parts["POLICY_DIGEST"], r"^sha256:[0-9a-f]{64}$")
        self.assertRegex(parts["POLICY_COMMIT"], r"^[0-9a-f]{40}$")


class Neutral(unittest.TestCase):
    def test_no_cloud_is_named_in_what_is_the_same_everywhere(self):
        names = r"\b(aws|eks|amazon|azure|aks|microsoft|gcp|gke|google|oci|oke|oracle|ecr|acr)\b"
        for place in (K8S / "base", K8S / "walk", K8S / "walls", K8S / "list", K8S / "real", K8S / "signature", ROOT / "realapp", ROOT / "standin", ROOT / "front", ROOT / "clients", ROOT / "count"):
            for path in place.rglob("*"):
                if path.is_file() and path.suffix in (".yaml", ".yml", ".py", ".conf"):
                    self.assertIsNone(re.search(names, path.read_text(), re.IGNORECASE), path)

    def test_every_cloud_has_its_folder_and_every_folder_is_on_the_list(self):
        folders = {path.name for path in (K8S / "clouds").iterdir() if path.is_dir()}
        self.assertEqual(folders, set(CLOUDS))
        for name in CLOUDS:
            parts = re.findall(r"- \.\./\.\./([a-z]+)", text("k8s", "clouds", name, "kustomization.yaml"))
            # In CI each cluster tries a part of the list, so the scripts make it there.
            # The walls need the way to the API of the cluster, which is different on each cloud. A cloud gets both together.
            self.assertEqual(parts, ["base", "walk", "walls"] if name == "kind" else ["base", "walk", "list"], name)
            self.assertEqual("walls" in parts, (K8S / "clouds" / name / "api.yaml").exists(), name)

    def test_nothing_that_a_cloud_makes_outside_of_our_code(self):
        # It would be in no state, and it would stay after the cluster is gone.
        for path in yaml_files(K8S):
            for word in ("LoadBalancer", "PersistentVolumeClaim", "volumeClaimTemplates", "kind: Ingress", "kind: Gateway"):
                self.assertNotIn(word, path.read_text(), path)


class Gate(unittest.TestCase):
    gate = text("k8s", "base", "gate.yaml")

    def numbers(self, metric):
        part = self.gate.split(f"- name: {metric}\n")[1].split("\n    - name: ")[0]
        return part, int(re.search(r"result\[0\] <= (\d+)", part)[1]), int(re.search(r">= (\d+)\)", part)[1])

    def test_the_long_look_has_the_numbers_that_were_decided(self):
        for metric, percent in (("wrong", "wrong_percent"), ("slow", "slow_percent")):
            part, limit, least = self.numbers(metric)
            self.assertEqual((limit, least), (GATE[percent], GATE["at_least"]))
            self.assertIn(f"initialDelay: {GATE['measure_seconds']}s", part)
            # Without the first half a release that nobody asked would pass.
            self.assertIn("successCondition: len(result) == 1 && result[0] <= ", part)

    def test_the_early_look_has_them_too(self):
        for metric in ("clearly-wrong", "clearly-slow"):
            part, limit, least = self.numbers(metric)
            self.assertEqual((limit, least), (GATE["early_percent"], GATE["early_at_least"]))
            self.assertIn(f"interval: {GATE['early_every_seconds']}s", part)
            self.assertIn(f"count: {GATE['measure_seconds'] // GATE['early_every_seconds']}", part)

    def test_only_the_new_release_is_read(self):
        def counters(part):
            return re.findall(r"front_[a-z_]+\{([^}]*(?:\}\}[^}]*)*)\}", part)
        self.assertEqual(len(counters(self.gate)), 12)
        for metric, how_many in (("clearly-wrong", 3), ("clearly-slow", 2), ("wrong", 3), ("slow", 2)):
            found = counters(self.numbers(metric)[0])
            self.assertEqual(len(found), how_many)
            for labels in found:
                self.assertIn('release="{{args.release}}"', labels)

    def test_what_no_pod_answered_is_looked_at_too(self):
        part, limit, _ = self.numbers("unanswered")
        self.assertEqual(limit, GATE["unanswered_percent"])
        self.assertIn('release="front",feed=~"good|forged",status=~"5.."', part)
        self.assertIn(f"interval: {GATE['early_every_seconds']}s", part)

    def test_the_feeds_are_the_same_everywhere(self):
        names = {name: expected for name, expected in re.findall(r'"(good|forged)": (\d+)', text("clients", "clients.py"))}
        self.assertEqual(names, {"good": "202", "forged": "401"})
        self.assertIn('FEEDS = ("good", "forged")', text("front", "tally.py"))
        for name, expected in names.items():
            self.assertEqual(self.gate.count(f'feed="{name}",status!="{expected}"'), 2)

    def test_the_judge_knows_the_looks_of_the_gate(self):
        looks = set(re.findall(r"^    - name: ([a-z-]+)$", self.gate.split("  metrics:\n")[1], re.MULTILINE))
        self.assertEqual(set(re.findall(r'"([a-z-]+)"', re.search(r"^LOOKS = \{(.*)\}$", text("count", "judge.py"), re.MULTILINE)[1])), looks)

    def test_the_cluster_waits_until_the_numbers_are_read(self):
        script = text(".github", "scripts", "cluster.sh")
        jobs = sorted(re.findall(r"job_name: ([a-z]+)", text("k8s", "base", "prometheus-config.yml")))
        self.assertIn(f'= "{" ".join(jobs)}" ]; then exit 0; fi', script)
        self.assertTrue(script.rstrip().endswith("exit 1"))

    def test_a_failure_condition_alone_would_let_nothing_pass_as_good(self):
        self.assertNotIn("failureCondition", self.gate)
        self.assertNotIn("vector(0)", self.gate)

    def test_the_limit_for_slow_is_the_one_of_the_program(self):
        for path, name in (("front/tally.py", "SLOW_FROM"), ("count/count.py", "SLOW_FROM")):
            self.assertEqual(float(re.search(rf"^{name} = ([\d.]+)$", text(path), re.MULTILINE)[1]), GATE["slow_seconds"])


class Release(unittest.TestCase):
    rollout = text("k8s", "base", "rollout.yaml")

    def test_a_release_that_is_never_ready_goes_away(self):
        self.assertIn("progressDeadlineAbort: true", self.rollout)
        self.assertIn(f"progressDeadlineSeconds: {GATE['ready_seconds']}\n", self.rollout)

    def test_it_begins_with_one_pod_of_ten_and_is_looked_at_each_time(self):
        self.assertIn("replicas: 10\n", self.rollout)
        steps = re.findall(r"- (setWeight: \d+|analysis:)", self.rollout)
        self.assertEqual(steps[:2], ["setWeight: 10", "analysis:"])
        self.assertEqual(steps[1::2], ["analysis:"] * (len(steps) // 2))
        self.assertEqual(self.rollout.count("podTemplateHashValue: Latest"), steps.count("analysis:"))

    def test_the_two_settings_stand_where_the_scripts_change_them(self):
        env = self.rollout.split("          env:\n")[1]
        self.assertEqual(re.findall(r"- name: ([A-Z]+)", env), ["NOTE", "FAIL", "RELEASE"])
        self.assertIn("fieldPath: metadata.labels['rollouts-pod-template-hash']", env)

    def test_the_counting_has_no_right_in_the_cluster(self):
        # What looks at the cluster afterwards only reads, and only where the cluster is on the same machine.
        script = text(".github", "scripts", "releases.sh")
        for word in ("patch", "apply", "delete", "create", "edit", "scale", "replace", "annotate"):
            self.assertNotIn(f"kubectl {word}", script)
            self.assertIsNone(re.search(rf"--namespace shop[^\n]*\n? +{word} ", script), word)

    def test_every_release_is_tried_once(self):
        def lists(*words, code=0):
            done = subprocess.run(["bash", str(ROOT / ".github" / "scripts" / "list.sh"), *words], capture_output=True, text=True)
            self.assertEqual(done.returncode, code, (words, done.stdout, done.stderr))
            return json.loads(re.fullmatch(r"words=(\[.*\])\n", done.stdout)[1]) if code == 0 else done.stdout
        scenarios = re.search(r"^SCENARIOS = \{(.*?)\}$", text("count", "judge.py"), re.MULTILINE | re.DOTALL)[1]
        once = lists()
        # A pull request asks for one of each. More is only asked for by hand.
        self.assertIn('run: bash .github/scripts/list.sh >> "$GITHUB_OUTPUT"\n', text(".github", "workflows", "ci.yml"))
        self.assertEqual(lists("1"), once)
        for nonsense in ("", "0", "x", "-1", "100", "2; id", "2 3", "02"):
            self.assertEqual(lists(nonsense, code=2), "", nonsense)
        real = [words.split()[1:] for words in once if words.startswith("real ")]
        tried = [word for words in once if not words.startswith("real ") for word in words.split()]
        # With the program of webhook-platform only what a setting can do to it, each once.
        many = re.search(r'^REAL = \((.*)\)$', text("count", "many.py"), re.MULTILINE)[1]
        self.assertEqual(real, [re.findall(r'"([a-z-]+)"', many)])
        refused = {"cannot", "walls"}
        for repeat in (2, 20):
            many = lists(str(repeat))
            # No two jobs with the same name, and each repetition has all of them.
            self.assertEqual((len(set(many)), len(many)), (len(once) * repeat, len(once) * repeat))
            numbers = {words.split(" ", 1)[0] for words in many}
            self.assertEqual(numbers, {f"run-{n:0{len(str(repeat))}d}" for n in range(1, repeat + 1)})
            for number in numbers:
                self.assertEqual([words.split(" ", 1)[1] for words in many if words.startswith(f"{number} ")], once)
        # These are no releases. They try what has to be refused, and once is enough.
        self.assertEqual([tried.count(one) for one in sorted(refused)], [1, 1])
        self.assertEqual(sorted(word for word in tried if word not in refused), sorted(re.findall(r'"([a-z-]+)":', scenarios)))
        known = set(re.findall(r"^    ([a-z| -]+)\) echo \d+ ;;$", text(".github", "scripts", "releases.sh"), re.MULTILINE))
        self.assertEqual({word for words in known for word in words.split(" | ")}, set(tried) - refused)

    def test_the_clients_send_as_fast_as_the_numbers_say(self):
        script = text(".github", "scripts", "releases.sh")
        self.assertRegex(script, rf'  rate={GATE["rate"]}\n  if \[ "\$name" = unasked \]; then rate=\d; fi\n')
        self.assertIn('--seconds "$long" --rate "$rate" ', script)

    def test_the_release_that_hardly_anybody_asks_is_asked_by_somebody(self):
        # Until the long look. One request of ten reaches the one new pod of ten, by chance.
        asked = int(re.search(r"= unasked \]; then rate=(\d+); fi", text(".github", "scripts", "releases.sh"))[1]) * GATE["measure_seconds"]
        # That none reaches it happens less than once in a million runs. With twice its share it still cannot be measured.
        self.assertLess(0.9 ** asked, 1e-6)
        self.assertLess(0.2 * asked, GATE["early_at_least"])

    def test_only_these_releases_take_a_part_away_and_only_in_ci(self):
        self.assertEqual(re.findall(r"^  ([a-z]+)\)$", text(".github", "scripts", "break.sh"), re.MULTILINE), ["blind", "restarted", "interrupted", "refuses"])
        self.assertIn("BREAK=.github/scripts/break.sh bash .github/scripts/releases.sh", text(".github", "scripts", "job.sh"))
        self.assertNotIn("break.sh", text(".github", "scripts", "releases.sh"))

    def test_every_pod_gives_up_its_rights(self):
        for path in (K8S / "base" / name for name in ("rollout.yaml", "front.yaml", "prometheus.yaml")):
            for word in ("runAsNonRoot: true", "type: RuntimeDefault", "allowPrivilegeEscalation: false", "readOnlyRootFilesystem: true", "drop: [ALL]"):
                self.assertIn(word, path.read_text(), path)
            self.assertIn("automountServiceAccountToken: false", path.read_text(), path)

    def test_nothing_of_ours_has_a_right_in_the_cluster(self):
        for path in yaml_files(K8S / "base"):
            for word in ("kind: Role", "kind: ClusterRole", "kind: ServiceAccount", "serviceAccountName"):
                self.assertNotIn(word, path.read_text(), path)


class RealProgram(unittest.TestCase):
    """The program of webhook-platform instead of the stand-in, in the same Rollout, so that the gate, the walker, the walls
    and the counting stay what they are."""

    program, database = text("k8s", "real", "program.yaml"), text("k8s", "real", "database.yaml")
    network = text("k8s", "real", "network.yaml")

    def test_it_is_put_on_what_runs_in_ci_anyway(self):
        overlay = text("k8s", "real", "kustomization.yaml")
        self.assertIn("  - ../clouds/kind\n  - ../../realapp\n", overlay)
        self.assertIn("      kind: Rollout\n      name: standin\n", overlay)

    def test_the_program_and_its_database_are_these(self):
        self.assertEqual(re.findall(r"image: (.*)$", self.program, re.MULTILINE), ["docker.io/library/python:3.14.9-slim-trixie@sha256:35caba83af2fe6da9a5d922f9b0156f21d1246a48278c58a08bd253303ba42e8", PROGRAM])
        self.assertEqual(re.findall(r"image: (.*)$", self.database, re.MULTILINE), [DATABASE, PROGRAM])

    def test_a_release_changes_only_which_feeds_file_it_reads(self):
        # The walker may change NOTE and FAIL, in the one container, and nothing else (k8s/walk/policy.yaml).
        program = self.program.split("path: /spec/template/spec/containers/0\n")[1].split("\n- op: ")[0]
        self.assertEqual(re.findall(r"- name: (NOTE|FAIL|RELEASE|[A-Z_]{5,})$", program, re.MULTILINE), ["NOTE", "FAIL", "RELEASE"])
        self.assertIn('args: [/app/api/Platform.Api.dll, "--PLATFORM_FEEDS=/etc/feeds/$(FAIL)feeds.json"]', program)
        there = {path.name for path in (ROOT / "realapp").glob("*feeds.json")}
        # A release that is good or refuses finds its file, and one that dies finds none.
        self.assertEqual(there, {"feeds.json", "refusesfeeds.json"})

    def test_the_doorman_is_beside_it_and_not_a_container_of_the_release(self):
        doorman = self.program.split("path: /spec/template/spec/initContainers\n")[1].split("\n- op: ")[0]
        self.assertIn("restartPolicy: Always\n", doorman)
        self.assertIn("fieldPath: metadata.labels['rollouts-pod-template-hash']", doorman)
        self.assertIn('- {name: PROGRAM_PORT, value: "8081"}', doorman)
        self.assertIn('ASPNETCORE_HTTP_PORTS: "8081"', text("k8s", "real", "settings.yaml"))
        self.assertIn("path: /spec/ports/0/targetPort\n  value: 8080\n", text("k8s", "real", "service.yaml"))

    def test_it_goes_on_answering_for_a_moment_when_it_is_asked_to_stop(self):
        # It stops listening at once when it is asked to (webhook-platform, docs/container.md), and it has no shell.
        self.assertIn("preStop:\n        sleep:\n          seconds: 5\n", self.program)
        grace = int(re.search(r"terminationGracePeriodSeconds\n  value: (\d+)", self.program)[1])
        self.assertGreater(grace, 5 + 25)

    def test_it_is_ready_only_when_the_doorman_passes_the_question_on(self):
        ready = self.program.split("    readinessProbe:\n")[1].split("    livenessProbe:\n")[0]
        self.assertIn("path: /health/ready\n        port: 8080\n", ready)

    def test_it_signs_in_with_a_password_setting_to_a_database_that_stays_inside(self):
        overlay = text("k8s", "real", "settings.yaml")
        self.assertIn("PLATFORM_DATABASE_SIGN_IN: password\n", overlay)
        pods = int(re.search(r"replicas: (\d+)", text("k8s", "base", "rollout.yaml"))[1]) + 2
        each = int(re.search(r"Maximum Pool Size=(\d+)", overlay)[1])
        # PostgreSQL takes 100 connections, and three are kept for its own use.
        self.assertLess(pods * each, 90)
        self.assertNotIn("emptyDir: {}", self.database)

    def test_every_pod_of_it_gives_up_its_rights(self):
        for text_ in (self.program, self.database):
            for word in ("allowPrivilegeEscalation: false", "readOnlyRootFilesystem: true", "drop: [ALL]"):
                self.assertEqual(text_.count(word), 2, word)
        self.assertEqual(self.database.count("automountServiceAccountToken: false"), 2)
        self.assertEqual(self.database.count("runAsNonRoot: true"), 2)

    def test_the_program_looks_for_the_database_where_it_is(self):
        host = re.search(r'PLATFORM_DATABASE: "Host=([a-z-]+);', text("k8s", "real", "settings.yaml"))[1]
        service = self.database.split("kind: Service\n")[1].split("\n---\n")[0]
        self.assertIn(f"  name: {host}\n", service)
        self.assertIn(f"    app: {host}\n", service)

    def test_the_database_keeps_its_data_where_it_may_write(self):
        # The image of PostgreSQL 18 keeps it below this folder, and everything else cannot be written to.
        self.assertIn("image: docker.io/library/postgres:18.", self.database)
        self.assertIn("- name: data\n              mountPath: /var/lib/postgresql\n", self.database)
        self.assertNotIn("PGDATA", self.database)

    def test_nothing_around_the_database_goes_out_to_anywhere_else(self):
        rules = [part.split("  egress:\n")[1].rstrip() for part in self.network.split("\n---\n") if "  egress:" in part]
        self.assertEqual(rules, ["    - to:\n        - podSelector:\n            matchLabels:\n              app: postgres\n"
                                 "      ports:\n        - {protocol: TCP, port: 5432}"])
        self.assertEqual(self.network.count("egress:"), 1)
        # Without one of the two in it, no rule is about its pods, and they may go everywhere.
        self.assertIn("      - {key: app, operator: In, values: [standin, migrate]}\n  policyTypes: [Egress]\n", self.network)
        for name in ("database.yaml", "settings.yaml", "program.yaml"):
            self.assertNotIn("NetworkPolicy\n", text("k8s", "real", name))

    def test_why_the_tables_could_not_be_made_is_printed(self):
        script = text(".github", "scripts", "cluster.sh")
        failed = script.split("if ! kube --namespace shop wait --for=condition=complete --timeout=240s job/migrate; then\n")[1].split("\n  fi\n")[0]
        for line in ("kube --namespace shop logs --selector app=migrate --prefix --tail 40", "kube --namespace shop logs deployment/postgres --tail 40"):
            self.assertIn(line, failed)
        self.assertTrue(failed.endswith("    exit 1"))
        # A pod that failed stays, and its lines with it.
        self.assertIn("      restartPolicy: Never\n", self.database)

    def test_what_is_said_about_the_walls_of_the_database_is_tried(self):
        said = re.findall(r"^\| (.+) \| (closed|open) \|$", text("docs", "walls.md").split("\n## Around the database\n")[1], re.MULTILINE)
        script = text(".github", "scripts", "database-walls.sh")
        self.assertEqual(len(said), 7)
        self.assertEqual(said, [(what, wanted) for wanted, what in re.findall(r'^  "(closed|open)\|([^|]+)\|', script, re.MULTILINE)])
        self.assertLess(script.index("try_all without\n"), script.index("try_all with\n"))
        self.assertIn("apply --kustomize /repo/k8s/real", script)
        self.assertEqual(len(re.findall(r"^put_back$", script, re.MULTILINE)), 1)

    def test_only_the_program_and_the_migration_reach_the_database(self):
        rules = len(re.findall(r"^    - (?:from|to|ports):", self.network, re.MULTILINE))
        self.assertEqual(len(re.findall(r"ports:$", self.network, re.MULTILINE)), rules)
        self.assertNotIn("ipBlock", self.network)
        self.assertEqual(re.findall(r"port: (\d+)", self.network), ["5432"] * len(re.findall(r"port: ", self.network)))
        self.assertEqual(re.findall(r"app: ([a-z]+)", self.network.split("  name: database\n")[1].split("\n---\n")[0]), ["postgres", "standin", "migrate"])

    def test_the_cluster_takes_it_when_the_job_says_so(self):
        script = text(".github", "scripts", "cluster.sh")
        self.assertIn('lab="${LAB:-k8s/clouds/kind}"\n', script)
        self.assertIn('kube apply --kustomize "/repo/$lab"\n', script)
        self.assertIn("for part in k8s standin front realapp; do", script)
        # The tables are there before the Rollout is, whose time to become ready begins at once.
        self.assertLess(script.index("condition=complete --timeout=240s job/migrate"), script.index('kube apply --kustomize "/repo/$lab"'))


class Signature(unittest.TestCase):
    """The cluster looks itself who signed the program (k8s/signature)."""

    policy, other = text("k8s", "signature", "policy.yaml"), text("k8s", "signature", "another-signer.yaml")
    SIGNER = "            subject: https://github.com/oplf-svg/webhook-platform/.github/workflows/image.yml@refs/heads/main\n"

    def test_only_what_this_workflow_signed_on_main_gets_in(self):
        rule = self.policy.split("\n---\n")[0]
        self.assertIn('    - glob: "ghcr.io/oplf-svg/webhook-platform**"\n', rule)
        for words in ("      signatureFormat: bundle\n", "          - issuer: https://token.actions.githubusercontent.com\n", self.SIGNER,
                      "          predicateType: https://slsa.dev/provenance/v1\n"):
            self.assertEqual(f"{rule}\n".count(words), 1, words)
        # Nothing is let through by a guess, by a warning, or without being looked at.
        for words in ("subjectRegExp", "issuerRegExp", "mode: warn", "static:", "insecureIgnore"):
            self.assertNotIn(words, rule)
        for path in (K8S / "signature").iterdir():
            self.assertNotIn("no-match-policy", path.read_text(), path)

    def test_what_is_let_through_unlooked_is_on_the_list_and_is_not_the_program(self):
        others = self.policy.split("\n---\n")[1]
        globs = re.findall(r'- glob: "index\.docker\.io/(.*)\*"', others)
        self.assertEqual(len(globs), others.count("glob:"))
        known = [line for line in text("k8s", "walls", "images.txt").splitlines() if line.startswith("docker.io/")]
        self.assertEqual(sorted(globs), sorted(line.removeprefix("docker.io/").split(":")[0] for line in known))

    def test_the_other_rule_differs_in_the_signer_and_its_name_only(self):
        rule = self.policy.split("\n---\n")[0]
        rule = "\n".join(line for line in rule.splitlines() if not line.strip().startswith("#"))
        rule = rule.replace("webhook-platform-signed", "another-signer").replace("workflows/image.yml@", "workflows/other.yml@")
        self.assertEqual("\n".join(line for line in self.other.splitlines() if not line.startswith("#")), rule)

    def test_what_is_asked_for_is_the_program(self):
        for name in ("new-release.yaml", "pod.yaml"):
            self.assertEqual(re.findall(r"image: (.*)$", text("k8s", "signature", name), re.MULTILINE), [PROGRAM], name)
        # And the one that needs no registry is of the images that are let through unlooked.
        self.assertRegex(text("k8s", "signature", "another-image.yaml"), r"image: docker\.io/library/python:")

    def test_it_is_looked_at_once_and_not_for_pods_scaling_or_going_back(self):
        add = json.loads(text("k8s", "signature", "when.json"))
        self.assertEqual([(one["op"], one["path"]) for one in add], [("add", "/webhooks/0/matchConditions")])
        self.assertEqual([one["expression"] for one in add[0]["value"]], [
            "request.resource.resource != 'pods' && (request.operation == 'CREATE' || (request.operation == 'UPDATE' && "
            "(!has(object.spec.template) || object.spec.template != oldObject.spec.template)))"])
        script = text(".github", "scripts", "signature.sh")
        self.assertIn("  for kind in validatingwebhookconfiguration mutatingwebhookconfiguration; do\n"
                      '    kube patch "$kind" policy.sigstore.dev --type=json --patch-file /repo/k8s/signature/when.json\n', script)
        # Before anything is in its sight.
        self.assertLess(script.index("when.json\n"), script.index("policy.sigstore.dev/include=true"))
        # What the machine has is not fetched again.
        self.assertIn("    imagePullPolicy: IfNotPresent\n", text("k8s", "real", "program.yaml"))

    def test_it_looks_before_the_first_pod_of_the_program(self):
        script = text(".github", "scripts", "cluster.sh")
        self.assertLess(script.index("  bash .github/scripts/signature.sh on\n"), script.index("/repo/k8s/real/settings.yaml"))
        signature = text(".github", "scripts", "signature.sh")
        self.assertIn("kube label namespace cosign-system images=known\n", signature)
        self.assertIn("kube label namespace shop policy.sigstore.dev/include=true\n", signature)
        for sum, name in (line.split("  ") for line in text(".github", "policy-controller.sha256").splitlines()):
            self.assertRegex(sum, r"^[0-9a-f]{64}$")
            self.assertRegex(name, r"^[a-z0-9-]+\.yaml$")

    def test_the_registry_is_cut_while_a_bad_release_runs(self):
        self.assertIn('  refuses)\n    # Only with the program of webhook-platform, where the cluster looks at signatures: the registry is cut while it is bad.\n'
                      '    if [ -f build/public/program.txt ]; then bash .github/scripts/signature.sh away; fi\n', text(".github", "scripts", "break.sh"))
        # Longer than a connection that nobody uses is kept.
        self.assertIn("$((cut + ${SIGNATURE_IDLE:-100}))", text(".github", "scripts", "signature.sh"))

    def test_its_walls(self):
        walls, registry = text("k8s", "signature", "network.yaml").split("\n---\n")
        # Port 443 to every address is in the second rule only, and that one is taken away to try.
        self.assertNotIn("port: 443", walls.split("  ingress:")[1])
        # The server of the cluster where kind has it, as for the walker, and not every address.
        api = re.search(r"cidr: (.*)", text("k8s", "clouds", "kind", "api.yaml"))[1]
        self.assertIn(f"    - to:\n        - ipBlock:\n            cidr: {api}\n      ports:\n        - {{protocol: TCP, port: 6443}}", walls)
        self.assertIn("  name: registry-and-trust\n", registry)
        self.assertTrue(registry.endswith("  egress:\n    - ports:\n        - {protocol: TCP, port: 443}\n"))


class Walls(unittest.TestCase):
    policy, network = text("k8s", "walls", "images.yaml"), text("k8s", "walls", "network.yaml")

    def test_the_list_has_exactly_the_images_that_are_used(self):
        known = {line for line in text("k8s", "walls", "images.txt").splitlines() if line and not line.startswith("#")}
        used = {line.split("image: ")[1].strip() for path in yaml_files(K8S) for line in path.read_text().splitlines() if re.match(r"\s*(- )?image:", line)}
        parts = dict(line.split("=", 1) for line in text(".github", "parts.env").splitlines() if line and not line.startswith("#"))
        downloaded = {f"quay.io/argoproj/argo-rollouts@{parts['ROLLOUTS_DIGEST']}", f"ghcr.io/sigstore/policy-controller/policy-controller@{parts['POLICY_DIGEST']}"}
        self.assertEqual(known, used | downloaded)

    def test_nothing_starts_when_it_cannot_be_looked_at(self):
        for word in ("failurePolicy: Fail\n", "parameterNotFoundAction: Deny\n", "validationActions: [Deny]\n", "resources: [pods, pods/ephemeralcontainers]\n",
                     "operations: [CREATE, UPDATE]\n"):
            self.assertEqual(self.policy.count(word), 1, word)

    def test_every_place_for_an_image_is_looked_at(self):
        for place in places.LOOKED_AT:
            kind, _, rest = place.partition("[].")
            looks = {"image": f"object.spec.{kind}.map(c, c.image)", "image.reference": f"object.spec.{kind}.filter(v, has(v.image)).map(v, v.image.reference)"}
            self.assertEqual(self.policy.count(looks[rest]), 1, place)
        self.assertEqual(self.policy.count("object.spec.") - 3, len(places.LOOKED_AT))
        # The cluster is asked, before anything is tried.
        script = text(".github", "scripts", "walls.sh")
        self.assertIn("\nkube get --raw /openapi/v3/api/v1 | python3 .github/scripts/places.py\nstarted ", script)

    def test_both_places_carry_the_label(self):
        self.assertIn("    images: known\n", text("k8s", "base", "namespace.yaml"))
        self.assertIn("kube label namespace argo-rollouts images=known\n", text(".github", "scripts", "cluster.sh"))
        self.assertIn("      matchLabels:\n        images: known\n", self.policy)

    def test_nothing_is_open_that_is_not_named(self):
        parts = self.network.split("\n---\n")
        closed = [part for part in parts if "  name: nothing\n" in part]
        self.assertEqual([re.search(r"namespace: (.*)", part)[1] for part in closed], ["shop", "argo-rollouts"])
        for part in closed:
            self.assertRegex(part, r"  podSelector: \{\}\n  policyTypes: \[Ingress, Egress\](\n|$)")
        # Only the way in comes from anywhere, and nothing goes out to an address.
        self.assertNotIn("ipBlock", self.network)
        self.assertEqual(len(re.findall(r"^    - ports:$", self.network, re.MULTILINE)), 1)
        # Each rule names its ports, apart from the two that close everything.
        rules = len(re.findall(r"^    - (?:from|to|ports):", self.network, re.MULTILINE))
        self.assertEqual(len(re.findall(r"ports:$", self.network, re.MULTILINE)), rules)

    def test_everything_that_is_said_is_tried(self):
        said = re.findall(r"^\| (.+) \| (let through|refused|closed|open) \|$", text("docs", "walls.md").split("\n## Around the database\n")[0], re.MULTILINE)
        script = text(".github", "scripts", "walls.sh")
        tried = []
        for kind, what in re.findall(r'^(started|refused "[a-z ]+") "([^"]+)"', script, re.MULTILINE):
            tried.append((what, "let through" if kind == "started" else "refused"))
        tried += [(what, wanted) for wanted, what in re.findall(r'^  "(closed|open)\|([^|]+)\|', script, re.MULTILINE)]
        self.assertEqual(len(said), 23)
        self.assertEqual(said, tried)
        # Without the wall first, then with it.
        self.assertLess(script.index("try_all without\n"), script.index("try_all with\n"))
        self.assertIn('else echo "open without the wall: $what"; fi', script)
        # What was taken away is put back, and not only where the releases are.
        self.assertEqual(len(re.findall(r"^put_back$", script, re.MULTILINE)), 2)
        self.assertNotRegex(script, r"kube apply|put_back\(\).*--namespace")


class Walker(unittest.TestCase):
    def test_it_has_one_right_on_one_object(self):
        files = text("k8s", "walk", "walker.yaml")
        self.assertEqual(re.findall(r"^kind: (.*)$", files, re.MULTILINE), ["ServiceAccount", "Role", "RoleBinding", "Job"])
        rules = files.split("rules:\n")[1].split("---")[0]
        self.assertEqual(rules, "  - apiGroups: [argoproj.io]\n    resources: [rollouts]\n    resourceNames: [standin]\n    verbs: [get, patch]\n")

    def test_nobody_else_has_a_right(self):
        for path in yaml_files(K8S):
            if path != K8S / "walk" / "walker.yaml":
                self.assertIsNone(re.search(r"kind: (Cluster)?Role|kind: ServiceAccount$|serviceAccountName", path.read_text(), re.MULTILINE), path)

    def test_the_policy_is_closed_when_it_cannot_look(self):
        policy = text("k8s", "walk", "policy.yaml")
        self.assertIn("failurePolicy: Fail\n", policy)
        self.assertIn("validationActions: [Deny]\n", policy)
        self.assertIn('request.userInfo.username == "system:serviceaccount:shop:walker"', policy)
        self.assertIn('resources: ["*/*"]', policy)

    def test_the_policy_looks_at_everything(self):
        self.assertEqual(re.findall(r"- message: (.*)$", text("k8s", "walk", "policy.yaml"), re.MULTILINE), [
            "it may only change the Rollout standin", "it may not change names, labels, notes or owners",
            "it may not change how the release is done", "it may not change the labels of the pods", "it may not change the pod",
            "it may not change the container", "it may only change the two settings", "it may only set what is known"])

    def test_the_same_releases_are_known_everywhere(self):
        scenarios = set(re.findall(r'"([a-z-]+)":', re.search(r"^SCENARIOS = \{(.*?)\}$", text("count", "judge.py"), re.MULTILINE | re.DOTALL)[1]))
        walks = re.search(r"^FAILS = \{GOOD: \"\"(.*?)\}$", text("k8s", "walk", "walker.py"), re.MULTILINE | re.DOTALL)[1]
        pairs = {("good", ""), *re.findall(r'"([a-z-]+)": "([a-z-]*)"', walks)}
        self.assertEqual({name for name, _ in pairs}, scenarios)
        # The same pairs in the policy, and the one that is there at first.
        allowed = re.findall(r'"([a-z-]+):([a-z-]*)"', text("k8s", "walk", "policy.yaml").split("it may only set what is known")[1])
        self.assertEqual(set(allowed), pairs | {("one", "")})
        self.assertEqual(len(allowed), len(set(allowed)))
        kinds = re.findall(r'"([a-z-]*)"', re.search(r"^KINDS = \((.*)\)$", text("standin", "app.py"), re.MULTILINE)[1])
        self.assertEqual({fails for _, fails in pairs}, set(kinds))

    def test_everything_that_it_cannot_do_is_tried(self):
        said = re.findall(r"^\| (.+) \| (policy|right) \|$", text("docs", "walker.md"), re.MULTILINE)
        tried = re.findall(r'^refused (policy|right) "([^"]+)"', text(".github", "scripts", "cannot.sh"), re.MULTILINE)
        self.assertGreaterEqual(len(said), 30)
        self.assertEqual(said, [(what, by) for by, what in tried])

    def test_its_place_in_the_release_is_the_one_of_the_settings(self):
        self.assertIn('place = "/spec/template/spec/containers/0/env/{}/value"', text("k8s", "walk", "walker.py"))

    def test_it_gives_up_what_it_does_not_need(self):
        files = text("k8s", "walk", "walker.yaml")
        for word in ("runAsNonRoot: true", "type: RuntimeDefault", "allowPrivilegeEscalation: false", "readOnlyRootFilesystem: true", "drop: [ALL]"):
            self.assertIn(word, files)


class Workflows(unittest.TestCase):
    """Only the owner may change these files. What is checked about them stands in test_workflows.py. Here it only has to be said when
    one is another one than the one that was looked at, or when there is one more."""

    def test_they_are_the_ones_that_were_looked_at(self):
        there = {file.name: hashlib.sha256(file.read_bytes()).hexdigest() for file in (ROOT / ".github" / "workflows").iterdir()}
        self.assertEqual(there, {
            "ci.yml": "b4aa18b9e7b85e2c85e19fadfe1c42c0234e54ae05bd7cf35872b21d8ab610bb",
            "often.yml": "90bf910e3bbdaea77eb60a9d35496311ca25b6abc8eff2c1ee6025a3922fa31b"})

    def test_a_cluster_of_the_twenty_has_the_same_steps(self):
        def steps(name):
            job = re.split(r"(?m)^  \S+:\n", text(".github", "workflows", name).split("\n  clusters:\n")[1])[0]
            return [line for line in job.split("    steps:\n")[1].splitlines() if line and not line.startswith("  #")]
        self.assertEqual(steps("often.yml"), steps("ci.yml"))
        self.assertGreater(len(steps("ci.yml")), 8)


class Front(unittest.TestCase):
    conf = text("front", "nginx.conf")

    def test_it_hides_nothing(self):
        hooks = self.conf.split("location /hooks/ {")[1].split("location /mark/")[0]
        for word in ("proxy_next_upstream off;", "proxy_http_version 1.0;", "proxy_set_header Connection close;", "proxy_intercept_errors off;", "proxy_ignore_client_abort on;"):
            self.assertIn(word, hooks)

    def test_only_requests_and_marks_are_in_the_list(self):
        self.assertIn("\n  access_log off;\n", self.conf)
        self.assertEqual(self.conf.count("access_log /var/log/front/answers.jsonl answers;"), 2)

    def test_a_line_has_all_that_is_read_from_it(self):
        line = self.conf.split("log_format answers")[1].split(";\n")[0]
        self.assertEqual(re.findall(r'"([a-z]+)":"\$', line), ["id", "path", "status", "upstream", "release", "pod", "seconds", "at"])

    def test_nothing_can_be_added_to_the_question(self):
        asked = re.findall(r"location = /status/([a-z]+) \{", self.conf)
        self.assertEqual(asked, ["release", "gate", "up"])
        for name, question in zip(asked, ("rollout_info", "analysis_run_metric_phase==1", "up")):
            part = self.conf.split(f"location = /status/{name} {{")[1].split("\n    }\n")[0]
            self.assertIn("if ($is_args) {\n        return 404;", part)
            self.assertIn("limit_except GET {\n        deny all;", part)
            self.assertIn(f"proxy_pass http://prometheus:9090/api/v1/query?query={question};", part)
        self.assertEqual(self.conf.count("prometheus:9090"), 3)

    def test_the_tally_only_reads_the_list(self):
        self.assertIn("mountPath: /var/log/front\n              readOnly: true\n", text("k8s", "base", "front.yaml").split("- name: tally\n          image")[1])

    def test_the_clients_wait_longer_than_the_front(self):
        # Otherwise the front could write an answer after the run was marked as over.
        patience = float(re.search(r"^PATIENCE = ([\d.]+)$", text("clients", "clients.py"), re.MULTILINE)[1])
        waits = sum(int(re.search(rf"{name} (\d+)s;", self.conf)[1]) for name in ("proxy_connect_timeout", "proxy_read_timeout"))
        self.assertGreater(patience, waits)


if __name__ == "__main__":
    unittest.main()
