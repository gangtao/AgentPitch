"""Write the tables of docs/tactics.md and its translations from the settings (`python tools/tactic_docs.py`)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.tactic.catalog import reference  # noqa: E402

MARK = "<!-- written by tools/tactic_docs.py from src/tactic -->\n"
PAGES = {"tactics.md": "en", "tactics.zh-CN.md": "zh"}


def main() -> None:
    for name, language in PAGES.items():
        page = ROOT / "docs" / name
        text = page.read_text(encoding="utf-8")
        page.write_text(text[:text.index(MARK)] + MARK + "\n" + reference(language=language), encoding="utf-8")


if __name__ == "__main__":
    main()
