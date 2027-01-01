"""What tries the releases, with a cluster that is only pretended."""

import pathlib
import re
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from pretended import Pretended  # noqa: E402


class Releases(Pretended):
    """The releases, one after the other. Which of the parts fails is said by its name."""
    script = "releases.sh"
    programs = {"curl": r"""#!/bin/sh
echo "curl $*" >> "$PLACE/asked"
case "$*" in
  *"/status/release") echo "{\"data\":{\"result\":[{\"metric\":{\"name\":\"standin\",\"phase\":\"${PHASE:-Completed}\"}},{\"metric\":{\"name\":\"other\",\"phase\":\"Paused\"}}]}}" ;;
  *"/lists/answers") [ "$FAILS" != list ] ;;
  *) exit 9 ;;
esac
""", "python3": r"""#!/bin/sh
echo "python3 $*" >> "$PLACE/asked"
case "$1" in
  clients/clients.py) sleep 0; [ "$FAILS" != clients ] ;;
  count/count.py) echo '{}'; [ "$FAILS" != count ] ;;
  count/judge.py) echo "judged: $3"; case " $JUDGE " in *" $3 "*) exit 1 ;; esac ;;
  count/record.py) echo '{"release":"x"}'; [ "$FAILS" != record ] ;;
  *) exit 9 ;;
esac
""", "docker": r"""#!/bin/sh
echo "docker $*" >> "$PLACE/asked"
[ "$FAILS" != docker ]
"""}

    # Whether the program of webhook-platform answers, and not the stand-in.
    program = False

    def more(self, place):
        (place / "break.sh").write_text('echo "break $1" >> "$PLACE/asked"\n[ "$FAILS" != break ]\n')
        (place / ".github" / "scripts" / "cause.sh").write_text('echo "cause $1" >> "$PLACE/asked"\n[ "$FAILS" != cause ]\n')
        if self.program:
            (place / "build" / "public" / "program.txt").write_text("real\n")

    def seconds(self):
        return [line.split("--seconds ")[1].split()[0] for line in self.asked if "clients.py" in line]

    def test_with_the_program_a_good_release_has_more_time(self):
        for self.program, good in ((False, "300"), (True, "360")):
            self.right("good", "errors")
            self.assertEqual(self.seconds(), [good, "130"], self.program)

    def test_with_the_program_dies_has_to_die_of_its_cause(self):
        self.program = True
        self.right("errors", "dies")
        self.assertEqual([line for line in self.asked if line.startswith("cause")], ["cause build/public/dies.cause.txt"])
        said = self.red("Not as it has to be: dies, for its cause\n", "dies", "errors", FAILS="cause")
        # The numbers are judged all the same, and the others are tried.
        self.assertEqual(self.judged(), ["dies", "errors"])
        # The stand-in has no file that could be missing.
        self.program = False
        self.right("dies", FAILS="cause")
        self.assertFalse([line for line in self.asked if line.startswith("cause")])

    def test_the_program_is_not_recorded(self):
        self.program = True
        said = self.right("errors")
        self.assertNotIn("recording", said)
        self.assertFalse([line for line in self.asked if "record.py" in line])

    def judged(self):
        return [line.split()[3] for line in self.asked if line.startswith("python3 count/judge.py")]

    def test_every_release_is_tried_and_judged(self):
        said = self.right("errors", "good", BREAK="")
        self.assertEqual(self.judged(), ["errors", "good"])
        self.assertEqual((said.count("judged: "), said.count('recording: {"release":"x"}\n')), (2, 2))
        self.assertEqual(self.summary, "judged: errors\njudged: good\n")
        # First it is well, then the clients, then both lists, and then the judging.
        order = [re.sub(r"^(curl|python3) .*?(status/release|lists/answers|\w+\.py).*", r"\2", line) for line in self.asked if line.startswith(("curl", "python3"))]
        self.assertEqual(order, ["status/release", "clients.py", "lists/answers", "count.py", "judge.py", "record.py"] * 2)

    def test_one_that_is_not_as_it_has_to_be(self):
        for wrong, left in (("errors", "good"), ("good", "errors")):
            said = self.red(f"Not as it has to be: {wrong}\n", "errors", "good", JUDGE=wrong)
            # The others are tried all the same.
            self.assertEqual(self.judged(), ["errors", "good"])
        self.red("Not as it has to be: errors good\n", "errors", "good", JUDGE="errors good")

    def test_something_that_it_needs_fails(self):
        for part in ("clients", "list"):
            self.red("", "errors", "good", FAILS=part)
            self.assertEqual(self.judged(), [], part)

    def test_a_count_that_is_not_right_is_for_the_judge(self):
        self.right("errors", FAILS="count")
        self.assertEqual(self.judged(), ["errors"])

    def test_what_only_is_looked_at_decides_nothing(self):
        for part in ("docker", "record"):
            self.right("errors", FAILS=part)
            self.assertEqual(self.judged(), ["errors"])

    def test_a_part_that_was_not_taken_away(self):
        for name in ("restarted", "blind"):
            self.red("", name, FAILS="break", BREAK="break.sh")
            self.assertIn(f"break {name}", self.asked)
            self.assertEqual(self.judged(), [])
        self.right("restarted", BREAK="break.sh")
        self.assertIn("break restarted", self.asked)
        self.assertEqual(self.judged(), ["restarted"])

    def test_the_one_before_never_became_well(self):
        self.red("It never became well: Degraded\n", "errors", PHASE="Degraded")
        self.assertEqual(self.judged(), [])

    def test_nothing_to_try_or_nothing_that_is_known(self):
        self.assertEqual(self.done()[0], 2)
        self.red("There is no release called other.\n", "other")

    def test_hardly_anybody_asks_one_of_them(self):
        self.right("unasked", "errors")
        self.assertEqual([line.split("--rate ")[1].split()[0] for line in self.asked if "clients.py" in line], ["2", "50"])


if __name__ == "__main__":
    unittest.main()
