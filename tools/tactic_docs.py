"""Write the tables of docs/tactics.md from the settings (`python tools/tactic_docs.py`)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.tactic.catalog import reference  # noqa: E402

MARK = "<!-- written by tools/tactic_docs.py from src/tactic -->\n"


def main() -> None:
    page = ROOT / "docs" / "tactics.md"
    text = page.read_text(encoding="utf-8")
    page.write_text(text[:text.index(MARK)] + MARK + "\n" + reference(), encoding="utf-8")


if __name__ == "__main__":
    main()
