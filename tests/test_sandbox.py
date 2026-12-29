"""What a score can reach. These tests need LilyPond and Bubblewrap."""

import os
import shutil
import socket

import pytest

from pondlife import sandbox
from pondlife.engraver import Engraver
from tests.test_pondlife import GOOD, engrave

pytestmark = pytest.mark.skipif(
    not (shutil.which("lilypond") and shutil.which("bwrap")),
    reason="LilyPond or Bubblewrap is not installed",
)


@pytest.fixture
def home(tmp_path, monkeypatch):
    home = tmp_path / "home"
    (home / "scores").mkdir(parents=True)
    monkeypatch.setenv("HOME", str(home))
    return home


def shell(script, folder):
    """Run a shell script from a score; return its output."""
    quoted = script.replace("\\", "\\\\").replace('"', '\\"')
    text = (
        '\\version "2.24.0"\n#(system "exec 2>&1; ' + quoted + '; echo END")\n'
        + GOOD
    )
    (result,) = engrave((text, "a.ly", folder and str(folder)))
    assert result.ok and result.pdfs, result.log
    assert "END" in result.log
    return result.log


def test_files_outside_the_folder_do_not_exist(home):
    (home / "secret").write_text("PRIVATE")
    (home / "scores" / "notes").write_text("READABLE")
    log = shell(f"cat {home}/scores/notes; cat {home}/secret /etc/passwd",
                home / "scores")
    assert "READABLE" in log
    assert "PRIVATE" not in log and "root:" not in log


def test_folder_is_read_only(home):
    victim = home / "scores" / "b.ly"
    victim.write_text("music")
    shell(f"rm -f {victim}; echo x > {victim}; echo x > {home}/scores/new; "
          f"echo x > {home}/new", home / "scores")
    assert victim.read_text() == "music"
    assert os.listdir(home) == ["scores"]
    assert os.listdir(home / "scores") == ["b.ly"]


def test_score_in_home_exposes_only_lilypond_files(home):
    (home / "secret").write_text("PRIVATE")
    (home / "scores" / "c.ily").write_text("PRIVATE")
    (home / "part.ily").write_text("tune = { c'1 }\n")
    log = shell(f"cat {home}/secret {home}/scores/c.ily {home}/part.ily", home)
    assert "tune" in log and "PRIVATE" not in log


def test_no_network_processes_or_environment(home, monkeypatch):
    monkeypatch.setenv("SECRET_TOKEN", "PRIVATE")
    with socket.create_server(("127.0.0.1", 0)) as server:
        port = server.getsockname()[1]
        log = shell(
            f"python3 -c 'import socket; socket.create_connection("
            f"(\"127.0.0.1\", {port}), 2); print(\"CONN\" + \"ECTED\")'; "
            f"ls -d /proc/{os.getpid()} && echo VISIBLE; env", None)
    assert "Error" in log  # Python did run
    assert "CONNECTED" not in log
    assert "VISIBLE" not in log and "PRIVATE" not in log


def test_planted_links_and_pipes_are_ignored(home):
    (home / "secret.pdf").write_text("PRIVATE")
    text = (
        '\\version "2.24.0"\n#(system "cd ' "$(dirname $PWD)/out"
        f' && ln -s {home}/secret.pdf x.pdf && mkfifo y.pdf && echo PLANTED")\n'
        + GOOD
    )
    (result,) = engrave((text, "a.ly", str(home / "scores")))
    assert "PLANTED" in result.log
    assert len(result.pdfs) == 1 and result.pdfs[0].startswith(b"%PDF-")


def test_symbolic_link_to_folder(home):
    (home / "scores" / "part.ily").write_text("tune = { c'1 }\n")
    (home / "link").symlink_to(home / "scores")
    text = '\\version "2.24.0"\n\\include "part.ily"\n\\score { \\tune }\n'
    (result,) = engrave((text, "a.ly", str(home / "link")))
    assert result.ok, result.log


@pytest.mark.parametrize("written", ["../common", "../link", "inner", "{home}/link"])
def test_include_from_another_folder_needs_permission(home, written):
    (home / "common").mkdir()
    (home / "common" / "b.ily").write_text("tune = { c'1 }\n")
    (home / "link").symlink_to(home / "common")
    (home / "scores" / "inner").symlink_to(home / "common")
    text = (
        f'\\version "2.24.0"\n\\include "{written.format(home=home)}/b.ily"\n'
        '\\include "missing.ily"\n\\score { \\tune }\n'
    )
    folder = str(home / "scores")
    (result,) = engrave((text, "a.ly", folder))
    assert not result.ok
    assert [os.path.realpath(f) for f in result.blocked] == [str(home / "common")]

    text = text.replace('\\include "missing.ily"\n', "")
    (result,) = engrave((text, "a.ly", folder, result.blocked))
    assert result.ok, result.log
    assert not result.blocked


def test_nothing_runs_without_a_working_sandbox(home, tmp_path, monkeypatch):
    broken = tmp_path / "bin"
    broken.mkdir()
    (broken / "bwrap").write_text("#!/bin/sh\necho 'bwrap: No permission' >&2\nexit 1\n")
    (broken / "bwrap").chmod(0o755)
    monkeypatch.setenv("PATH", f"{broken}:{os.environ['PATH']}")
    (result,) = engrave((GOOD, "a.ly", None))
    assert not result.ok and not result.pdfs
    assert result.diagnostics[0].message == "The sandbox failed: bwrap: No permission"

    monkeypatch.setattr(sandbox, "available", lambda: False)
    assert Engraver.missing_program() == "bubblewrap"
