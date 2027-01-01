"""Proves that the tests can fail. Each line is a mistake that is easy to make. One at a time is made in a copy, and the tests
have to notice it.

  python3 tests/wrong.py [words of a mistake]
"""

import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

ROOT = pathlib.Path(__file__).resolve().parent.parent
COUNT, JUDGE, TALLY, APP, CLIENTS = "count/count.py", "count/judge.py", "front/tally.py", "standin/app.py", "clients/clients.py"
CONF, GATE, ROLLOUT, FRONT, PROMETHEUS = "front/nginx.conf", "k8s/base/gate.yaml", "k8s/base/rollout.yaml", "k8s/base/front.yaml", "k8s/base/prometheus.yaml"
IMAGES, KNOWN, NETWORK, WALLS = "k8s/walls/images.yaml", "k8s/walls/images.txt", "k8s/walls/network.yaml", ".github/scripts/walls.sh"
WALKER, RIGHT, POLICY = "k8s/walk/walker.py", "k8s/walk/walker.yaml", "k8s/walk/policy.yaml"
LIST, RELEASES, CANNOT, PARTS = ".github/scripts/list.sh", ".github/scripts/releases.sh", ".github/scripts/cannot.sh", ".github/parts.env"
DOORMAN, REAL, OVERLAY = "realapp/doorman.py", "k8s/real/program.yaml", "k8s/real/network.yaml"
MANY, BREAK, JOB = "count/many.py", ".github/scripts/break.sh", ".github/scripts/job.sh"
RECORD, HOLD, PLACES = "count/record.py", ".github/scripts/tests.sh", ".github/scripts/places.py"
CI, OFTEN, TOGETHER = ".github/workflows/ci.yml", ".github/workflows/often.yml", ".github/scripts/together.sh"

# These measure time, so nothing else may run beside them.
ALONE = {"chain"}
# What is wrong, where, what stands there, what stands there instead, and which tests have to notice it.
MISTAKES = [
    ("a number that is missing is nothing", COUNT, "        if missing:", "        if False:", "count"),
    ("a number that was never planned is nothing", COUNT, "        if strange:", "        if False:", "count"),
    ("a doubled number is nothing", COUNT, "if times > 1]", "if False]", "count"),
    ("an id that does not fit is nothing", COUNT, "if line[\"id\"] != f\"{run}-{line['number']:07d}\"]", "if False]", "count"),
    ("lines that cannot be read are nothing", COUNT, "    if unreadable:", "    if False:", "count"),
    ("a list without an end is nothing", COUNT, 'if len(ends) != 1 or ends[0]["end"] != run:', "if False:", "count"),
    ("clients that sent nothing are nothing", COUNT, "    if not sent:", "    if False:", "count"),
    ("marks are not looked for", COUNT, "        if len(found) != 1:", "        if False:", "count"),
    ("other runs are counted too", COUNT, 'part = front_lines[places["start"][0] + 1:places["end"][0]]', "part = front_lines", "count"),
    ("strangers are nothing", COUNT, "    if strangers and not strangers_allowed:", "    if False:", "count"),
    ("two answers to one request are nothing", COUNT, "        if event in front:", "        if False:", "count"),
    ("a repeated request is nothing", COUNT, 'if "," in upstream or ":" in upstream:', "if False:", "count"),
    ("an answer to nobody is nothing", COUNT, "for event in front if event not in known]", "for event in front if False]", "count"),
    ("other answers on both lists are nothing", COUNT, 'or str(there.get("status")) != str(status)', "or False", "count"),
    ("other releases on both lists are nothing", COUNT, 'if there.get("release", "") != line.get("release", ""):', "if False:", "count"),
    ("only 5xx is an error", COUNT, 'if status != line["expected"]:', "if status is not None and status >= 500:", "count judge"),
    ("no answer is not an error", COUNT, 'if status != line["expected"]:', 'if status is not None and status != line["expected"]:', "count"),
    ("the end is the whole run", COUNT, "LAST = 5.0", "LAST = 500.0", "count"),
    ("the share is of a whole minute", COUNT, "min(last, first + FIRST)", "first + FIRST", "count"),
    ("an answer is there when it is asked for", COUNT, 'return line.get("at", 0.0) + line.get("seconds", 0.0)', 'return line.get("at", 0.0)', "count"),
    ("nothing is slow", COUNT, 'slow[release] += line.get("seconds", 0.0) > SLOW_FROM', "pass", "count judge"),
    ("nobody is late", COUNT, 'line.get("late", 0.0) > LATE_FROM', "False", "judge"),
    ("numbers that cannot be believed are judged", JUDGE, '    if counted["problems"]:', "    if False:", "judge"),
    ("the controller is not asked", JUDGE, "    if said != [stays]:", "    if False:", "judge"),
    ("the end does not matter", JUDGE, "    if at_the_end != [new if kind == GOOD else old]:", "    if False:", "judge"),
    ("a release that nobody tried is judged", JUDGE, '    if reached < gate["at_least" if kind == GOOD else "early_at_least"] and scenario not in FEWER:', "    if False:", "judge"),
    ("a release that is stopped sooner was not tried", JUDGE, 'FEWER = {"unasked", "drops"}', 'FEWER = {"unasked"}', "judge"),
    ("one that nobody asked has to be asked", JUDGE, 'FEWER = {"unasked", "drops"}', 'FEWER = {"drops"}', "judge"),
    ("a good release needs as few requests as a bad one", JUDGE, '"at_least" if kind == GOOD else "early_at_least"', '"early_at_least"', "judge"),
    ("the share does not matter", JUDGE, '    if not SHARE[0] <= share <= SHARE[1] and scenario != "unasked":', "    if False:", "judge"),
    ("a good release may have errors", JUDGE, "        if errors:\n            wrong.append(f\"clients saw {errors} errors: {counted['seen errors by answer']}\")\n        # Two runs", "        if False:\n            pass\n        # Two runs", "judge"),
    ("what was dropped after the last answer is no time", JUDGE, "        took = round(max(signs) - min(signs), 1)\n", "", "judge"),
    ("any number of errors is acceptable", JUDGE, '    if errors > gate["seen_errors"]:', "    if False:", "judge"),
    ("any time is acceptable", JUDGE, '    if took > gate["rolled_back_seconds"]:', "    if False:", "judge"),
    ("what is never ready may answer", JUDGE, "        if others:", "        if False:", "judge"),
    ("a bad release need not be bad", JUDGE, "return wrong + was_it_bad(scenario, sent, counted, new)", "return wrong", "judge"),
    ("clients may be late", JUDGE, 'if counted["late requests"] * 100 > counted["sent"] * LATE:', "if False:", "judge"),
    ("why it went back does not matter", JUDGE, "    if not stopped & WHY[scenario] or not stopped <= WHY[scenario] | ALSO.get(scenario, set()):", "    if False:", "judge"),
    ("any look may have stopped it", JUDGE, "    if not stopped & WHY[scenario] or not stopped <= WHY[scenario] | ALSO.get(scenario, set()):", "    if not stopped:", "judge"),
    ("a look that may join may stop it alone", JUDGE, "    if not stopped & WHY[scenario] or", "    if not stopped or", "judge"),
    ("a look may join anywhere", JUDGE, "ALSO.get(scenario, set())", '{"wrong"}', "judge"),
    ("a look may join nowhere", JUDGE, "ALSO.get(scenario, set())", "set()", "judge"),
    ("a controller that was never away was away", JUDGE, '    if scenario == "interrupted" and took < AWAY:', "    if False:", "judge"),
    ("no look may have stopped it", JUDGE, "    if not stopped & WHY[scenario] or not stopped <=", "    if not stopped <=", "judge"),
    ("a look that could not be taken is nothing", JUDGE, 'if phase in ("Failed", "Error")}', 'if phase == "Failed"}', "judge"),
    ("a good release need not pass the looks", JUDGE, "        if len(runs) != 2 or passed != {(run, look) for run in runs for look in LOOKS}:", "        if False:", "judge"),
    ("a good release is looked at once", JUDGE, "        if len(runs) != 2 or passed !=", "        if passed !=", "judge"),
    ("the looks of other releases count too", JUDGE, 'if row.get("name", "").startswith(f"{name}-{release}-"))', "if True)", "judge"),
    ("the looks of a release that is called alike count too", JUDGE, 'startswith(f"{name}-{release}-")', 'startswith(f"{name}-{release}")', "judge"),
    ("nobody has to ask the controller", JUDGE, '    if not isinstance(status, dict) or set(status) != {"release", "gate"}:\n        return ["nobody asked the controller"]\n', "", "judge"),
    ("the tally does not say what it gives", TALLY, '            self.send_header("content-type", kind)\n', "", "tally"),
    ("the gate cannot be asked", CONF, "query=analysis_run_metric_phase==1;", "query=analysis_run_metric_phase;", "files"),
    ("something can be added to a question", CONF, "    location = /status/up {\n      if ($is_args) {\n        return 404;\n      }\n", "    location = /status/up {\n", "files"),
    ("a good release that was not let through is kept", WALKER, '        if name == GOOD and (note(get()) != name or phase(get()) == "Healthy"):', "        if name == GOOD:", "walker"),
    ("a good release is forgotten when the job starts again", WALKER, '(note(get()) != name or phase(get()) == "Healthy")', 'phase(get()) == "Healthy"', "walker"),
    ("two new releases are one", JUDGE, "    if len(others) != 1:", "    if not others:", "judge"),
    ("an answer of the controller is not compared by name", JUDGE, 'if one["metric"].get("name") == name)', "if True)", "judge"),
    ("no error is no number", TALLY, "                self.answers[release, feed, status] += 0", "                pass", "tally"),
    ("nothing slow is no number", TALLY, "            self.slow[release, feed] += 0", "            pass", "tally"),
    ("each feed is a number of its own", TALLY, 'feed = feed if feed in FEEDS else "other"', "feed = feed", "tally"),
    ("what no pod answered belongs to nobody", TALLY, 'str(line["release"]) or NOBODY', 'str(line["release"])', "tally"),
    ("the tally finds nothing slow", TALLY, "+= seconds > SLOW_FROM", "+= seconds > 100", "tally"),
    ("a list that became shorter is the list", TALLY, "if os.fstat(file.fileno()).st_size < file.tell():", "if False:", "tally"),
    ("half a line is lost", TALLY, "*whole, rest = (rest + part).split", "*whole, rest = part.split", "tally"),
    ("a line that cannot be read is not counted", TALLY, "                self.unreadable += 1", "                pass", "tally"),
    ("old numbers are given as new ones", TALLY, "200 if alive else 503", "200", "tally"),
    ("any number of marks is kept", TALLY, "len(self.marks) < 100", "True", "tally"),
    ("what is over begins again", TALLY, 'self.marks.setdefault(found[1], "started")', 'self.marks[found[1]] = "started"', "tally"),
    ("a run that never began can be over", TALLY, "            elif found[1] in self.marks:", "            else:", "tally"),
    ("a typo makes a good release", APP, "        if kind not in KINDS:", "        if False:", "standin"),
    ("it does not listen when it is told to end", APP, "    signal.signal(signal.SIGTERM, stop)", "    pass", "standin"),
    ("it is ready while it ends", APP, "        app.closing = True", "        pass", "standin"),
    ("any time is the right time", APP, "if abs(self.clock() - int(moment)) > CLOCK:", "if False:", "standin"),
    ("any size is right", APP, "        if length > LARGEST:", "        if False:", "standin"),
    ("any signature is right", APP, "if not any(hmac.compare_digest", "if False and not any(hmac.compare_digest", "standin"),
    ("a header may be there twice", APP, "if any(len(headers[name]) != 1 for name in HEADERS):", "if any(not headers[name] for name in HEADERS):", "standin"),
    ("an id may go on after what is right", APP, "EVENT.fullmatch(event)", "EVENT.match(event)", "standin"),
    ("a time may go on after what is right", APP, "MOMENT.fullmatch(moment)", "MOMENT.match(moment)", "standin"),
    ("what is too large is wrong in time first", APP, "        if length > LARGEST:\n            return 413\n        if abs(self.clock() - int(moment)) > CLOCK:\n            return 401\n", "        if abs(self.clock() - int(moment)) > CLOCK:\n            return 401\n        if length > LARGEST:\n            return 413\n", "standin"),
    ("the clients wait less than the front", CLIENTS, "PATIENCE = 8.0", "PATIENCE = 3.0", "files"),
    ("the controller is asked after the mark", CLIENTS, "        pathlib.Path(given.status).write_text(controller(front))\n        mark(front, given.run, \"end\")\n", "        mark(front, given.run, \"end\")\n        pathlib.Path(given.status).write_text(controller(front))\n", "chain"),
    ("the front repeats a request", CONF, "proxy_next_upstream off;", "proxy_next_upstream error timeout;", "files"),
    ("the front keeps connections", CONF, "proxy_http_version 1.0;", "proxy_http_version 1.1;", "files"),
    ("the front lists everything", CONF, "  access_log off;\n", "", "files"),
    ("the front forgets who goes away", CONF, "proxy_ignore_client_abort on;", "proxy_ignore_client_abort off;", "files"),
    ("a line of the front has no time", CONF, '"seconds":"$request_time",', "", "files"),
    ("a release that nobody asked is good", GATE, "    - name: wrong\n      initialDelay: 75s\n      consecutiveErrorLimit: 2\n      successCondition: len(result) == 1 && result[0] <= 2", "    - name: wrong\n      initialDelay: 75s\n      consecutiveErrorLimit: 2\n      successCondition: len(result) == 0 || result[0] <= 2", "files"),
    ("a slow release that nobody asked is good", GATE, "    - name: slow\n      initialDelay: 75s\n      consecutiveErrorLimit: 2\n      successCondition: len(result) == 1 && result[0] <= 2", "    - name: slow\n      initialDelay: 75s\n      consecutiveErrorLimit: 2\n      successCondition: len(result) == 0 || result[0] <= 2", "files"),
    ("the gate reads old and new together", GATE, 'sum(front_slow_answers_total{release="{{args.release}}",feed=~"good|forged"})\n            / (sum(front_answers_total{release="{{args.release}}",feed=~"good|forged"}) >= 300)', 'sum(front_slow_answers_total{feed=~"good|forged"})\n            / (sum(front_answers_total{feed=~"good|forged"}) >= 300)', "files"),
    ("what the front refuses itself counts", GATE, ',status=~"5.."', "", "files"),
    ("the early look is wide open", GATE, "    - name: clearly-wrong\n      interval: 5s\n      count: 15\n      consecutiveErrorLimit: 2\n      successCondition: len(result) == 0 || result[0] <= 10", "    - name: clearly-wrong\n      interval: 5s\n      count: 15\n      consecutiveErrorLimit: 2\n      successCondition: len(result) == 0 || result[0] <= 100", "files"),
    ("a release that is never ready stays", ROLLOUT, "progressDeadlineAbort: true", "progressDeadlineAbort: false", "files"),
    ("it begins with every second pod", ROLLOUT, "        - setWeight: 10\n", "        - setWeight: 50\n", "files"),
    ("the release names itself", ROLLOUT, "                  fieldPath: metadata.labels['rollouts-pod-template-hash']\n", "                  fieldPath: metadata.labels['app']\n", "files"),
    ("the settings stand elsewhere", ROLLOUT, "            - name: NOTE\n              value: one\n            - name: FAIL\n              value: \"\"\n", "            - name: FAIL\n              value: \"\"\n            - name: NOTE\n              value: one\n", "files"),
    ("an image without a fingerprint", PROMETHEUS, "@sha256:fa3302279710be2f21a8301ec17a8b4f2301fd829bd113839b3b6b02b6f191a2", "", "files"),
    ("a load balancer", FRONT, "  type: NodePort\n", "  type: LoadBalancer\n", "files"),
    ("the front has a token", FRONT, "      automountServiceAccountToken: false\n", "", "files"),
    ("the tally may write to the list", FRONT, "            - name: list\n              mountPath: /var/log/front\n              readOnly: true\n", "            - name: list\n              mountPath: /var/log/front\n", "files"),
    ("the walker may delete", RIGHT, "verbs: [get, patch]", "verbs: [get, patch, delete]", "files"),
    ("the walker may change every Rollout", RIGHT, "    resourceNames: [standin]\n", "", "files"),
    ("the walker may do it everywhere", RIGHT, "kind: Role\nmetadata", "kind: ClusterRole\nmetadata", "files"),
    ("the policy is open when it cannot look", POLICY, "failurePolicy: Fail", "failurePolicy: Ignore", "files"),
    ("the policy only writes it down", POLICY, "validationActions: [Deny]", "validationActions: [Audit]", "files"),
    ("the policy knows a release that is none", POLICY, '"unasked:",', '"unasked:", "other:other",', "files"),
    ("the policy lets a good release fail", POLICY, '"blind:",', '"blind:errors",', "files"),
    ("the policy forgets a release", POLICY, '"restarted:errors", ', "", "files"),
    ("the walker lets a good release fail", WALKER, '"blind": "",', '"blind": "errors",', "walker files"),
    ("the policy does not look at the gate", POLICY, "    - message: it may not change how the release is done\n", "    - message: it may do as it likes\n", "files"),
    ("the policy looks at somebody else", POLICY, "system:serviceaccount:shop:walker", "system:serviceaccount:shop:other", "files"),
    ("the old release is not seen alone first", WALKER, "                sleep(SETTLE)\n", "", "walker"),
    ("the next release does not wait until all is well", WALKER, '            wait(lambda: phase(get()) == "Healthy"', '            wait(lambda: True', "walker"),
    ("a job that starts again waits for a release that is tried", WALKER, "        if note(get()) == stable:\n", "        if True:\n", "walker"),
    ("a job that starts again ends what runs", WALKER, "        elif note(get()) == name:", "        else:", "walker"),
    ("a job that starts again begins what runs", WALKER, "            if note(get()) != name:", "            if True:", "walker"),
    ("a good release does not stay", WALKER, "            stable = name\n", "            pass\n", "walker"),
    ("the walker does not wait for the mark", WALKER, "        wait(lambda: name in marks()", "        wait(lambda: True", "walker"),
    ("the walker does not wait for the end", WALKER, 'wait(lambda: marks()[name] == "ended"', "wait(lambda: True", "walker"),
    ("any name is on the list", WALKER, "    if strange or not names", "    if not names", "walker"),
    ("an empty list is a list", WALKER, "or not names or", "or", "walker"),
    ("the token is read once", WALKER, "(account / 'token').read_text().strip()", "TOKEN.setdefault(0, (account / 'token').read_text().strip())", "walker"),
    ("a front that is away stops the walker", WALKER, "    except (OSError, ValueError):", "    except ZeroDivisionError:", "walker"),
    ("one release is not tried", LIST, '"dies drops"', '"drops"', "files"),
    ("what the walker cannot do is not tried", LIST, '"cannot good errors"', '"good errors"', "files"),
    ("two jobs have the same name", LIST, "run-$n $list", "run $list", "files"),
    ("a repetition leaves something out", LIST, 'seq -w "$repeat"', 'seq -w 2 "$repeat"', "files"),
    ("every pull request repeats everything", LIST, 'repeat="${1-1}"', 'repeat="${1-2}"', "files"),
    ("nothing is one time", LIST, 'repeat="${1-1}"', 'repeat="${1:-1}"', "files"),
    ("a repetition is anything", LIST, "^[1-9][0-9]?$ ]]", "^[1-9] ]]", "files"),
    ("the clients are slower than the numbers say", RELEASES, "  rate=50\n", "  rate=5\n", "files"),
    ("every release is asked for by hardly anybody", RELEASES, 'if [ "$name" = unasked ]; then rate=2; fi', "rate=2", "files"),
    ("perhaps nobody asks it at all", RELEASES, "then rate=2; fi", "then rate=1; fi", "files"),
    ("so many ask it that it can be measured", RELEASES, "then rate=2; fi", "then rate=4; fi", "files"),
    ("something is taken away on every cluster", RELEASES, 'bash "$BREAK" "$name" &', 'bash .github/scripts/break.sh "$name" &', "files"),
    ("nothing is taken away", JOB, "BREAK=.github/scripts/break.sh bash", "bash", "files"),
    ("one thing is not taken away", BREAK, "  blind)\n", "  nothing)\n", "files"),
    ("Prometheus comes back while the release is there", BREAK, '    has_to_be "the release" "$(phase)" Degraded\n    shop scale', "    shop scale", "break"),
    ("the controller starts again while the release is there", BREAK, '    has_to_be "the release" "$(phase)" Degraded\n    who_leads', "    who_leads", "break"),
    ("the same controller is another one", BREAK, ' && [ "$now" != "$1" ]; }', "; }", "break"),
    ("nobody is somebody", BREAK, ' && [ -n "$now" ]', "", "break"),
    ("a controller that is still there is away", BREAK, '    wait_for 30 "the controller is away" nobody\n', "", "break"),
    ("the controller goes before the release is looked at", BREAK, '    wait_for 60 "the release is looked at" looked_at "$there"\n', "", "break"),
    ("a release that was looked at before is looked at", BREAK, '[ "$(runs)" -gt "$1" ]', '[ "$(runs)" -ge "$1" ]', "break"),
    ("the controller is away for a moment", BREAK, "    sleep 30\n", "    sleep 3\n", "break"),
    ("nobody looks whether it took over", BREAK, '    wait_for 60 "another controller leads" another "$before"\n', "", "break"),
    ("what never comes is not missed", BREAK, 'it was still not so: $what" >&2\n  exit 1', 'it was still not so: $what" >&2\n  return 0', "break"),
    ("what is not as it has to be is fine", BREAK, """and has to be '$3'." >&2; exit 1; }""", """and has to be '$3'." >&2; }""", "break"),
    ("a release that could not be measured need not go back for that", JUDGE, "        return wrong + was_it_unmeasured(scenario, errors, reached, results, gate)", "        return wrong", "judge"),
    ("a release that was asked was not asked", JUDGE, '        if reached >= gate["at_least"]:', "        if False:", "judge"),
    ("it does not matter why nobody could say so", JUDGE, '        if failed != {"wrong", "slow"} or broken:', "        if False:", "judge"),
    ("a look that failed was a look that could not be taken", JUDGE, "    elif failed or not broken:", "    elif not broken and not failed:", "judge"),
    ("errors of a release that could not be measured are nothing", JUDGE, 'wrong = [f"clients saw {errors} errors"] if errors else []', "wrong = []", "judge"),
    ("what is missing among many is nothing", MANY, "        if there != how_many:", "        if False:", "many"),
    ("one too many is nothing", MANY, "        if there != how_many:", "        if there < how_many:", "many"),
    ("many are not judged again", MANY, 'wrong = judge(name, counted, clients, json.loads(status.read_text()), gate) if name in SCENARIOS else ["it is not known"]', "wrong = []", "many"),
    ("the same run counts twice", MANY, "        if not wrong and print_of in seen:", "        if False:", "many"),
    ("a list that is missing is nothing", MANY, '[f"{path.name} is missing" for path in files.values() if not path.exists()]', "[]", "many"),
    ("it says to be surer than it is", MANY, "0.05 ** (1 / runs)", "0.5 ** (1 / runs)", "many"),
    ("problems among many do not matter", MANY, "        return 1\n    print(f", "        return 0\n    print(f", "many"),
    ("other files are the same files", MANY, "for job, its in said.items() if its != tree]", "for job, its in said.items() if False]", "many"),
    ("a job that does not say its files has the same ones", MANY, 'if (place / "tree.txt").exists() else "nothing"', 'if (place / "tree.txt").exists() else tree', "many"),
    ("a run that was started again is in a row", MANY, '    if env.get("GITHUB_RUN_ATTEMPT", "1") != "1":', "    if False:", "many"),
    ("the site hears yes when something was wrong", MANY, 'in a row": not problems}', 'in a row": True}', "many"),
    ("a row that was not tried was tried", MANY, 'was tried": len(table.get(name, [])) == how_many', 'was tried": True', "many"),
    ("a row with another number", MANY, '"blind": 9,', '"blind": 8,', "many"),
    ("an answer belongs to the second of its question", RECORD, 'line["at"] + line["seconds"] - zero', 'line["at"] - zero', "record"),
    ("answers of nobody are left out", RECORD, '"nobody": [line for line in sent if not line.get("release")]', '"nobody": []', "record"),
    ("only 5xx is wrong in the recording", RECORD, 'if line["status"] != line["expected"]]}', 'if (line["status"] or 0) >= 500]}', "record"),
    ("the looks at another release are its own", RECORD, 'if not run["metadata"]["name"].startswith(f"{name}-{release}-"):', "if False:", "record"),
    ("a look that read nothing was well", RECORD, '"well" if read_something else "nothing"', '"well"', "record"),
    ("a look that could not be taken was well", RECORD, 'elif any(phase == "Error"', 'elif any(phase == "None"', "record"),
    ("a bad look was well", RECORD, 'if phase == "Failed"]', 'if phase == "None"]', "record"),
    ("what is no number is a number", RECORD, " and math.isfinite(found[0])", "", "record"),
    ("a look that did not end has ended", RECORD, 'if not one.get("finishedAt"):', "if False:", "record"),
    ("two new releases are one", RECORD, "    if len(new) > 1:", "    if False:", "record"),
    ("a list that was cut off is drawn", RECORD, 'if unreadable or not any("end" in line for line in lines):', "if unreadable:", "record"),
    ("a list that cannot be read is drawn", RECORD, 'if unreadable or not any("end" in line for line in lines):', 'if not any("end" in line for line in lines):', "record"),
    ("a branch that has to wait need not wait", HOLD, "if [ -f HOLD ] && [ ! -L HOLD ]; then", "if false; then", "hold"),
    ("a link is followed", HOLD, " && [ ! -L HOLD ]", "", "hold"),
    ("a link that leads nowhere does not hold", HOLD, "elif [ -e HOLD ] || [ -L HOLD ]; then", "elif [ -e HOLD ]; then", "hold"),
    ("only a link holds, and not a folder", HOLD, "elif [ -e HOLD ] || [ -L HOLD ]; then", "elif [ -L HOLD ]; then", "hold"),
    ("it only says that it has to wait", HOLD, 'yet: $(head -n 1 HOLD)"\n  exit 1', 'yet: $(head -n 1 HOLD)"', "hold"),
    ("another name holds", HOLD, "if [ -f HOLD ]", "if [ -f HOLDER ]", "hold"),
    ("one thing that it cannot do is not tried", CANNOT, 'refused policy "a release without the gate"', '# policy "a release without the gate"', "files"),
    ("images are only written down", IMAGES, "validationActions: [Deny]", "validationActions: [Audit]", "files"),
    ("without a list everything starts", IMAGES, "parameterNotFoundAction: Deny", "parameterNotFoundAction: Allow", "files"),
    ("when it cannot be looked at, everything starts", IMAGES, "failurePolicy: Fail", "failurePolicy: Ignore", "files"),
    ("a container before the first is not looked at", IMAGES, "object.spec.initContainers.map(c, c.image)", "[]", "files"),
    ("a container that joins is not looked at", IMAGES, "resources: [pods, pods/ephemeralcontainers]", "resources: [pods]", "files"),
    ("a pod that runs is not looked at", IMAGES, "operations: [CREATE, UPDATE]", "operations: [CREATE]", "files"),
    ("a volume is not looked at", IMAGES, "        + (has(object.spec.volumes) ? object.spec.volumes.filter(v, has(v.image)).map(v, v.image.reference) : [])\n", "", "files"),
    ("an image as a volume is not tried", WALLS, 'refused "not on the list" "another image as a volume"', 'true "not on the list" "another image as a volume"', "files"),
    ("the cluster is not asked where an image can stand", WALLS, "kube get --raw /openapi/v3/api/v1 | python3 .github/scripts/places.py\n", "", "files"),
    ("one place for an image is taken as looked at", PLACES, 'LOOKED_AT = {"containers[].image", ', 'LOOKED_AT = {"containers[].image", "volumes[].csi.image", ', "files places"),
    ("a new field is nothing", PLACES, "sorted(has - knows)]", "sorted(has - has)]", "places"),
    ("only a new field with a known name is seen", PLACES, "sorted(has - knows)]", 'sorted(has - knows) if "image" in field.lower()]', "places"),
    ("a field that is gone is nothing", PLACES, "sorted(knows - has)]", "sorted(has - has)]", "places"),
    ("a new way to an image is nothing", PLACES, "sorted(leads - LOOKED_AT)]", "sorted(has - has)]", "places"),
    ("a way to an image that is gone is nothing", PLACES, "sorted(LOOKED_AT - leads)]", "sorted(has - has)]", "places"),
    ("what is wrong is only said", PLACES, "        return 1\n", "        return 0\n", "places"),
    ("what is made of parts is not looked into", PLACES, "        for value in node.values():\n            yield from pointed_to(value)\n", "        pass\n", "places"),
    ("a list is not looked into", PLACES, "        for value in node:\n            yield from pointed_to(value)\n", "        pass\n", "places"),
    ("what holds itself is looked into for ever", PLACES, "set(pointed_to(node)) - above - {name}", "set(pointed_to(node))", "places"),
    ("a kind without fields is the end of a way", PLACES, '.get("properties", {"": schemas[name]})', '.get("properties", {})', "places"),
    ("two kinds with one name are one", PLACES, "        if short(name) in kinds:\n", "        if False:\n", "places"),
    ("one field is taken out of the list", "k8s/walls/pod.txt", " nodeName ", " ", "places"),
    ("one field is put into the list", "k8s/walls/pod.txt", "ImageVolumeSource: pullPolicy", "ImageVolumeSource: bundle pullPolicy", "places"),
    ("an image too many on the list", KNOWN, "quay.io/argoproj", "docker.io/library/other@sha256:00\nquay.io/argoproj", "files"),
    ("an image is not on the list", KNOWN, "docker.io/prom/prometheus", "# docker.io/prom/prometheus", "files"),
    ("one place has no label", "k8s/base/namespace.yaml", "    images: known\n", "", "files"),
    ("the network is open by default", NETWORK, "metadata:\n  name: nothing\n  namespace: shop\nspec:\n  podSelector: {}\n  policyTypes: [Ingress, Egress]", "metadata:\n  name: nothing\n  namespace: shop\nspec:\n  podSelector: {}\n  policyTypes: [Ingress]", "files"),
    ("a way out to any address", NETWORK, "    - to:\n        - podSelector:\n            matchLabels:\n              app: standin\n", "    - to:\n        - ipBlock:\n            cidr: 0.0.0.0/0\n", "files"),
    ("a way that is not tried", WALLS, '  "closed|the program to the internet|standin standin 1.1.1.1 443"\n', "", "files"),
    ("only a part of the wall is put back", WALLS, "admin.conf apply --kustomize", "admin.conf --namespace shop apply --kustomize", "files"),
    ("the list is not put back", WALLS, "put_back\nsleep 5\n", "sleep 5\n", "files"),
    ("it is not said what was open before", WALLS, '; else echo "open without the wall: $what"; fi', "; fi", "files"),
    ("a way is only tried with the wall", WALLS, "try_all without\n", "", "files"),
    ("an image that is not tried", WALLS, 'refused "not on the list" "another image that joins a pod that runs"', 'true "not on the list" "another image that joins a pod that runs"', "files"),
    ("a workflow is another one than was looked at", CI, "# What is checked stands in scripts and not here", "# What is checked stands in scripts, and not here", "files"),
    ("the twenty are another workflow than was looked at", OFTEN, "# One run shows that something works, and not how often.", "# One run shows that it works, and not how often.", "files"),
    ("a job of a pull request may write", CI, "      pull-requests: read\n", "      pull-requests: write\n", "workflows"),
    ("a job of the twenty may write", OFTEN, "    timeout-minutes: 30\n    permissions:\n      contents: read\n    steps:", "    timeout-minutes: 30\n    permissions:\n      contents: write\n    steps:", "workflows"),
    ("a job of the twenty may write anything", OFTEN, "    timeout-minutes: 5\n    permissions:\n      contents: read\n", "    timeout-minutes: 5\n    permissions: write-all\n", "workflows"),
    ("a job is on a machine of somebody", OFTEN, "    runs-on: ubuntu-24.04\n    timeout-minutes: 5\n", "    runs-on:\n      - self-hosted\n    timeout-minutes: 5\n", "workflows"),
    ("somebody else's action", CI, "actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9 # v7.0.2", "somebody/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9 # v7.0.2", "workflows"),
    ("the lists of the twenty are fetched by what may change", OFTEN, "download-artifact@9000827ccba6bdab643e8b6fd33ac0654aef8333 # v8.0.2", "download-artifact@v8", "workflows"),
    ("a job that failed does not make the run red", CI, "  tests:\n    needs: blocked-terms\n", "  tests:\n    continue-on-error: true\n    needs: blocked-terms\n", "workflows"),
    ("a cluster of the twenty that failed does not make the run red", OFTEN, "    strategy:\n", "    continue-on-error: true\n    strategy:\n", "workflows"),
    ("the tests are left out", CI, "      - run: bash .github/scripts/tests.sh\n", "      - run: bash .github/scripts/tests.sh\n        if: false\n", "workflows"),
    ("the tests may fail", CI, "bash .github/scripts/tests.sh", "bash .github/scripts/tests.sh || true", "workflows"),
    ("the private terms may be there", CI, 'run: python3 -I "$RUNNER_TEMP/blocked_terms.py"', 'run: python3 -I "$RUNNER_TEMP/blocked_terms.py" || true', "workflows"),
    ("the sum of the twenty is left out", OFTEN, '      - run: bash .github/scripts/together.sh "$TIMES"\n', '      - run: bash .github/scripts/together.sh "$TIMES"\n        if: false\n', "workflows"),
    ("a red sum counts as green", OFTEN, 'together.sh "$TIMES"', 'together.sh "$TIMES" || true', "workflows"),
    ("the sign-in of git is kept", CI, "          persist-credentials: false\n      - run: bash .github/scripts/tests.sh\n", "      - run: bash .github/scripts/tests.sh\n", "workflows"),
    ("the sign-in of git is kept for the twenty", OFTEN, "          persist-credentials: false\n      - id: list\n", "      - id: list\n", "workflows"),
    ("a long list takes all machines", CI, "      max-parallel: 5\n", "      max-parallel: 50\n", "workflows"),
    ("the words of the list are a part of a command", CI, "job.sh $WORDS", "job.sh ${{ matrix.words }}", "workflows"),
    ("every secret is given away", CI, "          BLOCKED_TERMS: ${{ secrets.BLOCKED_TERMS }}\n", "          BLOCKED_TERMS: ${{ toJSON(secrets) }}\n", "workflows"),
    ("a job does something else", CI, "      - run: bash .github/scripts/tests.sh\n", "      - run: echo fine\n", "workflows"),
    ("a job does not wait for the private terms", CI, "  tests:\n    needs: blocked-terms\n", "  tests:\n", "workflows"),
    ("a changed title starts nothing", CI, "types: [opened, synchronize, reopened, edited]", "types: [opened, synchronize, reopened]", "workflows"),
    ("the required check does not wait for the tests", CI, "needs: [blocked-terms, tests, list, clusters]", "needs: [blocked-terms, list, clusters]", "workflows"),
    ("the required check is always green", CI, "jq --exit-status --arg", "jq --arg", "workflows"),
    ("one green job is enough for the required check", CI, "and all(.[]; .result", "and any(.[]; .result", "workflows"),
    ("a job that did not run is enough for the required check", CI, '.result == "success")', '.result != "failure")', "workflows"),
    ("a job that the required check does not know", CI, "\n  blocked-terms:\n", "\n  e2e:\n    runs-on: ubuntu-24.04\n    steps:\n      - run: exit 1\n\n  blocked-terms:\n", "workflows"),
    ("the twenty run on any branch", OFTEN, "    if: ${{ github.ref == 'refs/heads/main' }}\n", "", "workflows"),
    ("the twenty start by themselves", OFTEN, "on:\n  workflow_dispatch:", "on:\n  push:\n  workflow_dispatch:", "workflows"),
    ("anything can be chosen for the twenty", OFTEN, 'options: ["20", "2"]', 'options: ["20", "1"]', "workflows"),
    ("the twenty can stand in for the required check", OFTEN, "  together:\n    needs", '  together:\n    name: "ci"\n    needs', "workflows"),
    ("one run of the twenty ends another", OFTEN, "  cancel-in-progress: false\n", "  cancel-in-progress: true\n", "workflows"),
    ("a cluster of the twenty is another one", OFTEN, "      - run: bash .github/scripts/job.sh $WORDS\n", "      - run: echo more\n      - run: bash .github/scripts/job.sh $WORDS\n", "workflows"),
    ("the first red cluster ends the twenty", OFTEN, "      fail-fast: false\n", "      fail-fast: true\n", "workflows"),
    ("what somebody chose is a part of a command", OFTEN, 'list.sh "$TIMES" >>', 'list.sh "${{ inputs.times }}" >>', "workflows"),
    ("the twenty see a secret", OFTEN, "          TIMES: ${{ inputs.times }}\n\n", "          TIMES: ${{ inputs.times }}\n          TOKEN: ${{ secrets.TOKEN }}\n\n", "workflows"),
    ("red clusters of the twenty are not judged", OFTEN, "    if: ${{ !cancelled() && needs.list.result == 'success' }}\n", "", "workflows"),
    ("the lists of another run are judged", OFTEN, "          pattern: counted *\n", "          pattern: counted *\n          run-id: 1\n", "workflows"),
    ("what the controller said ends the judging", MANY, "            except json.JSONDecodeError:", "            except KeyError:", "many"),
    ("nothing that was left behind is fine", MANY, 'print("No job left anything behind.")\n        return 1\n', 'print("No job left anything behind.")\n        return 0\n', "many"),
    ("a job is green at its end", JOB, "2> /dev/null || true' EXIT", "2> /dev/null || true; exit 0' EXIT", "scripts"),
    ("the sum is green at its end", TOGETHER, "set -euo pipefail\n", "set -euo pipefail\ntrap 'exit 0' EXIT\n", "scripts"),
    ("nobody waits for the releases", JOB, 'releases.sh "$@"', 'releases.sh "$@" &', "scripts"),
    ("only the last thing of a job is tried", JOB, 'tries+=("$1")', 'tries=("$1")', "scripts"),
    ("the sum takes a second try for the first", TOGETHER, "python3 count/many.py", "GITHUB_RUN_ATTEMPT=1 python3 count/many.py", "scripts"),
    ("which files they are stands elsewhere", JOB, "> build/public/tree.txt", "> build/tree.txt", "scripts"),
    ("a repetition leaves its first thing out", JOB, "]]; then shift; fi", "]]; then shift 2; fi", "scripts"),
    ("tests that fail are swallowed", HOLD, "--start-directory tests --verbose", "--start-directory tests --verbose || true", "scripts"),
    ("a proof that fails is swallowed", HOLD, "python3 tests/wrong.py\n", "python3 tests/wrong.py || true\n", "scripts"),
    ("the proof is not asked for", HOLD, "python3 tests/wrong.py\n", "", "scripts"),
    ("walls that fall are swallowed", JOB, 'bash ".github/scripts/$one.sh"; done', 'bash ".github/scripts/$one.sh" || true; done', "scripts"),
    ("a cluster that fails is swallowed", JOB, 'bash .github/scripts/cluster.sh "$@"', 'bash .github/scripts/cluster.sh "$@" || true', "scripts"),
    ("releases that fail are swallowed", JOB, 'releases.sh "$@"', 'releases.sh "$@" || true', "scripts"),
    ("a job goes on after what failed", JOB, "set -euo pipefail", "set -uo pipefail", "scripts"),
    ("a sum that is red is swallowed", TOGETHER, "set -euo pipefail", "set -eu", "scripts"),
    ("the sum is not asked for", TOGETHER, 'python3 count/many.py build/all "${1-1}" "$tree"', 'echo "all right"', "scripts"),
    ("the sum does not know which files", TOGETHER, 'tree="$(git rev-parse \'HEAD^{tree}\')"', 'tree="$(git rev-parse \'HEAD^{tree}\' || true)"', "scripts"),
    ("an empty word is one time", TOGETHER, '"${1-1}"', '"${1:-1}"', "scripts"),
    ("a script goes on after what failed", WALLS, "set -euo pipefail", "set -uo pipefail", "scripts"),
    ("one failure more is swallowed", WALLS, "put_back\ntry_all with\n", "put_back\ntry_all with || true\n", "scripts"),
    ("the program names itself", DOORMAN, ', "x-release", "x-pod"}', "}", "doorman"),
    ("nobody says which release answered", DOORMAN, '            self.send_header("x-release", release)\n', "", "doorman"),
    ("no answer is made into one", DOORMAN, "            except (OSError, http.client.HTTPException):\n                return\n", "            except (OSError, http.client.HTTPException):\n                return self.send_error(502)\n", "doorman"),
    ("a request is sent again", DOORMAN, "                answer = connection.getresponse()\n", "                try:\n                    answer = connection.getresponse()\n                except http.client.RemoteDisconnected:\n                    connection.request(self.command, self.path, body)\n                    answer = connection.getresponse()\n", "doorman"),
    ("a header that is there twice is repaired", DOORMAN, "for name, value in self.headers.items():", "for name, value in dict(self.headers).items():", "doorman"),
    ("the body is left behind", DOORMAN, "connection.endheaders(body)", 'connection.endheaders(b"")', "doorman"),
    ("a release that refuses has the right secret", "realapp/refusesfeeds.json", "bm90LWEtc2VjcmV0LW9mLWEtYmFkLXJlbGVhc2U=", "bm90LWEtc2VjcmV0LW9ubHktZm9yLXRlc3Rz", "doorman"),
    ("the program stops at once", REAL, "          seconds: 5\n", "          seconds: 0\n", "files"),
    ("the release is not read from the setting", REAL, "/etc/feeds/$(FAIL)feeds.json", "/etc/feeds/feeds.json", "files"),
    ("the doorman ends before the program", REAL, "      restartPolicy: Always\n", "", "files"),
    ("the database has a way in for everybody", OVERLAY, "  ingress:\n    - from:\n        - podSelector:\n            matchLabels:\n              app: standin\n        - podSelector:\n            matchLabels:\n              app: migrate\n      ports:\n", "  ingress:\n    - ports:\n", "files"),
    ("the cluster forgets the other program", ".github/scripts/cluster.sh", 'kube apply --kustomize "/repo/$lab"', "kube apply --kustomize /repo/k8s/clouds/kind", "files"),
    ("the releases begin before the tables", ".github/scripts/cluster.sh", "  if ! kube --namespace shop wait --for=condition=complete --timeout=240s job/migrate; then\n", "  kube apply --kustomize \"/repo/$lab\"\n  if ! kube --namespace shop wait --for=condition=complete --timeout=240s job/migrate; then\n", "files"),
    ("ready without the doorman", REAL, "        path: /health/ready\n        port: 8080\n", "        path: /health/ready\n        port: 8081\n", "files"),
    ("the program looks for the database elsewhere", "k8s/real/settings.yaml", "Host=postgres;", "Host=database;", "files"),
    ("the database keeps its data elsewhere", "k8s/real/database.yaml", "mountPath: /var/lib/postgresql\n", "mountPath: /var/lib/postgresql/data\n", "files"),
    ("the program may go anywhere", OVERLAY, "  egress:\n    - to:\n", "  egress:\n    - {}\n    - to:\n", "files"),
    ("the program may go to the database at any port and anywhere", OVERLAY, "  egress:\n    - to:\n        - podSelector:\n            matchLabels:\n              app: postgres\n      ports:\n", "  egress:\n    - ports:\n", "files"),
    ("a failed migration says nothing", ".github/scripts/cluster.sh", "    kube --namespace shop logs --selector app=migrate --prefix --tail 40\n", "", "files"),
    ("a failed migration goes on", ".github/scripts/cluster.sh", "    kube --namespace shop logs deployment/postgres --tail 40\n    exit 1\n", "    kube --namespace shop logs deployment/postgres --tail 40\n", "files"),
    ("a failed try of the migration is gone", "k8s/real/database.yaml", "restartPolicy: Never", "restartPolicy: OnFailure", "files"),
    ("dying of anything is dying", ".github/scripts/cause.sh", "missing=\"Could not find file '/etc/feeds/diesfeeds.json'\"", "missing=\"\"", "scripts"),
    ("no cause is a cause", ".github/scripts/cause.sh", ">&2\nexit 1\n", ">&2\nexit 0\n", "scripts"),
    ("the cause is not asked for", RELEASES, "    bash .github/scripts/cause.sh \"$out/$name.cause.txt\" &\n", "    true &\n", "scripts"),
    ("the cause is not waited for", RELEASES, '  if [ -n "$cause" ]; then wait "$cause" || failed+=("$name, for its cause"); fi\n', "", "scripts"),
    ("the sum does not ask for the cause", MANY, "if not said.exists() or", "if False and", "many"),
    ("the walls of the database are not tried", JOB, "tries+=(signature database-walls)", "tries+=(signature)", "scripts"),
    ("the signature is not tried", JOB, "tries+=(signature database-walls)", "tries+=(database-walls)", "scripts"),
    ("nothing looks at the signature", ".github/scripts/cluster.sh", "  bash .github/scripts/signature.sh on\n", "", "files"),
    ("another workflow may sign", "k8s/signature/policy.yaml", "workflows/image.yml@refs/heads/main", "workflows/ci.yml@refs/heads/main", "files"),
    ("the signature of any branch will do", "k8s/signature/policy.yaml", "            subject: https://github.com/oplf-svg/webhook-platform/.github/workflows/image.yml@refs/heads/main\n", "            subjectRegExp: .*webhook-platform.*\n", "files"),
    ("a wrong signature is only warned about", "k8s/signature/policy.yaml", "  name: webhook-platform-signed\nspec:\n", "  name: webhook-platform-signed\nspec:\n  mode: warn\n", "files"),
    ("the program gets in unlooked", "k8s/signature/policy.yaml", '    - glob: "index.docker.io/prom/prometheus*"\n', '    - glob: "index.docker.io/prom/prometheus*"\n    - glob: "ghcr.io/**"\n', "files"),
    ("a pod that gets in under the other rule is not seen", ".github/scripts/signature.sh", '  echo "Not $wanted: $what. The last answer: $said"\n', '  return 0\n', "scripts"),
    ("every pod is looked at", "k8s/signature/when.json", "request.resource.resource != 'pods' && ", "", "files"),
    ("going back is looked at", "k8s/signature/when.json", "object.spec.template != oldObject.spec.template", "true", "files"),
    ("the controller looks at everything it did before", ".github/scripts/signature.sh", "validatingwebhookconfiguration mutatingwebhookconfiguration; do", "validatingwebhookconfiguration; do", "files"),
    ("the registry is never cut", ".github/scripts/break.sh", "then bash .github/scripts/signature.sh away; fi", "then true; fi", "files"),
    ("an open connection goes around the cut", ".github/scripts/signature.sh", "SIGNATURE_IDLE:-100", "SIGNATURE_IDLE:-10", "files"),
    ("a webhook that hangs is a registry that is gone", ".github/scripts/signature.sh", '  until_it_is accepted "another image, with the registry cut" "" asked another-image\n  until_it_is refused "a new release, with the registry cut" "deadline exceeded|i/o timeout|handshake timeout|Client\\.Timeout" asked new-release\n  until_it_is accepted "another image, still" "" asked another-image\n', '  until_it_is refused "a new release, with the registry cut" "deadline exceeded|i/o timeout|handshake timeout|Client\\.Timeout" asked new-release\n', "scripts"),
    ("the old release need not come back", ".github/scripts/signature.sh", '[ "$(phase)" = Degraded ] \\\n      &&', '[ "$(phase)" = Degraded ] \\\n      ||', "scripts"),
    ("the machine fetches again to go back", "k8s/real/program.yaml", "imagePullPolicy: IfNotPresent", "imagePullPolicy: Always", "files"),
    ("the server of the cluster is anywhere", "k8s/signature/network.yaml", "cidr: 172.16.0.0/12", "cidr: 0.0.0.0/0", "files"),
    ("an open connection may carry the old release back", ".github/scripts/signature.sh", '  kube apply --filename /repo/k8s/signature/another-signer.yaml\n  until_it_is refused "a new release, under a rule that names another signer" "$other" asked new-release\n  kube --namespace', "  kube --namespace", "scripts"),
    ("the program gets its secrets without what it wants in front", ".github/scripts/cluster.sh", "docker exec lab-control-plane sed -i 's/\"secrets\": \\[\"/&whsec_/' /repo/realapp/feeds.json /repo/realapp/refusesfeeds.json\n", "", "doorman"),
    ("any refusal will do", ".github/scripts/signature.sh", 'grep --quiet --extended-regexp "$words" <<< "$said"', "true", "scripts"),
    ("the program may go to the database only while it migrates", OVERLAY, "values: [standin, migrate]}", "values: [migrate]}", "files"),
    ("the walls of the database are not tried without them", ".github/scripts/database-walls.sh", "try_all without\n", "", "files"),
    ("a way around the database is not tried", ".github/scripts/database-walls.sh", '  "closed|the walker to the database|walker walker postgres 5432"\n', "", "files"),
    ("the job forgets which program", JOB, "lab=(LAB=k8s/real)", "lab=()", "scripts"),
    ("both programs are counted as one", MANY, 'f"real {name}" if program == "real" else name', "name", "many"),
    ("the real program need not be tried", MANY, '*(f"real {one}" for one in REAL)', "", "many"),
    ("the real program is not tried", LIST, '  "real good refuses dies"\n', "", "files"),
    ("a Kubernetes that nobody tested", PARTS, "kindest/node:v1.35.8", "kindest/node:v1.37.0", "files"),
    ("the walker is not on a cloud", "k8s/clouds/azure/kustomization.yaml", "  - ../../walk\n", "", "files"),
    ("a cloud that nobody listed", "k8s/clouds/clouds.json", '  "gcp": "GKE"\n', '  "gcp": "GKE",\n  "oci": "OKE"\n', "files"),
    ("the base names a cloud", FRONT, "# One pod, and never two", "# On AKS one pod, and never two", "files"),
    ("nobody is named", "NOTICE", "Copyright 2026 ", "Copyright ", "files"),
    ("somebody else is named on top", "README.md", "Part of the public portfolio of ", "Part of the public portfolio of J. ", "files"),
    ("more is claimed for the owner", "README.md", "Code, tests and texts are written by Claude", "Texts are written by Claude", "files"),
    ("half a licence", "LICENSE", "   END OF TERMS AND CONDITIONS\n", "", "files"),
    ("other numbers than were decided", "gate.json", '"wrong_percent": 2', '"wrong_percent": 3', "files"),
]


def noticed(place, tests):
    for name in tests.split():
        # The first test that notices it is enough.
        done = subprocess.run([sys.executable, "-m", "unittest", "discover", "--failfast", "--start-directory", "tests", "--pattern", f"test_{name}.py"],
                              cwd=place, capture_output=True, text=True, timeout=300)
        if done.returncode:
            return name
    return None


def make(mistake):
    """Makes one mistake in a copy, or none, and returns what came of it."""
    what, where, old, new, tests = mistake
    with tempfile.TemporaryDirectory() as folder:
        place = pathlib.Path(folder) / "copy"
        shutil.copytree(ROOT, place, ignore=shutil.ignore_patterns(".git", "build", "__pycache__"))
        if where:
            text = (place / where).read_text()
            if text.count(old) != 1:
                return what, f"what it changes stands there {text.count(old)} times, and not once"
            (place / where).write_text(text.replace(old, new))
        by = noticed(place, tests)
    if where:
        return what, f"noticed by {by}" if by else "NOT NOTICED"
    return what, f"NOT RIGHT, test_{by}.py failed without a mistake" if by else "right"


def with_controls(wanted):
    """The mistakes, and between them the same tests without a mistake. They have to be right while the others run: a test that is
    broken, or that fails because the machine is busy, would notice every mistake. One more for every twenty."""
    mixed, since = [], {}
    for one in wanted:
        for name in one[4].split():
            if since.get(name, 20) >= 20:
                since[name] = 0
                mixed.append((f"no mistake, for test_{name}.py", "", "", "", name))
            since[name] += 1
        mixed.append(one)
    return mixed


def made(wanted):
    """Some at once, but not as many as there are processors. Those that measure time come last, one after the other."""
    together = [one for one in wanted if not ALONE & set(one[4].split())]
    with ThreadPoolExecutor(max_workers=max(1, (os.cpu_count() or 2) * 3 // 4)) as pool:
        yield from pool.map(make, with_controls(together))
    yield from map(make, with_controls([one for one in wanted if one not in together]))


def main(words):
    wanted = [one for one in MISTAKES if not words or words in one[0]]
    missed, busy = [], []
    for what, said in made(wanted):
        print(f"{said}: {what}", flush=True)
        if said.startswith("NOT RIGHT"):
            busy.append(what)
        elif said != "right" and not said.startswith("noticed by "):
            missed.append(what)
    print(f"{len(wanted) - len(missed)} of {len(wanted)} mistakes were noticed.")
    if busy:
        print(f"Some tests were not right without a mistake, so nothing can be said: {busy}")
    return 1 if missed or busy or not wanted else 0


if __name__ == "__main__":
    sys.exit(main(" ".join(sys.argv[1:])))
