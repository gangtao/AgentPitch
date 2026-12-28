"""Tactics packs: teams with their strategies in one file (issue #281).

A pack is a zip file:

    pack.yaml               format, id, name, version, kind and who made it
    teams/<slug>.yaml       a squad as Design → Teams saves it
    strategies/<name>.py    .py, .js, .rs, or .yaml for a described tactic
    configs/<name>.yaml     optional match configs these teams were made for

Installing copies the files into the libraries of the data folder, so matches,
cups and leagues find them like any other team. `packs/<id>.json` remembers what
came from the pack: that is how an update or a removal tells the pack's files
from those the user has made or changed.

A pack comes from somebody else. Only the files above are read, names and sizes
are limited, and nothing is written before everything has been checked.
Pure file access without engine code, so the API layer may use it (ADR-0006).
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import re
import zipfile
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

import yaml

from src import team_library
from src.tactic import check_tactic
from src.strategy_library import (
    StrategyLibraryMeta, library_dir, meta_path, write_strategy,
)

FORMAT = 1
SUFFIX = ".pitchpack"
KINDS = ("club", "league", "tournament", "collection")
MAX_BYTES = 30_000_000        # the file, and also its content once unpacked
MAX_FILES = 1000
MAX_FILE = 1_000_000
LANGUAGES = {".py": "python", ".js": "javascript", ".rs": "rust", ".yaml": "tactic"}

_ID = re.compile(r"[a-z0-9][a-z0-9_-]{0,63}")
_VERSION = re.compile(r"[0-9A-Za-z][0-9A-Za-z.+-]{0,31}")
_FILES = {
    "team": re.compile(r"teams/([a-z0-9_-]{1,64})\.yaml"),
    "strategy": re.compile(r"strategies/([A-Za-z0-9_-]{1,64})(\.py|\.js|\.rs|\.yaml)"),
    "config": re.compile(r"configs/([A-Za-z0-9_-]{1,64})\.yaml"),
}
_IGNORED = re.compile(r"__MACOSX/.*|(.*/)?\.DS_Store|README\.md|LICENSE(\.md|\.txt)?")
_TEXTS = {"name": 80, "description": 2000, "author": 120, "season": 40, "license": 80}

Check = Callable[[str, dict], None]     # (kind of file, content) → raises ValueError


class PackError(ValueError):
    """The pack cannot be read, installed or removed. The message is for people."""


class PackConflict(PackError):
    """Files of the same name are the user's own. `items`: {"kind", "name", "why"}."""

    def __init__(self, items: list[dict]):
        super().__init__("These are already in your library: " + ", ".join(f"{i['kind']} {i['name']}" for i in items))
        self.items = items


@dataclass(frozen=True)
class Pack:
    info: dict
    files: dict[str, bytes] = field(repr=False)      # path in the pack → content

    def names(self, kind: str) -> list[str]:
        return sorted(m[1] for m in map(_FILES[kind].fullmatch, self.files) if m)


# ---------- reading ----------

def _yaml(data: bytes, path: str) -> dict:
    try:
        content = yaml.safe_load(data.decode("utf-8"))
    except (yaml.YAMLError, UnicodeDecodeError, RecursionError) as error:
        raise PackError(f"{path} cannot be read: {str(error).splitlines()[0]}") from error
    if not isinstance(content, dict):
        raise PackError(f"{path} cannot be read")
    return content


def _info(raw: dict) -> dict:
    if raw.get("format") != FORMAT:
        raise PackError(f"This version of Agent Pitch reads packs of format {FORMAT}; this one has format {raw.get('format')!r}")
    info = {"format": FORMAT, "id": str(raw.get("id", "")), "version": str(raw.get("version", "")), "kind": raw.get("kind")}
    if not _ID.fullmatch(info["id"]):
        raise PackError("pack.yaml: id needs lower-case letters, digits, _ and -")
    if not _VERSION.fullmatch(info["version"]):
        raise PackError("pack.yaml: version is missing or has other characters than letters, digits, . + and -")
    if info["kind"] not in KINDS:
        raise PackError(f"pack.yaml: kind is one of {', '.join(KINDS)}")
    for key, longest in _TEXTS.items():
        text = " ".join(str(raw.get(key) or "").split())
        if len(text) > longest:
            raise PackError(f"pack.yaml: {key} is longer than {longest} characters")
        if text:
            info[key] = text
    if "name" not in info:
        raise PackError("pack.yaml: name is missing")
    return info


def _unzip(data: bytes) -> dict[str, bytes]:
    if len(data) > MAX_BYTES:
        raise PackError(f"The file is larger than {MAX_BYTES // 1_000_000} MB")
    files, total = {}, 0
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            entries = [e for e in archive.infolist() if not e.is_dir() and not _IGNORED.fullmatch(e.filename)]
            if len(entries) > MAX_FILES:
                raise PackError(f"The pack has more than {MAX_FILES} files")
            for entry in entries:
                name = entry.filename
                if name != "pack.yaml" and not any(p.fullmatch(name) for p in _FILES.values()):
                    raise PackError(f"The pack contains {name!r}, which does not belong into a pack")
                if name in files:
                    raise PackError(f"The pack contains {name} twice")
                with archive.open(entry) as stream:
                    content = stream.read(MAX_FILE + 1)      # the size in the header can be wrong
                total += len(content)
                if len(content) > MAX_FILE or total > MAX_BYTES:
                    raise PackError(f"{name} is too large")
                files[name] = content
    except (zipfile.BadZipFile, RuntimeError, NotImplementedError, EOFError, OSError, ValueError) as error:
        if isinstance(error, PackError):
            raise
        raise PackError("This is not a tactics pack, or it is damaged") from error
    return files


def read_pack(data: bytes, check: Check | None = None) -> Pack:
    """Read and check a pack. `check` validates teams and configs like the editor does."""
    files = _unzip(data)
    if "pack.yaml" not in files:
        raise PackError("This is not a tactics pack: pack.yaml is missing")
    pack = Pack(_info(_yaml(files.pop("pack.yaml"), "pack.yaml")), files)
    teams, strategies = pack.names("team"), pack.names("strategy")
    if not teams:
        raise PackError("The pack has no teams")
    if len(set(strategies)) < len(strategies):
        raise PackError("The pack has two strategies of the same name")
    for name in files:
        kind = next(k for k, p in _FILES.items() if p.fullmatch(name))
        if kind == "strategy":
            try:
                text = files[name].decode("utf-8")
            except UnicodeDecodeError as error:
                raise PackError(f"{name} is not a text file") from error
            problem = check_tactic(text) if name.endswith(".yaml") else None
            if problem:
                raise PackError(f"{name}: {problem}")
            continue
        content, stem = _yaml(files[name], name), Path(name).stem
        if check:
            try:
                check(kind, content)
            except ValueError as error:
                raise PackError(f"{name}: {error}") from error
        if kind == "team":
            if content.get("team_id") != stem:
                raise PackError(f"{name}: team_id must be {stem}")
            if content.get("strategy") and content["strategy"] not in strategies:
                raise PackError(f"{name}: its strategy {content['strategy']} is not in the pack")
        else:
            missing = [content.get(side) for side in ("team_a", "team_b") if content.get(side) not in teams]
            if missing:
                raise PackError(f"{name}: team {missing[0]} is not in the pack")
    return pack


# ---------- what is installed ----------

def _hash(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _record_path(data_home: Path | str, pack_id: str) -> Path:
    return Path(data_home) / "packs" / f"{pack_id}.json"


def _records(data_home: Path | str) -> list[dict]:
    found = []
    for path in sorted((Path(data_home) / "packs").glob("*.json")):
        try:
            record = json.loads(path.read_text(encoding="utf-8"))
            if record["info"]["id"] == path.stem and isinstance(record["files"], dict):
                found.append(record)
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return found


def _target(data_home: Path | str, name: str) -> Path:
    """Where a file of a pack goes."""
    home = Path(data_home)
    folder, file = name.split("/")
    return {"teams": team_library.teams_dir(home), "strategies": library_dir(home), "configs": home / "configs"}[folder] / file


def _kind_and_name(name: str) -> dict:
    return {"kind": {"teams": "team", "strategies": "strategy", "configs": "match config"}[name.split("/")[0]], "name": Path(name).stem}


def _present(data_home: Path | str, name: str) -> Path | None:
    """The file of this name that is there now; for a strategy in any language."""
    if name.startswith("strategies/"):
        return team_library.strategy_file(data_home, Path(name).stem)
    path = _target(data_home, name)
    return path if path.exists() else None


def _untouched(data_home: Path | str, name: str, digest: str) -> bool:
    path = _present(data_home, name)
    return path is not None and path == _target(data_home, name) and _hash(path.read_bytes()) == digest


def installed(data_home: Path | str) -> list[dict]:
    """The packs in the data folder: their info, their teams that are still there, and what the user has changed."""
    out = []
    for record in _records(data_home):
        there = [n for n in record["files"] if _present(data_home, n)]
        out.append({**record["info"], "installed_at": record.get("installed_at", ""),
                    "teams": [Path(n).stem for n in there if n.startswith("teams/")],
                    "changed": [_kind_and_name(n) for n in there if not _untouched(data_home, n, record["files"][n])]})
    return sorted(out, key=lambda p: p["name"].lower())


# ---------- install and remove ----------

def _write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + ".tmp")
    temp.write_bytes(data)
    os.replace(temp, path)


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _delete(data_home: Path | str, name: str) -> None:
    path = _present(data_home, name)
    if path:
        path.unlink()
    if name.startswith("strategies/"):
        meta_path(data_home, Path(name).stem).unlink(missing_ok=True)


def install(data_home: Path | str, pack: Pack, on_conflict: str | None = None) -> dict:
    """Copy a pack into the libraries, or bring an installed one up to date.

    `on_conflict` decides about files of the same name that the user has made or
    changed, or that another pack brought: "replace" or "keep". Without it they
    raise PackConflict and nothing is written.
    Returns {"added", "updated", "kept", "removed"}: lists of {"kind", "name"}.
    """
    if on_conflict not in (None, "replace", "keep"):
        raise PackError("on_conflict is replace or keep")
    home, pack_id = Path(data_home), pack.info["id"]
    records = _records(home)
    before = next((r["files"] for r in records if r["info"]["id"] == pack_id), {})
    others = {n: r["info"]["name"] for r in records if r["info"]["id"] != pack_id for n in r["files"]}
    files = dict(pack.files)
    for name in pack.files:
        if name.startswith("configs/"):
            # The engine wants a folder for its logs, which is not the pack's to choose.
            files[name] = yaml.safe_dump({**_yaml(files[name], name), "output": {"log_dir": str(home / "matches")}},
                                         sort_keys=False, allow_unicode=True).encode("utf-8")

    result: dict[str, list[dict]] = {"added": [], "updated": [], "kept": [], "removed": []}
    write, conflicts, owned = [], [], {}
    for name, data in files.items():
        there = _present(home, name)
        if there and there == _target(home, name) and _hash(there.read_bytes()) == _hash(data):
            owned[name] = _hash(data)
            continue
        if there and (name in others or name not in before or not _untouched(home, name, before[name])):
            why = f"from the pack {others[name]}" if name in others else "changed by you" if name in before else "your own"
            conflicts.append({**_kind_and_name(name), "why": why})
            if on_conflict == "keep":
                result["kept"].append(_kind_and_name(name))
                if name in before:
                    owned[name] = before[name]
                continue
        write.append(name)
        owned[name] = _hash(data)
        result["updated" if there else "added"].append(_kind_and_name(name))
    if conflicts and not on_conflict:
        raise PackConflict(conflicts)

    saved: dict[Path, bytes | None] = {}

    def remember(path: Path) -> None:
        saved.setdefault(path, path.read_bytes() if path.exists() else None)

    def remember_all(name: str) -> None:
        remember(_target(home, name))
        remember(_present(home, name) or _target(home, name))
        if name.startswith("strategies/"):
            remember(meta_path(home, Path(name).stem))

    record = _record_path(home, pack_id)
    try:
        # Strategies first: a team or a config never waits for something it names.
        for name in sorted(write, key=lambda n: (("strategies", "teams", "configs").index(n.split("/")[0]), n)):
            target = _target(home, name)
            remember_all(name)
            if name.startswith("strategies/"):
                old = _present(home, name)
                if old and old != target:
                    old.unlink()                          # the same strategy in another language
                now = _now()
                write_strategy(home, target.stem, files[name].decode("utf-8"), StrategyLibraryMeta(
                    provider="pack", model=pack_id, created_by="manual", created_at=now, last_modified_at=now,
                    language=LANGUAGES[target.suffix], strategy_size_bytes=len(files[name])))
            else:
                _write(target, files[name])
        # Files of the version before that the pack no longer has: gone, unless something still needs them.
        dropped = set(before) - set(files) - set(others)
        for name in sorted(dropped - set(_uses(home, dropped))):
            if _untouched(home, name, before[name]):
                remember_all(name)
                _delete(home, name)
                result["removed"].append(_kind_and_name(name))
        remember(record)
        _write(record, (json.dumps({"info": pack.info, "installed_at": _now(), "files": owned}, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))
        # What was taken over from another pack is no longer that pack's.
        for other in records:
            taken = set(other["files"]) & set(write)
            if other["info"]["id"] != pack_id and taken:
                path = _record_path(home, other["info"]["id"])
                remember(path)
                rest = {n: h for n, h in other["files"].items() if n not in taken}
                _write(path, (json.dumps({**other, "files": rest}, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))
    except (OSError, ValueError) as error:
        for path, data in saved.items():
            try:
                path.unlink(missing_ok=True) if data is None else _write(path, data)
            except OSError:
                continue
        raise PackError(f"Could not write the pack, nothing was changed: {error}") from error
    return result


def _uses(home: Path, files: set[str]) -> dict[str, str]:
    """Which of `files` something else needs: path → path of the team or match config that needs it."""
    needs: dict[str, str] = {}
    for path in sorted((home / "configs").glob("*.yaml")):
        if f"configs/{path.name}" not in files:
            for side in ("team_a", "team_b"):
                needs.setdefault(f"teams/{_field(path, side)}.yaml", f"configs/{path.name}")
    for path in sorted(team_library.teams_dir(home).glob("*.yaml")):
        name = f"teams/{path.name}"
        file = team_library.strategy_file(home, _field(path, "strategy") or path.stem) if name not in files or name in needs else None
        if file:
            needs.setdefault(f"strategies/{file.name}", name)
    return {name: user for name, user in needs.items() if name in files}


def _field(path: Path, key: str) -> str | None:
    try:
        content = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError, UnicodeDecodeError):
        return None
    return content.get(key) if isinstance(content, dict) and isinstance(content.get(key), str) else None


def remove(data_home: Path | str, pack_id: str) -> dict:
    """Delete what a pack brought. What the user has changed stays.

    Refuses when a match config or a team outside the pack needs one of its files.
    Returns {"removed", "kept"}.
    """
    home = Path(data_home)
    records = _records(home)
    record = next((r for r in records if r["info"]["id"] == pack_id), None)
    if record is None:
        raise PackError(f"The pack {pack_id} is not installed")
    # A team that came with two packs stays until both are gone.
    shared = {n for r in records if r is not record for n in r["files"]}
    files = {n: h for n, h in record["files"].items() if n not in shared}
    stays = {n for n in files if _present(home, n) and not _untouched(home, n, files[n])}
    while True:
        in_use = _uses(home, set(files) - stays)
        for name, user in in_use.items():
            if user not in files:
                what, by = _kind_and_name(name), _kind_and_name(user)
                raise PackError(f"The {what['kind']} {what['name']} is still used by the {by['kind']} {by['name']}")
        if not in_use:
            break
        stays |= set(in_use)          # what a changed team or config needs stays with it
    gone = [n for n in files if n not in stays and _present(home, n)]
    for name in sorted(gone):
        _delete(home, name)
    _record_path(home, pack_id).unlink(missing_ok=True)
    return {"removed": [_kind_and_name(n) for n in gone], "kept": [_kind_and_name(n) for n in sorted(stays)]}


# ---------- making one ----------

def pack_bytes(info: dict, files: dict[str, bytes], check: Check | None = None) -> bytes:
    """The pack as a file. The same content always gives the same bytes. Checked like an import."""
    head = yaml.safe_dump({"format": FORMAT, **{k: v for k, v in info.items() if v not in (None, "")}}, sort_keys=False, allow_unicode=True)
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in [("pack.yaml", head.encode("utf-8")), *sorted(files.items())]:
            entry = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            entry.compress_type, entry.external_attr = zipfile.ZIP_DEFLATED, 0o644 << 16
            archive.writestr(entry, data)
    read_pack(out.getvalue(), check)
    return out.getvalue()


def build(data_home: Path | str, info: dict, teams: list[str], configs: list[str] = (), check: Check | None = None) -> bytes:
    """Make a pack from teams in a data folder, each with the strategy it plays."""
    home, files = Path(data_home), {}
    for slug in teams:
        team = team_library.read_team(home, slug)
        tactics = team_library.tactics_of(home, slug, team)
        if tactics["source"] == "missing":
            raise PackError(f"{team.get('name') or slug} has no strategy")
        files[f"teams/{slug}.yaml"] = (team_library.teams_dir(home) / f"{slug}.yaml").read_bytes()
        if tactics["source"] != "baseline":
            strategy = team_library.strategy_file(home, tactics["strategy"])
            files[f"strategies/{strategy.name}"] = strategy.read_bytes()
    for name in configs:
        path = home / "configs" / f"{name}.yaml"
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", name) or not path.exists():
            raise PackError(f"Match config {name} not found")
        # `output` names a folder on this computer
        content = {k: v for k, v in _yaml(path.read_bytes(), name).items() if k != "output"}
        files[f"configs/{name}.yaml"] = yaml.safe_dump(content, sort_keys=False, allow_unicode=True).encode("utf-8")
    return pack_bytes(info, files, check)
