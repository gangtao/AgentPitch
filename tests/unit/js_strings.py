"""What a script of the interface writes: its string literals, and the text in its HTML templates."""
import re

_TOKEN = re.compile(r"""
    (?P<comment>//[^\n]*|/\*.*?\*/)
  | (?P<regex>(?<=[=(,:!&|?;{}\[])\s*/(?![/*])(?:\\.|\[(?:\\.|[^\]\n])*\]|[^/\\\n\[])+/[a-z]*)
  | (?P<string>'(?:\\.|[^'\\\n])*'|"(?:\\.|[^"\\\n])*")
  | (?P<tick>`)
  | (?P<open>\{) | (?P<close>\})
""", re.X | re.S)


def literals(source: str) -> list[tuple[str, str, str]]:
    """(kind, text, code before it) of every literal; the text of a template has {} where a value goes in."""
    out: list[tuple[str, str, str]] = []

    def code(at: int, inside: bool) -> int:
        depth = 0
        while token := _TOKEN.search(source, at):
            at = token.end()
            if token["string"]:
                out.append(("string", token["string"][1:-1], source[max(0, token.start("string") - 60):token.start("string")]))
            elif token["tick"]:
                at = template(at)
            elif token["open"]:
                depth += 1
            elif token["close"]:
                if inside and depth == 0:
                    return at
                depth -= 1
        return len(source)

    def template(at: int) -> int:
        text, before = [], source[max(0, at - 61):at - 1]
        while source[at] != "`":
            if source[at] == "\\":
                text.append(source[at:at + 2])
                at += 2
            elif source.startswith("${", at):
                text.append("{}")
                at = code(at + 2, True)
            else:
                text.append(source[at])
                at += 1
        out.append(("template", "".join(text), before))
        return at + 1

    code(0, False)
    return out


_WORD = re.compile(r"[A-Za-z]{2,}")
_SHOWN = re.compile(r"""\s(?:title|aria-label|placeholder|alt|label)="([^"]*)\"""")


def html_texts(html: str) -> list[str]:
    """Words between the tags and in the attributes that people see or hear."""
    html = re.sub(r"<!--.*?-->|<(script|style|svg|code|pre)\b.*?</\1>", "", html, flags=re.S)
    found = [value for value in _SHOWN.findall(html)]
    found += re.sub(r"<[^<>]*>", "\n", html).split("\n")
    return [" ".join(text.split()) for text in found if _WORD.search(text.replace("{}", ""))]
