"""The program that brings its own Python, and pages that need no other server (issue #314)."""
import re
import runpy
import sys
from pathlib import Path

import pytest

START = "standalone/agentpitch.py"


@pytest.fixture
def started(monkeypatch, tmp_path):
    """What the start script hands to the command line."""
    def _start(*args, **env):
        for key, value in ({"AGENTPITCH_NO_BROWSER": "1", "AGENTPITCH_DATA": str(tmp_path / "data")} | env).items():
            monkeypatch.setenv(key, value)
        seen = []
        monkeypatch.setattr("src.cli.main", lambda: seen.append(list(sys.argv)))
        monkeypatch.setattr(sys, "argv", ["agentpitch", *args])
        runpy.run_path(START)["main"]()
        return seen[0]
    return _start


def test_the_app_can_start_matches_with_the_program_itself(started):
    """The server starts `sys.executable -m src.cli run …`; in the program that is the program."""
    assert started("-m", "src.cli", "run", "--config", "x.yaml") == ["agentpitch", "run", "--config", "x.yaml"]
    assert started("pack", "list") == ["agentpitch", "pack", "list"]


def test_without_arguments_it_starts_the_server(started, tmp_path):
    argv = started()
    assert argv[1:3] == ["serve", "--port"] and argv[-2:] == ["--data-dir", str(tmp_path / "data")]
    assert (tmp_path / "data").is_dir()


@pytest.mark.parametrize("page", ["src/api/http_server/static/index.html", "tools/match-viewer.html"])
def test_pages_load_nothing_from_other_servers(page):
    html = Path(page).read_text(encoding="utf-8")
    assert not re.findall(r'<(?:link|script)[^>]*(?:href|src)="(?:https?:)?//[^"]*"', html)
    if "match-viewer" in page:
        assert html.count("data:font/woff2;base64,") == 4
    else:
        for font in Path("src/api/http_server/static/fonts/fonts.css").read_text().split("url(")[1:]:
            assert (Path("src/api/http_server/static/fonts") / font.split(")")[0]).is_file()
