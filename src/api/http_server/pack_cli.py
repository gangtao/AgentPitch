"""`agent-pitch pack`: make, install, list and remove tactics packs (issue #281)."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from src import tactics_pack
from src.api.http_server.pack_payload import check_file
from src.team_library import TeamLibraryError


def _names(items: list[dict]) -> str:
    return ", ".join(f"{i['kind']} {i['name']}" for i in items)


def _install(args: argparse.Namespace) -> None:
    pack = tactics_pack.read_pack(Path(args.file).read_bytes(), check_file)
    try:
        done = tactics_pack.install(args.data_dir, pack, args.on_conflict)
    except tactics_pack.PackConflict as conflict:
        for item in conflict.items:
            print(f"  {item['kind']} {item['name']}: {item['why']}", file=sys.stderr)
        raise tactics_pack.PackError(
            "These are already in your library. Use --on-conflict replace or --on-conflict keep. Nothing was changed.") from None
    print(f"{pack.info['name']} {pack.info['version']}: {len(pack.names('team'))} teams")
    for word, items in done.items():
        if items:
            print(f"  {word}: {_names(items)}")


def _list(args: argparse.Namespace) -> None:
    packs = tactics_pack.installed(args.data_dir)
    for p in packs:
        print(f"{p['id']}  {p['version']}  {p['name']}  ({p['kind']}, {len(p['teams'])} teams)")
        if args.teams:
            print("  " + ", ".join(p["teams"]))
    if not packs:
        print("No packs are installed.")


def _remove(args: argparse.Namespace) -> None:
    done = tactics_pack.remove(args.data_dir, args.id)
    print(f"removed: {_names(done['removed']) or 'nothing'}")
    if done["kept"]:
        print(f"kept, because you changed them or they are needed: {_names(done['kept'])}")


def _build(args: argparse.Namespace) -> None:
    info = {k: getattr(args, k) for k in ("id", "name", "version", "kind", "season", "author", "description", "license")}
    data = tactics_pack.build(args.data_dir, info, args.teams, args.config, check_file, args.languages)
    out = Path(args.out or f"{args.id}-{args.version}{tactics_pack.SUFFIX}")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(data)
    print(out)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="agent-pitch pack", description="Tactics packs: teams with their strategies in one file.")
    commands = parser.add_subparsers(required=True, metavar="COMMAND")
    add = lambda name, run, text: (c := commands.add_parser(name, help=text, description=text), c.set_defaults(run=run),  # noqa: E731
                                   c.add_argument("--data-dir", default="./data", help="data folder (default ./data)"))[0]
    c = add("install", _install, "Install a pack, or update it.")
    c.add_argument("file")
    c.add_argument("--on-conflict", choices=("replace", "keep"), help="what to do with files of the same name that are yours")
    c = add("list", _list, "List the installed packs.")
    c.add_argument("--teams", action="store_true", help="with their teams")
    c = add("remove", _remove, "Remove a pack. What you have changed stays.")
    c.add_argument("id")
    c = add("build", _build, "Make a pack from teams in the data folder.")
    c.add_argument("teams", nargs="+", metavar="TEAM", help="file names of the teams without .yaml")
    c.add_argument("--id", required=True, help="lower-case letters, digits, _ and -")
    c.add_argument("--name", required=True)
    c.add_argument("--version", required=True)
    c.add_argument("--kind", choices=tactics_pack.KINDS, default="collection")
    c.add_argument("--config", action="append", default=[], metavar="NAME", help="also include this match config; not needed to play the teams")
    for text in ("season", "author", "description", "license"):
        c.add_argument(f"--{text}")
    c.add_argument("--languages", metavar="FOLDER", help="folder with the names and notes in other languages: zh.yaml, ...")
    c.add_argument("--out", help=f"file to write (default ID-VERSION{tactics_pack.SUFFIX})")
    args = parser.parse_args(sys.argv[2:] if argv is None else argv)
    try:
        args.run(args)
    except (tactics_pack.PackError, TeamLibraryError, OSError) as error:
        sys.exit(f"agent-pitch pack: {error}")
