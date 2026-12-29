"""Engraves every example in the syntax help. Needs LilyPond installed."""

import shutil
import subprocess

import pytest

from pondlife import diagnostics
from pondlife.syntax import SECTIONS


@pytest.mark.skipif(not shutil.which("lilypond"), reason="LilyPond is not installed")
def test_examples_engrave_without_problems(tmp_path):
    (tmp_path / "part.ily").write_text("{ c'1 }\n")
    examples = {}
    for section in SECTIONS:
        for entry in section.entries:
            name = f"example{len(examples)}.ly"
            examples[name] = entry.code
            code = entry.code
            if section.in_music:
                # The final note is for settings, such as \clef, that need music.
                code = f"\\relative c' {{\n{code}\nc1\n}}"
            version = "" if "\\version" in code else '\\version "2.24.0"\n'
            (tmp_path / name).write_text(f"{version}{code}\n")
    # One process for all the files: most of a run is LilyPond starting up.
    run = subprocess.run(
        ["lilypond", "-dno-print-pages", *examples],
        cwd=tmp_path, capture_output=True, text=True,
    )
    problems = [(examples.get(d.file), d.message) for d in diagnostics.parse(run.stderr)]
    assert not problems
    assert run.returncode == 0, run.stderr
