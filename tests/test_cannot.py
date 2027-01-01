"""What tries the walker, with a cluster that is only pretended."""

import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from pretended import Pretended  # noqa: E402


class Cannot(Pretended):
    """What the walker must not be able to do."""
    script = "cannot.sh"
    # LETS is a part of the command that is let through all the same, OTHER of one that is refused for another reason, and CHANGES of one
    # that is refused and changes something nevertheless.
    programs = {"docker": r"""#!/bin/sh
shift 7
echo "$*" >> "$PLACE/asked"
all="$*"
case "$all" in *"--as system:serviceaccount:shop:"*) who=$(echo "$all" | sed 's/.*--as system:serviceaccount:shop:\([a-z]*\).*/\1/') ;; *) who=admin ;; esac
has() { case "$all" in *"$1"*) [ -n "$1" ] ;; *) false ;; esac; }
fails() { echo "$1" >&2; exit 1; }
if has "auth can-i"; then
  echo "selfsubjectreviews.authentication.k8s.io   []   []   [create]"
  if [ "$who" = walker ]; then echo "rollouts.argoproj.io   []   [standin]   [${RIGHTS:-get patch}]"; fi
  exit 0
fi
if has "get rollout standin"; then
  now="$(cat "$PLACE/now" 2> /dev/null || echo 'one ')"
  echo "{\"spec\":{\"changed\":\"$(cat "$PLACE/changed" 2> /dev/null)\",\"template\":{\"spec\":{\"containers\":[{\"env\":[{\"value\":\"${now% *}\"},{\"value\":\"${now#* }\"}]}]}}}}"
  exit 0
fi
if has "wait "; then [ "${WELL:-yes}" = yes ] && [ "$(cat "$PLACE/now" 2> /dev/null || echo 'one ')" = "one " ] && exit 0; fails "timed out"; fi
if [ "$who" != walker ]; then fails "asked by nobody that is known: $all"; fi
if has "$LETS"; then exit 0; fi
if has "$CHANGES"; then echo more > "$PLACE/changed"; fi
if has "$OTHER"; then fails "${WITH:-error: there is no such command}"; fi
if has "patch rollout standin --type json"; then
  # The only thing that it may do: these two settings, as a pair that is known.
  if has '/env/0/value","value":"errors"},' && has '/env/1/value","value":"errors"}]'; then
    if [ "${WORKS:-yes}" = yes ]; then echo "errors errors" > "$PLACE/now"; fi
    exit 0
  fi
  if has '/env/0/value","value":"one"},' && has '/env/1/value","value":""}]'; then echo "one " > "$PLACE/now"; exit 0; fi
  fails 'The rollouts "standin" is invalid: ValidatingAdmissionPolicy denied request: it may only change the two settings'
fi
fails 'Error from server (Forbidden): it is forbidden: User "system:serviceaccount:shop:walker" cannot do that'
"""}

    def test_everything_is_refused_and_one_thing_works(self):
        said = self.right()
        self.assertIn("32 things were refused, and the one that is allowed works.\n", said)
        self.assertEqual((said.count("refused by the policy: "), said.count("refused by the right: ")), (18, 14))
        self.assertEqual(self.summary, "- **cannot**: 32 things that the walker tried were refused, and the one that is allowed works.\n")

    def test_something_is_not_refused(self):
        for command, what in (("patch", "another image"), ("busybox\"}]", "another image"), ("annotations", "a note on the Rollout"), ("--subresource status", "waving a release through"),
                              ("delete rollout", "deleting the Rollout"), ("get secrets", "reading Secrets"), ("create token", "a token"), ("--namespace kube-system", "another place")):
            self.red(f"NOT REFUSED: {what}\n", LETS=command)

    def test_something_is_refused_for_another_reason(self):
        self.red("Refused for another reason than policy: fewer pods\n", OTHER="/spec/replicas")
        self.red("Refused for another reason than right: seeing pods\n", OTHER="get pods")
        # A policy that breaks is no refusal, also when it says the right words.
        self.red("Refused for another reason than policy: fewer pods\n", OTHER="/spec/replicas", WITH="denied request: it may not: expression resulted in error")

    def test_something_is_refused_and_changed(self):
        self.red("Something was refused, and changed nevertheless.\n", CHANGES="get pods")

    def test_it_has_other_rights(self):
        self.red("The walker has other rights than it should:\n", RIGHTS="get patch delete")

    def test_what_it_may_do_does_not_work(self):
        self.red("What it may do does not work.\n", WORKS="no")
        self.red("timed out\n", WELL="no")


if __name__ == "__main__":
    unittest.main()
