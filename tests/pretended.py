"""For the scripts that need a cluster: one that is only pretended. Each of them has to end badly when the cluster is not as it has to be,
or when something that it needs fails."""

import os
import pathlib
import shutil
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / ".github" / "scripts"


class Pretended(unittest.TestCase):
    """A folder with the real script, and programs that only pretend. What they are asked is written down."""
    script, programs = "", {}

    def done(self, *words, files=(), **settings):
        with tempfile.TemporaryDirectory() as folder:
            place = pathlib.Path(folder)
            (place / ".github" / "scripts").mkdir(parents=True)
            (place / "bin").mkdir()
            (place / "build" / "public").mkdir(parents=True)
            for name in (self.script, *files):
                shutil.copy(SCRIPTS / name, place / ".github" / "scripts" / name)
            self.more(place)
            for name, text in {"sleep": "#!/bin/sh\n", **self.programs}.items():
                (place / "bin" / name).write_text(text)
                (place / "bin" / name).chmod(0o755)
            (place / "asked").write_text("")
            ended = subprocess.run(["bash", str(place / ".github" / "scripts" / self.script), *words], cwd="/", capture_output=True, text=True, timeout=120,
                                   env={**os.environ, **{name: str(value) for name, value in settings.items()}, "PATH": f"{place / 'bin'}:{os.environ['PATH']}", "PLACE": str(place)})
            self.asked = (place / "asked").read_text().splitlines()
            # All that was put into the cluster, where a pretended program keeps it.
            self.put_in = (place / "all").read_text() if (place / "all").exists() else ""
            self.summary = (place / "build" / "public" / "summary.md").read_text() if (place / "build" / "public" / "summary.md").exists() else ""
        return ended.returncode, ended.stdout + ended.stderr

    def more(self, place):
        """What else has to be in the folder."""

    def right(self, *words, **settings):
        code, said = self.done(*words, **settings)
        self.assertEqual(code, 0, said)
        return said

    def red(self, why, *words, **settings):
        code, said = self.done(*words, **settings)
        self.assertNotEqual(code, 0, f"{settings}: {said}")
        self.assertIn(why, said, settings)
        return said
