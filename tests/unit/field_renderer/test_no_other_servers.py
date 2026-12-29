"""The interface and exported replays work without the internet: they load nothing from other servers."""
import base64
import re
from pathlib import Path

import pytest

STATIC = Path("src/api/http_server/static")
VIEWER = Path("tools/match-viewer.html")
LOADED = re.compile(r"""(?:<link[^>]+href=|<script[^>]+src=|<img[^>]+src=|url\(|@import\s+)["']?(https?:)?//""")


@pytest.mark.parametrize("page", [VIEWER, *sorted(STATIC.glob("*.html")), *sorted(STATIC.glob("*.css"))], ids=lambda p: p.name)
def test_nothing_comes_from_another_server(page):
    assert not LOADED.search(page.read_text(encoding="utf-8"))


def test_the_fonts_are_there_with_their_licences():
    files = re.findall(r"url\((fonts/[\w.-]+)\)", (STATIC / "fonts.css").read_text(encoding="utf-8"))
    assert len(files) == 4
    for name in files:
        assert (STATIC / name).read_bytes()[:4] == b"wOF2"
    assert len(list((STATIC / "fonts").glob("*-LICENSE.txt"))) == 2


def test_exported_replays_carry_the_same_fonts():
    css, viewer = (STATIC / "fonts.css").read_text(encoding="utf-8"), VIEWER.read_text(encoding="utf-8")
    files = re.findall(r"url\((fonts/[\w.-]+)\)", css)
    inside = re.findall(r"url\(data:font/woff2;base64,([^)]+)\)", viewer)
    assert [base64.b64decode(data) for data in inside] == [(STATIC / name).read_bytes() for name in files]


@pytest.mark.parametrize("page", [STATIC / "index.html", VIEWER], ids=lambda p: p.name)
def test_phones_show_the_layout_for_narrow_windows(page):
    """A fixed width of 1440 made phones shrink the desktop page until nobody could read it."""
    assert '<meta name="viewport" content="width=device-width, initial-scale=1">' in page.read_text(encoding="utf-8")
