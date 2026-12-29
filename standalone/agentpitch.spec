# PyInstaller: `pyinstaller standalone/agentpitch.spec` in the root of the repository.
from pathlib import Path

from PyInstaller.utils.hooks import collect_all, collect_submodules, copy_metadata

ROOT = Path(SPECPATH).parent
SRC = ROOT / "src"

# `src` is a namespace package and imports many of its parts late, so name them all.
hidden = [".".join(p.relative_to(ROOT).with_suffix("").parts).removesuffix(".__init__") for p in SRC.rglob("*.py")]
datas = [(str(p), str(p.parent.relative_to(ROOT))) for p in SRC.rglob("*")
         if p.is_file() and p.suffix != ".pyc" and (p.suffix != ".py" or p == SRC / "tactic" / "base.py")]
datas += copy_metadata("agent-pitch")
binaries = []
for package in ("quickjs", "wasmtime", "msgpack", "RestrictedPython", "openai", "anthropic", "google.genai", "jinja2", "yaml"):
    d, b, h = collect_all(package)
    datas, binaries, hidden = datas + d, binaries + b, hidden + h
hidden += collect_submodules("uvicorn") + ["_quickjs"]

a = Analysis([str(ROOT / "standalone" / "agentpitch.py")], pathex=[str(ROOT)], datas=datas, binaries=binaries,
             hiddenimports=hidden, excludes=["tkinter", "matplotlib", "numpy.tests", "pytest", "IPython"])
exe = EXE(PYZ(a.pure), a.scripts, [("X utf8=1", None, "OPTION")], exclude_binaries=True, name="agentpitch", console=True,
          icon=None)
COLLECT(exe, a.binaries, a.datas, name="agentpitch")
