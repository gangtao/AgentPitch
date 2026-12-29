"""The languages of the interface for tests that run its scripts in QuickJS."""
import json
from pathlib import Path

from src.languages import languages

SCRIPT = Path("src/api/http_server/static/lang.js")


def speak(context, language="en", names=None):
    """Give a QuickJS context `tr` and `Lang`, as every page has them before its own scripts."""
    context.eval(f"""globalThis.AP_LANGUAGES = {json.dumps(languages())}; globalThis.AP_NAMES = {json.dumps(names or {})};
        globalThis.navigator = {{ languages: [{json.dumps(language)}] }};""")
    context.eval(SCRIPT.read_text(encoding="utf-8"))
    return context


