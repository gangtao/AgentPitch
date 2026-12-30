"""CLI Orchestrator — agent_pitch run entry point."""
from __future__ import annotations
import argparse
import asyncio
import sys
from pathlib import Path

from src.foundation.config_loader import load_config
from src.team_library import TeamLibraryError, entrant, strategy_file


def _positive_int(value: str) -> int:
    n = int(value)
    if n <= 0:
        raise argparse.ArgumentTypeError(f"must be positive, got {n}")
    return n


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="agent_pitch")
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run")
    run.add_argument("--config", required=True)
    run.add_argument("--season-length", type=_positive_int, required=True)
    # A match only plays strategies that exist; it never calls an LLM (issue #236).
    # Writing them is a separate step: `generate-strategy` or the Tactics pages.
    run.add_argument(
        "--baseline",
        default=None,
        help="Path to one strategy file that both teams use.",
    )
    run.add_argument(
        "--strategy-a",
        default=None,
        help="Path to team_a's strategy file (.py, .js or .rs). Default: the team's own.",
    )
    run.add_argument(
        "--strategy-b",
        default=None,
        help="Path to team_b's strategy file (.py, .js or .rs). Default: the team's own.",
    )
    for side in ("a", "b"):
        run.add_argument(
            f"--team-{side}",
            default=None,
            help=f"Team that plays as team_{side} instead of the one in the config, e.g. 'red'. "
                 "Without --strategy it plays its own tactics.",
        )
    # Override the config's match_id at runtime. ADR-0021 removed match_id
    # from saved configs — it's per-run, supplied here.
    run.add_argument(
        "--match-id",
        default=None,
        help="Per-run match identifier. Overrides config.match.match_id. "
             "Becomes the output directory name (matches/match_<id>/).",
    )
    run.add_argument(
        "--knockout",
        action="store_true",
        default=False,
        help="Single-elimination match: if level at full time, play extra "
             "time and then a penalty shootout (issue #83). Sets "
             "config.simulation.knockout for this run. Cup runner passes this "
             "for knockout rounds only.",
    )
    run.add_argument(
        "--log-dir",
        default=None,
        help="Override config.output.log_dir at runtime. Used by the HTTP "
             "API to point match output at <DATA_HOME>/matches/ regardless "
             "of what the saved match-config yaml says.",
    )
    run.add_argument(
        "--seed",
        type=int,
        default=None,
        help="Override config.match.seed at runtime. Allows running the "
             "same config with a different RNG seed (different match outcome). "
             "Further matches of a season use the seeds that follow it.",
    )
    run.add_argument(
        "--global-defaults",
        default=None,
        help="Path to global-defaults.yaml (the file the Config UI's Game tab "
             "writes to). When provided, any keys in it that match fields on "
             "SimulationConfig are overlaid onto config.simulation at runtime "
             "— so Game-tab edits take effect without re-saving every match "
             "config. Match-level fields (tick_rate, duration, field size, "
             "seed) are NOT overlaid: those stay per-match.",
    )
    run.add_argument(
        "--arena-id",
        default=None,
        help="Series ID. The matches are recorded in <arena-dir>/series_<arena-id>/.",
    )
    run.add_argument(
        "--arena-dir",
        default=None,
        help="Base arena directory (e.g. data/arena). Required with --arena-id.",
    )
    return parser


def _load_team_baseline(team_id: str, baseline_path: str) -> tuple[str, dict]:
    """Read a baseline strategy file and return its code + provenance meta.

    Per ADR-0023: provenance comes from the `<name>.meta.json` sidecar that
    sits alongside `<name>.py` in `<data-dir>/strategies/`. Falls back to
    `provider="unknown"` only when no sidecar exists (legacy library files
    saved before ADR-0023).

    No disk writes: the engine receives the code directly via
    TickEngine.run_match(team_codes=...) and MatchLog.serialize() snapshots it
    into <match_dir>/strategy_<team>.py.

    Returns:
        (code, meta) where meta matches the shape published via
        MatchLog.set_strategies_meta() — keys: provider, model, name, version.
    """

    src_path = Path(baseline_path)
    code = src_path.read_text(encoding="utf-8")

    # Sidecar lookup: <baseline_path-without-ext>.meta.json next to the source.
    # Use src.strategy_library so a malformed sidecar surfaces here rather than
    # silently degrading to "unknown".
    from src.strategy_library import StrategyLibraryError, read_meta, UNKNOWN_META

    name = src_path.stem
    data_home = src_path.parent.parent  # <data-dir>/strategies/<name>.<ext> → <data-dir>
    try:
        sidecar = read_meta(data_home, name)
    except StrategyLibraryError as e:
        print(
            f"  [BASELINE] {team_id}: WARN sidecar unreadable for {baseline_path}: {e}",
            flush=True,
        )
        sidecar = UNKNOWN_META

    tactic: dict = {}
    title = ""
    # Language: prefer file extension (always present), fall back to sidecar
    # (which itself defaults to python). The extension is the source of truth
    # because the file with that extension is what the LLM produced and what
    # the sandbox factory will dispatch on.
    if src_path.suffix == ".js":
        language = "javascript"
    elif src_path.suffix == ".rs":
        language = "rust"
    elif src_path.suffix == ".py":
        language = "python"
    elif src_path.suffix == ".yaml":
        # a described tactic (src/tactic): the match plays the Python it stands for
        from src.tactic import TacticError, compile_tactic, outline, read_tactic
        try:
            tactic = outline(code)
            title = str(read_tactic(code).get("name") or "")
            code = compile_tactic(code)
        except TacticError as error:
            raise SystemExit(f"The tactic {name} cannot be played: {error}") from error
        language = "python"
    else:
        language = sidecar.language

    meta = {
        "provider": sidecar.provider,
        "model":    sidecar.model,
        "name":     name,
        "version":  0,
        "language": language,
    }
    if tactic:
        meta["tactic"] = tactic          # for the line-ups in the viewer
    if title:
        meta["title"] = title            # what the tactic calls itself
    print(
        f"  [BASELINE] {team_id}: loaded {baseline_path} "
        f"(provider={meta['provider']}, model={meta['model']}, language={language})",
        flush=True,
    )
    return code, meta, language


async def _run_season(
    config_path: str,
    season_length: int,
    config,
    strategy_a_path: str,
    strategy_b_path: str,
    arena_id: str | None = None,
    arena_dir: str | None = None,
) -> None:
    """Play `season_length` matches with the given strategies.

    The strategies stay the same for the whole season, so the results belong to
    the tactics. Every match has its own seed: the config's seed for the first
    match and the numbers that follow it for the others.
    """
    import json as _json
    import os as _os
    import datetime as _dt

    # Arena mode: the series directory with series.json and events.jsonl.
    arena_s_dir = Path(arena_dir) / f"series_{arena_id}" if arena_id and arena_dir else None

    print(f"[season] strategies: team_a={strategy_a_path}, team_b={strategy_b_path}", flush=True)
    code_a, meta_a, lang_a = _load_team_baseline("team_a", strategy_a_path)
    code_b, meta_b, lang_b = _load_team_baseline("team_b", strategy_b_path)
    team_codes = {"team_a": code_a, "team_b": code_b}
    team_meta = {"team_a": meta_a, "team_b": meta_b}
    team_languages = {"team_a": lang_a, "team_b": lang_b}

    def _append_event(event_name: str, data: dict) -> None:
        """Append a typed event line to events.jsonl in the series dir."""
        if arena_s_dir is None:
            return
        line = _json.dumps({"event": event_name, "data": data})
        events_path = arena_s_dir / "events.jsonl"
        with open(events_path, "a", encoding="utf-8") as f:
            f.write(line + "\n")

    def _update_series_json(match_number: int, match_id: str, seed: int, final_score_dict: dict) -> None:
        """Append match result to series.json after each match."""
        if arena_s_dir is None:
            return
        path = arena_s_dir / "series.json"
        try:
            data = _json.loads(path.read_text(encoding="utf-8"))
        except (FileNotFoundError, _json.JSONDecodeError):
            return
        a, b = final_score_dict.get("team_a", 0), final_score_dict.get("team_b", 0)
        result = "team_a" if a > b else ("team_b" if b > a else "tie")
        data.setdefault("matches", []).append({
            "match_number": match_number,
            "match_id": match_id,
            "seed": seed,
            "result": result,
            "final_score": final_score_dict,
        })
        data.setdefault("score", {"team_a": 0, "team_b": 0, "ties": 0})
        if result == "team_a":
            data["score"]["team_a"] = data["score"].get("team_a", 0) + 1
        elif result == "team_b":
            data["score"]["team_b"] = data["score"].get("team_b", 0) + 1
        else:
            data["score"]["ties"] = data["score"].get("ties", 0) + 1
        tmp = arena_s_dir / "series.json.tmp"
        tmp.write_text(_json.dumps(data, indent=2), encoding="utf-8")
        _os.replace(tmp, path)

    def _finalize_series_json(score_dict: dict) -> None:
        """Set final status on series.json at season end."""
        if arena_s_dir is None:
            return
        path = arena_s_dir / "series.json"
        try:
            data = _json.loads(path.read_text(encoding="utf-8"))
        except (FileNotFoundError, _json.JSONDecodeError):
            return
        a, b = score_dict.get("team_a", 0), score_dict.get("team_b", 0)
        status = "team_a" if a > b else ("team_b" if b > a else "tied")
        data["status"] = "complete"
        data["winner"] = status
        data["completed_iso"] = _dt.datetime.now(_dt.timezone.utc).isoformat()
        tmp = arena_s_dir / "series.json.tmp"
        tmp.write_text(_json.dumps(data, indent=2), encoding="utf-8")
        _os.replace(tmp, path)

    # Story 003: season loop + match execution (Rules 6, 8, 13)
    from src.orchestration.tick_engine import TickEngine

    for match_number in range(1, season_length + 1):
        print(f"[season] match {match_number}/{season_length} starting", flush=True)
        # Arena mode: each match gets a unique ID; regular mode: reuse config match_id.
        if arena_id:
            per_match_id = f"{arena_id}-m{match_number}"
        elif args_match_id := config.match.match_id:
            per_match_id = args_match_id
        else:
            per_match_id = _dt.datetime.now(_dt.timezone.utc).strftime("match-%Y%m%d-%H%M%S")
        seed = config.match.seed + match_number - 1
        match_config = config.model_copy(
            update={"match": config.match.model_copy(update={"match_id": per_match_id, "seed": seed})}
        )

        # Emit match-started event so UI updates immediately.
        _append_event("match-started", {
            "match_number": match_number,
            "season_length": season_length,
            "match_id": per_match_id,
            "seed": seed,
            "started_at": _dt.datetime.now(_dt.timezone.utc).isoformat(),
        })

        match_log = TickEngine().run_match(  # sync, blocking
            match_config,
            team_codes=team_codes,
            team_meta=team_meta,
            team_languages=team_languages,
        )

        # Read final score defensively from match_log.
        final_score_dict = {"team_a": 0, "team_b": 0}
        try:
            if hasattr(match_log, '_final_state') and 'final_score' in match_log._final_state:
                final_score_dict = match_log._final_state['final_score']
        except Exception:
            pass

        a, b = final_score_dict.get("team_a", 0), final_score_dict.get("team_b", 0)

        _update_series_json(match_number, per_match_id, seed, final_score_dict)
        _append_event("match-completed", {
            "match_number": match_number,
            "match_id": per_match_id,
            "final_score": final_score_dict,
            "completed_at": _dt.datetime.now(_dt.timezone.utc).isoformat(),
        })
        print(f"[season] match {match_number}/{season_length} complete | team_a {a} - team_b {b}", flush=True)

    # Finalize series.json with winner/status (arena mode only).
    if arena_s_dir is not None:
        series_score = {"team_a": 0, "team_b": 0}
        try:
            data = _json.loads((arena_s_dir / "series.json").read_text(encoding="utf-8"))
            series_score = data.get("score", series_score)
        except Exception:
            pass
        _finalize_series_json(series_score)

    # Story 005: closure line
    print(f"[season] season complete | {season_length} matches played", flush=True)


def _record_series_failure(arena_dir: str | None, arena_id: str | None, reason: str) -> None:
    """Tell the arena pages that the series has ended early, and why (issue #225)."""
    import datetime as _dt
    import json as _json
    import os as _os

    if not arena_dir or not arena_id:
        return
    path = Path(arena_dir) / f"series_{arena_id}" / "series.json"
    try:
        data = _json.loads(path.read_text(encoding="utf-8"))
        data.update(status="errored", error=" ".join(reason.split())[:400],
                    completed_iso=_dt.datetime.now(_dt.timezone.utc).isoformat())
        tmp = path.with_suffix(".json.tmp")
        tmp.write_text(_json.dumps(data, indent=2), encoding="utf-8")
        _os.replace(tmp, path)
    except (OSError, ValueError) as exc:
        print(f"[cli] could not record the failure of series {arena_id}: {exc}", file=sys.stderr)


def _team_strategy(config_path: str, slug: str) -> str:
    """File of the strategy that a team plays. The config is <data>/configs/<name>.yaml."""
    data_home = Path(config_path).resolve().parent.parent
    return str(strategy_file(data_home, entrant(data_home, slug, None)["strategy_name"]))


def main() -> None:
    parser = _build_parser()
    args = parser.parse_args()
    if args.command != "run":
        parser.error("only 'run' command is supported")
        return
    try:
        config = load_config(args.config, teams={"team_a": args.team_a, "team_b": args.team_b})
    except Exception as exc:
        print(f"[agent_pitch] config load failed: {exc}", file=sys.stderr)
        sys.exit(1)

    # Apply --match-id override if supplied. The config is frozen=True
    # (Pydantic), so we construct a new MatchParams + new MatchConfig with
    # the override applied. Per ADR-0021, match_id is per-run and supplied
    # at start time, not persisted in the saved config.
    if args.match_id is not None:
        new_match = config.match.model_copy(update={"match_id": args.match_id})
        config = config.model_copy(update={"match": new_match})

    # Apply --log-dir override (HTTP API supplies <DATA_HOME>/matches/).
    if args.log_dir is not None:
        new_output = config.output.model_copy(update={"log_dir": args.log_dir})
        config = config.model_copy(update={"output": new_output})

    # Apply --seed override (UI Start sub-view's seed_override field).
    # The match section of MatchConfig is frozen, so model_copy a new one.
    if args.seed is not None:
        new_match = config.match.model_copy(update={"seed": args.seed})
        config = config.model_copy(update={"match": new_match})
        print(f"[cli] --seed override applied: config.match.seed = {args.seed}", flush=True)
    else:
        print(f"[cli] using config seed: {config.match.seed}", flush=True)

    # Apply --knockout override (cup_runner passes this for knockout rounds).
    # config.simulation is frozen, so model_copy a new one.
    if getattr(args, "knockout", False):
        new_sim = config.simulation.model_copy(update={"knockout": True})
        config = config.model_copy(update={"simulation": new_sim})
        print("[cli] --knockout enabled: extra time + shootout active", flush=True)

    # Apply --global-defaults overlay. The Config UI's Game tab writes to
    # this YAML; we read the simulation-relevant subset and overlay it onto
    # config.simulation so Game-tab edits take effect without each saved
    # match config carrying its own copy. Match-level fields stay per-match.
    if args.global_defaults is not None:
        import yaml as _yaml
        from pydantic import ValidationError as _ValidationError
        gd_path = Path(args.global_defaults)
        if gd_path.exists():
            try:
                gd_data = _yaml.safe_load(gd_path.read_text()) or {}
            except (_yaml.YAMLError, OSError) as exc:
                print(f"[cli] --global-defaults parse failed (ignored): {exc}", file=sys.stderr)
                gd_data = {}
            sim_fields = set(type(config.simulation).model_fields.keys())
            overrides = {k: v for k, v in gd_data.items() if k in sim_fields}
            if overrides:
                try:
                    # Construct a new SimulationConfig (rather than model_copy
                    # with `update=`) so Pydantic re-runs field validators.
                    # model_copy(update=...) bypasses validation in v2 — a
                    # bad value (e.g. goal_reset_ticks=9999) would silently
                    # land in the runtime config without this.
                    SimulationCls = type(config.simulation)
                    merged_sim_data = {**config.simulation.model_dump(), **overrides}
                    new_sim = SimulationCls(**merged_sim_data)
                    config = config.model_copy(update={"simulation": new_sim})
                    print(f"[cli] --global-defaults applied: {len(overrides)} simulation overrides "
                          f"({sorted(overrides.keys())})", flush=True)
                except (_ValidationError, TypeError, ValueError) as exc:
                    # Bad values in global-defaults shouldn't kill the match —
                    # log and fall back to whatever simulation values the
                    # match config already had (or SimulationConfig defaults).
                    print(f"[cli] --global-defaults overlay rejected (kept current simulation): {exc}",
                          file=sys.stderr)
        else:
            print(f"[cli] --global-defaults path does not exist: {gd_path}", file=sys.stderr)

    # A team brings its tactics (issue #239); --strategy and --baseline replace them.
    paths = {}
    for side in ("a", "b"):
        path = getattr(args, f"strategy_{side}") or args.baseline
        if path is None:
            try:
                path = _team_strategy(args.config, getattr(config, f"team_{side}").team_id)
            except TeamLibraryError as exc:
                parser.error(f"{exc}. Use --strategy-{side}, or write one: agent-pitch generate-strategy")
        paths[side] = path

    try:
        asyncio.run(_run_season(
            args.config, args.season_length, config,
            strategy_a_path=paths["a"],
            strategy_b_path=paths["b"],
            arena_id=args.arena_id,
            arena_dir=args.arena_dir,
        ))
    except KeyboardInterrupt:
        _record_series_failure(args.arena_dir, args.arena_id, "Stopped")
        print("[agent_pitch] Season aborted.", file=sys.stdout)
        sys.exit(130)
    except Exception as exc:
        _record_series_failure(args.arena_dir, args.arena_id, f"{type(exc).__name__}: {exc}")
        raise


__all__ = ["main", "_run_season", "_build_parser"]