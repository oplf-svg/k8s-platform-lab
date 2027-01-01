"""What tries the two walls, with a cluster that is only pretended."""

import pathlib
import shutil
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from pretended import ROOT, Pretended  # noqa: E402


class Walls(Pretended):
    """The two walls. HOLE is the place for an image that is not looked at, and the others are said where they are used."""
    script = "walls.sh"
    programs = {"python3": """#!/bin/sh
cat > /dev/null
echo "$*" >> "$PLACE/asked"
echo "${PLACES:-each is looked at}"
[ -z "$PLACES" ]
""", "docker": r"""#!/bin/sh
shift
if [ "$1" = --interactive ]; then shift; fi
shift 4
echo "$*" >> "$PLACE/asked"
all="$*"
has() { case "$all" in *"$1"*) true ;; *) false ;; esac; }
fails() { echo "$1" >&2; exit 1; }
case "$all" in *"$STOPS"*) [ -z "$STOPS" ] || fails "it stops here: $STOPS" ;; esac
says() { # the words of a refusal: SAYS for each of them, or only for the one that SAYS_AT counts
  n=$(( $(cat "$PLACE/refusals" 2> /dev/null || echo 0) + 1 ))
  echo "$n" > "$PLACE/refusals"
  if [ -n "$SAYS" ] && { [ -z "$SAYS_AT" ] || [ "$SAYS_AT" = "$n" ]; }; then echo "$SAYS"; else echo "$1"; fi
}
looked_at() { # at which place, the image
  if [ "$HOLE" = "$1" ]; then return 0; fi
  if [ -f "$PLACE/no-list" ]; then if [ "$HOLE" = no-list ]; then return 0; fi; fails "$(says "no params found for policy binding with Deny")"; fi
  if [ "$LIST" = other ] || ! grep -q -x -F -- "$2" "$PLACE/k8s/walls/images.txt"; then fails "$(says "denied request: not on the list: $2")"; fi
}
if has "apply --kustomize"; then
  if [ "${BACK:-yes}" = yes ]; then rm -f "$PLACE/no-list"; fi
  rm -f "$PLACE/no-wall"
elif has "delete configmap known-images"; then
  touch "$PLACE/no-list"
elif has "delete networkpolicy --all"; then
  touch "$PLACE/no-wall"
elif has "--selector app="; then
  name="${all#*--selector app=}"
  echo "pod/${name%% *}-1"
elif has "get --raw"; then
  echo "{}"
elif has "create --dry-run=server"; then
  cat > "$PLACE/pod"
  for image in $(jq -r '.spec.containers[].image' "$PLACE/pod"); do looked_at containers "$image"; done
  for image in $(jq -r '.spec.initContainers[]?.image' "$PLACE/pod"); do looked_at before "$image"; done
  for image in $(jq -r '.spec.volumes[]?.image.reference' "$PLACE/pod"); do looked_at volumes "$image"; done
elif has "patch pod/front-1"; then
  looked_at runs "$(echo "${all##*--patch }" | jq -r '.[0].value')"
elif has "get pod/front-1 --output json"; then
  echo '{"spec":{}}'
elif has "replace --raw /api/v1/namespaces/shop/pods/front-1/ephemeralcontainers?dryRun=All"; then
  looked_at joins "$(jq -r '.spec.ephemeralContainers[0].image')"
elif has "exec pod/"; then
  # Who, and where to: the last words of the command.
  who="${all#*exec pod/}"; who="${who%%-1 *}"
  to="$(echo "$all" | tr '\n' ' ' | awk '{print $(NF-1), $NF}')"
  if [ -f "$PLACE/no-wall" ]; then
    if [ "$STAYS" = "$who $to" ]; then echo closed; else echo open; fi
  else
    case "$who $to" in "front standin 80" | "front prometheus 9090" | "walker tally 9100" | "walker kubernetes.default.svc 443") is=open ;; *) is=closed ;; esac
    if [ "$TURNED" = "$who $to" ] || [ "$TURNED" = all ]; then if [ $is = open ]; then is=closed; else is=open; fi; fi
    echo $is
  fi
else
  fails "asked for something that is not known: $all"
fi
"""}

    def more(self, place):
        (place / "k8s" / "walls").mkdir(parents=True)
        shutil.copy(ROOT / "k8s" / "walls" / "images.txt", place / "k8s" / "walls" / "images.txt")

    def test_all_of_it_is_as_it_has_to_be(self):
        said = self.right()
        self.assertIn("23 things were tried at the two walls, and each was as it has to be.\n", said)
        self.assertEqual([said.count(words) for words in ("\nlet through: ", "\nrefused: ", "\nclosed: ", "\nopen: ", "\nopen without the wall: ")], [3, 8, 8, 4, 12])
        self.assertEqual(self.summary, "- **walls**: 23 things were tried at the two walls, and each was as it has to be.\n")
        # Where an image can stand is asked first.
        first = [number for number, line in enumerate(self.asked) if "create --dry-run=server" in line][0]
        self.assertIn(".github/scripts/places.py", self.asked[:first])
        self.assertIn("--namespace shop get --raw /openapi/v3/api/v1", self.asked[:first])

    def test_a_place_for_an_image_is_not_looked_at(self):
        for hole, what in (("containers", "an image that is not on the list"), ("before", "another image before the first one"), ("runs", "another image in a pod that runs"),
                           ("joins", "another image that joins a pod that runs"), ("volumes", "another image as a volume"), ("no-list", "an image from the list, when there is no list")):
            self.red(f"NOT REFUSED: {what}\n", HOLE=hole)

    def test_an_image_is_refused_for_another_reason(self):
        self.red("Refused for another reason: an image that is not on the list\n", SAYS="there is no such image")
        self.red("Refused for another reason: an image that is not on the list\n", SAYS="not on the list: resulted in error")

    def test_each_refusal_has_to_give_its_own_reason(self):
        # Words that a looser look would take: "denied request" and "params found", and neither of the two reasons.
        for number, what in enumerate(("an image that is not on the list", "an image from the list without its fingerprint", "an image from the list with another fingerprint",
                                       "another image before the first one", "another image in a pod that runs", "another image that joins a pod that runs",
                                       "another image as a volume", "an image from the list, when there is no list"), 1):
            with self.subTest(what):
                said = self.red(f"Refused for another reason: {what}\n", SAYS="denied request: params found, and another policy said no", SAYS_AT=number)
                self.assertEqual(said.count("\nrefused: "), number - 1)

    def test_a_part_of_it_fails(self):
        # Nothing comes after these.
        for part in ("delete configmap known-images", "apply --kustomize", "delete networkpolicy --all"):
            with self.subTest(part):
                said = self.red(f"it stops here: {part}\n", STOPS=part)
                self.assertIn(part, self.asked[-1])
                self.assertNotIn("things were tried", said)
        # These are asked beside something else or again, so it is only red, and says nothing of the walls.
        for part in ("get --raw /openapi/v3/api/v1", "exec pod/standin-1"):
            with self.subTest(part):
                said = self.red(f"it stops here: {part}\n", STOPS=part)
                self.assertNotIn("things were tried", said)
                self.assertEqual(self.summary, "")

    def test_an_image_from_the_list_is_refused(self):
        self.red("NOT LET THROUGH: an image from the list\n", LIST="other")
        self.red("NOT LET THROUGH: an image from the list, when the list is there again\n", BACK="no")

    def test_a_place_for_an_image_that_nobody_knows(self):
        said = self.red("A field that nobody has looked at: Volume.bundle\n", PLACES="A field that nobody has looked at: Volume.bundle")
        self.assertNotIn("let through", said)

    def test_a_way_that_was_never_open(self):
        for way, what in (("standin prometheus 9090", "the program to Prometheus"), ("walker kubernetes.default.svc 443", "the walker to the cluster")):
            said = self.red(f"without the wall, {what} is closed, and has to be open\n", STAYS=way)
            self.assertNotIn("things were tried", said)

    def test_a_way_that_is_not_as_it_has_to_be(self):
        self.red("with the wall, the program to Prometheus is open, and has to be closed\n", TURNED="all")
        for way, what, wanted in (("standin prometheus 9090", "the program to Prometheus", "closed"), ("walker 1.1.1.1 443", "the walker to the internet", "closed"),
                                  ("front standin 80", "the front to the program", "open"), ("walker kubernetes.default.svc 443", "the walker to the cluster", "open")):
            said = self.red(f"with the wall, {what} is {'open' if wanted == 'closed' else 'closed'}, and has to be {wanted}\n", TURNED=way)
            self.assertNotIn("things were tried", said)


if __name__ == "__main__":
    unittest.main()
