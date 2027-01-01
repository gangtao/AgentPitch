"""Tactics packs: teams with their strategies in one file (issue #281).

A pack is a zip file:

    pack.yaml               format, id, name, version, kind and who made it
    teams/<slug>.yaml       a squad as Design → Teams saves it
    strategies/<name>.py    .py, .js, .rs, or .yaml for a described tactic
    configs/<name>.yaml     match configs, in packs from before; a new one needs none
    lang/<code>.yaml        optional: names and notes in another language (issue #321)

Installing copies the files into the libraries of the data folder, so matches,
cups and leagues find them like any other team. `packs/<id>.json` remembers what
came from the pack: that is how an update or a removal tells the pack's files
from those the user has made or changed. `packs/<id>.zip` keeps the teams and
strategies as they came, for the way back.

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
from src.languages import say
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
_LANGUAGE = re.compile(r"lang/([a-z]{2,3}(?:-[A-Za-z0-9]{2,8})?)\.yaml")
_IGNORED = re.compile(r"__MACOSX/.*|(.*/)?\.DS_Store|README\.md|LICENSE(\.md|\.txt)?")
_NAME, _NOTE = 120, 2000      # longest name and longest text of a translation
_TEXTS = {"name": 80, "description": 2000, "author": 120, "season": 40, "license": 80}

Check = Callable[[str, dict], None]     # (kind of file, content) → raises ValueError


class PackError(ValueError):
    """The pack cannot be read, installed or removed. The message is for people."""


class PackConflict(PackError):
    """Files of the same name are the user's own. `items`: {"kind", "name", "why"}."""

    def __init__(self, items: list[dict]):
        super().__init__(say("pack.conflict", "These are already in your library: {names}", names=", ".join(f"{i['kind']} {i['name']}" for i in items)))
        self.items = items


@dataclass(frozen=True)
class Pack:
    info: dict
    files: dict[str, bytes] = field(repr=False)      # path in the pack → content
    languages: dict[str, dict] = field(default_factory=dict, repr=False)     # code → translated names, see _translated

    def names(self, kind: str) -> list[str]:
        return sorted(m[1] for m in map(_FILES[kind].fullmatch, self.files) if m)


# ---------- reading ----------

def _yaml(data: bytes, path: str) -> dict:
    try:
        content = yaml.safe_load(data.decode("utf-8"))
    except (yaml.YAMLError, UnicodeDecodeError, RecursionError) as error:
        raise PackError(say("pack.unreadable_why", "{file} cannot be read: {error}", file=path, error=str(error).splitlines()[0])) from error
    if not isinstance(content, dict):
        raise PackError(say("pack.unreadable", "{file} cannot be read", file=path))
    return content


def _info(raw: dict) -> dict:
    if raw.get("format") != FORMAT:
        raise PackError(say("pack.format", "This version of Agent Pitch reads packs of format {known}; this one has format {found}", known=FORMAT, found=repr(raw.get("format"))))
    info = {"format": FORMAT, "id": str(raw.get("id", "")), "version": str(raw.get("version", "")), "kind": raw.get("kind")}
    if not _ID.fullmatch(info["id"]):
        raise PackError(say("pack.id", "pack.yaml: id needs lower-case letters, digits, _ and -"))
    if not _VERSION.fullmatch(info["version"]):
        raise PackError(say("pack.version", "pack.yaml: version is missing or has other characters than letters, digits, . + and -"))
    if info["kind"] not in KINDS:
        raise PackError(say("pack.kind", "pack.yaml: kind is one of {kinds}", kinds=", ".join(KINDS)))
    for key, longest in _TEXTS.items():
        text = " ".join(str(raw.get(key) or "").split())
        if len(text) > longest:
            raise PackError(say("pack.too_long", "pack.yaml: {key} is longer than {n} characters", key=key, n=longest))
        if text:
            info[key] = text
    if "name" not in info:
        raise PackError(say("pack.no_name", "pack.yaml: name is missing"))
    return info


def _unzip(data: bytes) -> dict[str, bytes]:
    if len(data) > MAX_BYTES:
        raise PackError(say("pack.too_big", "The file is larger than {n} MB", n=MAX_BYTES // 1_000_000))
    files, total = {}, 0
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            entries = [e for e in archive.infolist() if not e.is_dir() and not _IGNORED.fullmatch(e.filename)]
            if len(entries) > MAX_FILES:
                raise PackError(say("pack.too_many", "The pack has more than {n} files", n=MAX_FILES))
            for entry in entries:
                name = entry.filename
                if name != "pack.yaml" and not any(p.fullmatch(name) for p in (*_FILES.values(), _LANGUAGE)):
                    raise PackError(say("pack.stray", "The pack contains {file}, which does not belong into a pack", file=repr(name)))
                if name in files:
                    raise PackError(say("pack.twice", "The pack contains {file} twice", file=name))
                with archive.open(entry) as stream:
                    content = stream.read(MAX_FILE + 1)      # the size in the header can be wrong
                total += len(content)
                if len(content) > MAX_FILE or total > MAX_BYTES:
                    raise PackError(say("pack.file_too_big", "{file} is too large", file=name))
                files[name] = content
    except (zipfile.BadZipFile, RuntimeError, NotImplementedError, EOFError, OSError, ValueError) as error:
        if isinstance(error, PackError):
            raise
        raise PackError(say("pack.damaged", "This is not a tactics pack, or it is damaged")) from error
    return files


def read_pack(data: bytes, check: Check | None = None) -> Pack:
    """Read and check a pack. `check` validates teams and configs like the editor does."""
    files = _unzip(data)
    if "pack.yaml" not in files:
        raise PackError(say("pack.no_info", "This is not a tactics pack: pack.yaml is missing"))
    info = _info(_yaml(files.pop("pack.yaml"), "pack.yaml"))
    translations = {name: files.pop(name) for name in sorted(files) if _LANGUAGE.fullmatch(name)}
    pack = Pack(info, files)
    teams, strategies = pack.names("team"), pack.names("strategy")
    if not teams:
        raise PackError(say("pack.no_teams", "The pack has no teams"))
    if len(set(strategies)) < len(strategies):
        raise PackError(say("pack.same_name", "The pack has two strategies of the same name"))
    for name in files:
        kind = next(k for k, p in _FILES.items() if p.fullmatch(name))
        if kind == "strategy":
            try:
                text = files[name].decode("utf-8")
            except UnicodeDecodeError as error:
                raise PackError(say("pack.not_text", "{file} is not a text file", file=name)) from error
            problem = check_tactic(text) if name.endswith(".yaml") else None
            if problem:
                raise PackError(say("pack.in_file", "{file}: {problem}", file=name, problem=problem))
            continue
        content, stem = _yaml(files[name], name), Path(name).stem
        if check:
            try:
                check(kind, content)
            except ValueError as error:
                raise PackError(say("pack.in_file", "{file}: {problem}", file=name, problem=error)) from error
        if kind == "team":
            if content.get("team_id") != stem:
                raise PackError(say("pack.team_id", "{file}: team_id must be {name}", file=name, name=stem))
            if content.get("strategy") and content["strategy"] not in strategies:
                raise PackError(say("pack.no_strategy", "{file}: its strategy {name} is not in the pack", file=name, name=content["strategy"]))
        else:
            missing = [content[side] for side in ("team_a", "team_b") if content.get(side) and content[side] not in teams]
            if missing:
                raise PackError(say("pack.no_team", "{file}: team {name} is not in the pack", file=name, name=missing[0]))
    for name, data in translations.items():
        pack.languages[_LANGUAGE.fullmatch(name)[1]] = _translated(pack, _yaml(data, name), name)
    return pack


def _translated(pack: Pack, content: dict, file: str) -> dict:
    """A language file, checked, as original → translation. Teams go by their name, because
    matches, cups and leagues remember the name:

    {"texts": {original: text}, "teams": {name: name}, "players": {team: {name: name}},
     "strategies": {file name: {"name", "description", "notes": {place: text}}}}
    """
    def fail(where: tuple, problem: str):
        raise PackError(say("pack.in_file", "{file}: {problem}", file=" → ".join((file, *map(str, where))), problem=problem))

    def part(value, where: tuple, known=None) -> dict:
        if not isinstance(value or {}, dict):
            fail(where, say("pack.lang_list", "must be a list of `name: value` lines"))
        for key in value or {}:
            if known is not None and key not in known:
                fail(where, say("pack.lang_unknown", "there is no {name} in the pack", name=repr(key)))
        return value or {}

    def words(value, where: tuple, longest: int = _NAME) -> str:
        if not isinstance(value, str) or not value.strip() or len(value) > longest:
            fail(where, say("pack.lang_text", "must be a text of up to {n} characters", n=longest))
        return " ".join(value.split())

    top = part(content, (), ("name", "description", "season", "names", "teams", "strategies"))
    out: dict = {"texts": {}, "teams": {}, "players": {}, "strategies": {}}
    for key in ("name", "description", "season"):
        if top.get(key) and pack.info.get(key):
            out["texts"][pack.info[key]] = words(top[key], (key,), _NOTE if key == "description" else _NAME)
    for original, text in part(top.get("names"), ("names",)).items():
        out["texts"][str(original)] = words(text, ("names", original))
    for slug, entry in part(top.get("teams"), ("teams",), pack.names("team")).items():
        team = _yaml(pack.files[f"teams/{slug}.yaml"], f"teams/{slug}.yaml")
        name, entry = str(team.get("name") or slug), part(entry, ("teams", slug), ("name", "players"))
        if entry.get("name"):
            out["teams"][name] = words(entry["name"], ("teams", slug, "name"))
        squad = {p.get("name") for p in [*(team.get("players") or []), *(team.get("bench") or [])] if isinstance(p, dict)}
        players = part(entry.get("players"), ("teams", slug, "players"), squad)
        if players:
            out["players"][name] = {player: words(text, ("teams", slug, "players", player)) for player, text in players.items()}
    for name, entry in part(top.get("strategies"), ("strategies",), pack.names("strategy")).items():
        at = ("strategies", name)
        entry, texts = part(entry, at, ("name", "description", "notes")), {}
        for key, longest in (("name", _NAME), ("description", _NOTE)):
            if entry.get(key):
                texts[key] = words(entry[key], (*at, key), longest)
        notes = part(entry.get("notes"), (*at, "notes"))
        if notes:
            texts["notes"] = {str(place): words(text, (*at, "notes", place), _NOTE) for place, text in notes.items()}
        out["strategies"][name] = texts
    return out


def names(data_home: Path | str) -> dict[str, dict]:
    """Language → translated names of all installed packs, for the page (static/lang.js).

    Players go by the name of their team. A team of the user's own that was copied from one
    of a pack, or one of a pack that got another name, has the translated players of that one.
    """
    out: dict[str, dict] = {}
    for record in _records(data_home):
        rewritten = _rewritten(data_home, record) if record.get("languages") else {}
        for code, translated in (record.get("languages") or {}).items():
            target = out.setdefault(code, {"texts": {}, "teams": {}, "players": {}, "strategies": {}})
            for kind, entries in translated.items():
                target.setdefault(kind, {}).update(entries)
            for name, parts in rewritten.items():
                if name in translated["strategies"]:
                    target["strategies"][name] = _without(translated["strategies"][name], parts)
    if any(translated["players"] for translated in out.values()):
        theirs = {Path(name).stem for record in _records(data_home) for name, digest in record["files"].items()
                  if name.startswith("teams/") and _untouched(data_home, name, digest)}
        squads = [squad for slug, squad in team_library.squad_names(data_home).items() if slug not in theirs]
        for translated in out.values():
            brought = dict(translated["players"])
            for team, men in squads:
                if team not in brought and (source := _comes_from(team, men, brought)):
                    translated["players"][team] = {man: text for man, text in brought[source].items() if man in men}
    return out


def _rewritten(data_home: Path | str, record: dict) -> dict[str, set]:
    """Strategy of the pack → what the user has put into other words: "name", "description", or the place of a note.
    The translation of the pack says something else then."""
    changed = [n for n, digest in record["files"].items() if n.startswith("strategies/") and n.endswith(team_library.DESCRIBED) and not _untouched(data_home, n, digest)]
    brought = _brought(data_home, record["info"]["id"]) if changed else {}
    now, out = team_library.described(data_home) if changed else {}, {}
    for name in changed:
        mine = now.get(Path(name).stem)
        if name not in brought or not mine:
            continue
        theirs = _yaml(brought[name], name)

        def notes(tactic):
            return {place: entry.get("note") for place, entry in (tactic.get("players") or {}).items() if isinstance(entry, dict)}

        was, is_ = notes(theirs), notes(mine)
        out[Path(name).stem] = {k for k in ("name", "description") if mine.get(k) != theirs.get(k)} | {p for p in {*was, *is_} if was.get(p) != is_.get(p)}
    return out


def _without(texts: dict, parts: set) -> dict:
    left = {key: text for key, text in texts.items() if key not in parts and key != "notes"}
    notes = {place: text for place, text in (texts.get("notes") or {}).items() if place not in parts}
    return left | ({"notes": notes} if notes else {})


def _comes_from(team: str, men: frozenset, brought: dict[str, dict]) -> str | None:
    """The team of a pack that most of these players are from: at least half of those it has a translation for."""
    common = {source: len(men & players.keys()) for source, players in brought.items()}
    best = max(common, key=lambda source: (common[source], team.startswith(source)), default=None)
    return best if best and common[best] and common[best] * 2 >= len(brought[best]) else None


def names_of_match(meta: dict, translated: dict[str, dict]) -> dict[str, dict]:
    """The part of `names()` that one recorded match needs: an exported replay carries it."""
    sides = [team for team in (meta.get("teams") or {}).values() if isinstance(team, dict)]
    teams = {re.sub(r" \(.*\)$", "", team.get("name") or "") for team in sides}
    played = {(entry or {}).get("name") for entry in (meta.get("strategies") or {}).values() if isinstance(entry, dict)}
    out = {}
    for code, all_names in translated.items():
        own = {"teams": {k: v for k, v in all_names["teams"].items() if k in teams},
               "players": {k: v for k, v in all_names["players"].items() if k in teams},
               "strategies": {k: {"name": v["name"]} for k, v in all_names["strategies"].items() if k in played and v.get("name")}}
        if any(own.values()):
            out[code] = own
    return out


# ---------- what is installed ----------

def _hash(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _brought_path(data_home: Path | str, pack_id: str) -> Path:
    return Path(data_home) / "packs" / f"{pack_id}.zip"


def _brought(data_home: Path | str, pack_id: str) -> dict[str, bytes]:
    """Teams and strategies as the pack brought them; empty after an import by a version that did not keep them."""
    try:
        with zipfile.ZipFile(_brought_path(data_home, pack_id)) as archive:
            return {name: archive.read(name) for name in archive.namelist()}
    except (OSError, zipfile.BadZipFile):
        return {}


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


def _kind_word(item: dict) -> str:
    return {"team": say("kind.team", "team"), "strategy": say("kind.strategy", "strategy")}.get(item["kind"], say("kind.config", "match config"))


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
                    "changed": [_kind_and_name(n) for n in there if not _untouched(data_home, n, record["files"][n])],
                    "can_restore": _brought_path(data_home, record["info"]["id"]).exists()})
    return sorted(out, key=lambda p: p["name"].lower())


def untouched_configs(data_home: Path | str) -> set[str]:
    """Names of the match configs that came with a pack and are as it brought them."""
    return {Path(name).stem for record in _records(data_home) for name, digest in record["files"].items()
            if name.startswith("configs/") and _untouched(data_home, name, digest)}


# ---------- install and remove ----------

def _write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + ".tmp")
    temp.write_bytes(data)
    os.replace(temp, path)


def _write_library(home: Path, name: str, data: bytes, pack_id: str) -> None:
    """Write a file of the pack to its place, a strategy with the note where it is from."""
    target = _target(home, name)
    if not name.startswith("strategies/"):
        return _write(target, data)
    old = _present(home, name)
    if old and old != target:
        old.unlink()                          # the same strategy in another language
    now = _now()
    write_strategy(home, target.stem, data.decode("utf-8"), StrategyLibraryMeta(
        provider="pack", model=pack_id, created_by="manual", created_at=now, last_modified_at=now,
        language=LANGUAGES[target.suffix], strategy_size_bytes=len(data)))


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
            why = (say("pack.why_pack", "from the pack {pack}", pack=others[name]) if name in others
                   else say("pack.why_changed", "changed by you") if name in before else say("pack.why_own", "your own"))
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
            remember_all(name)
            _write_library(home, name, files[name], pack_id)
        # Files of the version before that the pack no longer has: gone, unless something still needs them.
        dropped = set(before) - set(files) - set(others)
        for name in sorted(dropped - set(_uses(home, dropped))):
            if _untouched(home, name, before[name]):
                remember_all(name)
                _delete(home, name)
                result["removed"].append(_kind_and_name(name))
        remember(record)
        _write(record, (json.dumps({"info": pack.info, "installed_at": _now(), "files": owned,
                                    **({"languages": pack.languages} if pack.languages else {})}, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))
        kept = _brought_path(home, pack_id)
        remember(kept)
        _write(kept, _zip({name: data for name, data in files.items() if not name.startswith("configs/")}))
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
        raise PackError(say("pack.not_written", "Could not write the pack, nothing was changed: {error}", error=error)) from error
    return result


def _uses(home: Path, files: set[str]) -> dict[str, str]:
    """Which of `files` something else needs: path → path of the team that needs it."""
    needs: dict[str, str] = {}
    for path in sorted(team_library.teams_dir(home).glob("*.yaml")):
        name = f"teams/{path.name}"
        file = team_library.strategy_file(home, _field(path, "strategy") or path.stem) if name not in files else None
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

    Refuses when a team outside the pack needs one of its strategies.
    Returns {"removed", "kept"}.
    """
    home = Path(data_home)
    records = _records(home)
    record = next((r for r in records if r["info"]["id"] == pack_id), None)
    if record is None:
        raise PackError(say("pack.not_installed", "The pack {name} is not installed", name=pack_id))
    # A team that came with two packs stays until both are gone.
    shared = {n for r in records if r is not record for n in r["files"]}
    files = {n: h for n, h in record["files"].items() if n not in shared}
    stays = {n for n in files if _present(home, n) and not _untouched(home, n, files[n])}
    while True:
        in_use = _uses(home, set(files) - stays)
        for name, user in in_use.items():
            if user not in files:
                what, by = _kind_and_name(name), _kind_and_name(user)
                raise PackError(say("pack.in_use", "The {kind} {name} is still used by the {by_kind} {by_name}", kind=_kind_word(what), name=what["name"], by_kind=_kind_word(by), by_name=by["name"]))
        if not in_use:
            break
        stays |= set(in_use)          # what a changed team needs stays with it
    gone = [n for n in files if n not in stays and _present(home, n)]
    for name in sorted(gone):
        _delete(home, name)
    _record_path(home, pack_id).unlink(missing_ok=True)
    _brought_path(home, pack_id).unlink(missing_ok=True)
    return {"removed": [_kind_and_name(n) for n in gone], "kept": [_kind_and_name(n) for n in sorted(stays)]}


def restore(data_home: Path | str, pack_id: str, slug: str) -> list[dict]:
    """Give a team, and the strategy it came with, back as the pack brought them. Returns what was written."""
    home, team = Path(data_home), f"teams/{slug}.yaml"
    record = next((r for r in _records(home) if r["info"]["id"] == pack_id), None)
    if record is None or team not in record["files"]:
        raise PackError(say("pack.not_its_team", "The pack {pack} did not bring the team {team}", pack=pack_id, team=slug))
    brought = _brought(home, pack_id)
    if team not in brought:
        raise PackError(say("pack.not_kept", "The pack was imported by an earlier version of Agent Pitch, which did not keep its files. Import it again first"))
    strategy = _yaml(brought[team], team).get("strategy") or slug
    names = [n for n in brought if n.startswith("strategies/") and Path(n).stem == strategy and n in record["files"]] + [team]
    try:
        for name in names:
            _write_library(home, name, brought[name], pack_id)
            record["files"][name] = _hash(brought[name])      # after "keep mine" the record still had the version before
        _write(_record_path(home, pack_id), (json.dumps(record, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))
    except (OSError, ValueError) as error:
        raise PackError(say("file.write", "File write error: {error}", error=error)) from error
    return [_kind_and_name(name) for name in names]


# ---------- making one ----------

def _zip(files: dict[str, bytes]) -> bytes:
    """The same content always gives the same bytes."""
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in files.items():
            entry = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            entry.compress_type, entry.external_attr = zipfile.ZIP_DEFLATED, 0o644 << 16
            archive.writestr(entry, data)
    return out.getvalue()


def pack_bytes(info: dict, files: dict[str, bytes], check: Check | None = None) -> bytes:
    """The pack as a file. The same content always gives the same bytes. Checked like an import."""
    head = yaml.safe_dump({"format": FORMAT, **{k: v for k, v in info.items() if v not in (None, "")}}, sort_keys=False, allow_unicode=True)
    data = _zip({"pack.yaml": head.encode("utf-8"), **dict(sorted(files.items()))})
    read_pack(data, check)
    return data


def build(data_home: Path | str, info: dict, teams: list[str], configs: list[str] = (), check: Check | None = None,
          languages: Path | str | None = None) -> bytes:
    """Make a pack from teams in a data folder, each with the strategy it plays.
    `languages` is a folder with a file <code>.yaml for each translation."""
    home, files = Path(data_home), {}
    if languages:
        files |= {f"lang/{path.name}": path.read_bytes() for path in sorted(Path(languages).glob("*.yaml"))}
    for slug in teams:
        team = team_library.read_team(home, slug)
        tactics = team_library.tactics_of(home, slug, team)
        if tactics["source"] == "missing":
            raise PackError(say("team.no_strategy", "{team} has no strategy", team=team.get("name") or slug))
        files[f"teams/{slug}.yaml"] = (team_library.teams_dir(home) / f"{slug}.yaml").read_bytes()
        if tactics["source"] != "baseline":
            strategy = team_library.strategy_file(home, tactics["strategy"])
            files[f"strategies/{strategy.name}"] = strategy.read_bytes()
    for name in configs:
        path = home / "configs" / f"{name}.yaml"
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", name) or not path.exists():
            raise PackError(say("pack.no_config", "Match config {name} not found", name=name))
        # `output` names a folder on this computer
        content = {k: v for k, v in _yaml(path.read_bytes(), name).items() if k != "output"}
        files[f"configs/{name}.yaml"] = yaml.safe_dump(content, sort_keys=False, allow_unicode=True).encode("utf-8")
    return pack_bytes(info, files, check)
