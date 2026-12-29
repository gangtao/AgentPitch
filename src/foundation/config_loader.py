"""YAML configuration file parser and load orchestrator for the Agent Pitch project.

Phase 1-3 of the configuration loading pipeline:
- Phase 1: YAML parsing with comprehensive error handling
- Phase 2: Section validation and preprocessing (role defaults, player IDs, API keys)
- Phase 3: Pydantic model validation and log_dir creation
"""

from __future__ import annotations

import os
import yaml
from typing import Any
from pydantic import ValidationError

from src.foundation.config_errors import ConfigError


def parse_yaml(path: str) -> dict[str, Any]:
    """Phase 1 of the config load pipeline. Returns the raw parsed YAML as a dict.

    Raises ConfigError on:
      - File not found
      - Permission denied
      - Empty file (yaml.safe_load returns None)
      - YAML syntax errors
      - Top-level YAML that is not a mapping
    """
    # Distinguish "not found" from "exists but unreadable" before opening
    if not os.path.exists(path):
        raise ConfigError(f"Config file not found: {path}")
    if not os.access(path, os.R_OK):
        raise ConfigError(f"Config file is not readable (permission denied): {path}")

    try:
        with open(path, "r", encoding="utf-8") as f:
            raw = yaml.safe_load(f)
    except PermissionError as e:
        # Defensive — os.access can race; surface the same message
        raise ConfigError(f"Config file is not readable (permission denied): {path}") from e
    except yaml.YAMLError as e:
        line = _extract_yaml_line(e)
        line_str = f":{line}" if line is not None else ""
        raise ConfigError(f"Config parse error at {path}{line_str}: {e}") from e

    if raw is None:
        raise ConfigError(f"Config file is empty: {path}")
    if not isinstance(raw, dict):
        raise ConfigError(
            f"Config file must be a YAML mapping, got {type(raw).__name__}: {path}"
        )
    return raw


def _extract_yaml_line(exc: yaml.YAMLError) -> int | None:
    """Pull line number from a yaml.YAMLError if available (1-indexed)."""
    mark = getattr(exc, "problem_mark", None)
    if mark is None:
        return None
    # PyYAML's mark.line is 0-indexed; convert to 1-indexed for human messages.
    return mark.line + 1


# Required top-level sections for a valid match configuration
REQUIRED_SECTIONS = ("match", "output", "team_a", "team_b")


def load_config(path: str, teams: dict[str, str] | None = None) -> "MatchConfig":
    """Single public entry point. Loads, validates, returns immutable MatchConfig.

    Orchestrates the three-phase configuration loading pipeline:
    1. Parse YAML file (parse_yaml)
    2. Validate sections and preprocess (apply defaults, assign IDs, read API keys)
    3. Validate via Pydantic models and create log_dir

    Raises ConfigError for any failure. Caller (CLI Orchestrator) prints message
    to stderr and exits with code 1.

    Args:
        path: Filesystem path to YAML configuration file
        teams: Who plays, e.g. {"team_a": "red", "team_b": "blue"}. Only a file from
            before names teams itself; then these play instead.

    Returns:
        Immutable MatchConfig instance ready for simulation use
    """
    # Import here to avoid circular imports
    from src.foundation.config_models import MatchConfig

    # Phase 1: Parse YAML
    raw = {**parse_yaml(path), **{slot: slug for slot, slug in (teams or {}).items() if slug}}

    # Phase 2: Preprocess (section checks first, then per-team transformation)
    _check_required_sections(raw, path)
    preprocessed = _preprocess(raw, path)

    # Phase 3: Validate via Pydantic
    try:
        cfg = MatchConfig(**preprocessed)
    except ValidationError as e:
        raise ConfigError(_format_validation_error(e)) from e

    # Post-validation side effect: ensure log_dir exists
    _ensure_log_dir(cfg.output.log_dir)
    return cfg


def _check_required_sections(raw: dict, path: str) -> None:
    """Validate that all required top-level sections are present in the configuration.

    Args:
        raw: Parsed YAML as a dict
        path: Original file path for error messaging

    Raises:
        ConfigError: If any required section is missing
    """
    for section in REQUIRED_SECTIONS:
        if section not in raw:
            hint = ". A match config does not say who plays: use --team-a and --team-b" if section.startswith("team_") else ""
            raise ConfigError(f"{os.path.basename(path)} is missing required section: {section}{hint}")


def _preprocess(raw: dict, match_path: str) -> dict:
    """Apply role defaults, assign player IDs, read API keys per team.

    `team_a` and `team_b` are team-id slugs that resolve to
    `<configs_dir>/teams/<slug>.yaml`. Inline team dicts are rejected with a
    migration hint.
    """
    from src.foundation.config_preprocessor import (
        apply_role_defaults,
        assign_player_ids,
        read_api_key,
        apply_player_name_default,
    )

    configs_dir = os.path.dirname(os.path.abspath(match_path))

    out: dict = {"match": raw["match"], "output": raw["output"]}
    if "simulation" in raw:
        out["simulation"] = raw["simulation"]

    for slot in ("team_a", "team_b"):
        team_raw = _resolve_team(raw[slot], slot, configs_dir)
        team_raw.pop("api_key", None)  # defensive
        provider = team_raw.get("llm_provider")
        team_raw["api_key"] = read_api_key(provider) if provider else ""

        raw_players = team_raw.get("players")
        ided = assign_player_ids(slot, raw_players)
        players = []
        for i, p in enumerate(ided):
            with_role = apply_role_defaults(p, p.get("role", ""))
            with_role["player_id"] = p["player_id"]
            with_name = apply_player_name_default(with_role, i)
            players.append(with_name)
        team_raw["players"] = players
        team_raw["bench"] = _preprocess_bench(slot, team_raw.get("bench"), len(players))
        out[slot] = team_raw

    return out


def _preprocess_bench(slot: str, raw_bench, starters: int) -> list[dict]:
    """Same treatment as the starters; ids continue after the starting line-up."""
    from src.foundation.config_preprocessor import apply_player_name_default, apply_role_defaults

    if raw_bench is None:
        return []
    if not isinstance(raw_bench, list):
        raise ConfigError(f"{slot}: bench must be a list of players")
    bench = []
    for i, p in enumerate(raw_bench, start=starters):
        player = apply_role_defaults(p, p.get("role", ""))
        player["player_id"] = f"{slot}_{i}"
        bench.append(apply_player_name_default(player, i))
    return bench


def _resolve_team(value, slot: str, configs_dir: str) -> dict:
    """Resolve a match-config team reference to a raw team dict.

    `value` must be a slug string (e.g. "manchester"). Inline dicts are
    rejected with a migration hint pointing at `data/configs/teams/`.
    """
    if isinstance(value, dict):
        raise ConfigError(
            f"{slot} must be a team slug string; inline team definitions are no longer "
            f"supported. Move the team to data/configs/teams/<slug>.yaml and reference "
            f"it as `{slot}: <slug>`."
        )
    if not isinstance(value, str):
        raise ConfigError(
            f"{slot} must be a team slug string, got {type(value).__name__}: {value!r}"
        )

    slug = value
    team_path = os.path.join(configs_dir, "teams", f"{slug}.yaml")
    if not os.path.exists(team_path):
        raise ConfigError(
            f"team config '{slug}' not found at {team_path}"
        )

    team_raw = parse_yaml(team_path)
    declared = team_raw.get("team_id")
    if declared != slug:
        raise ConfigError(
            f"team config '{slug}.yaml' declares team_id {declared!r} — must match filename"
        )
    return team_raw


def _format_validation_error(e: ValidationError) -> str:
    """Convert Pydantic v2 ValidationError to a single field-path-prefixed message.

    Uses only the first error for fail-fast behavior per ADR-0003.

    Args:
        e: Pydantic ValidationError containing one or more validation failures

    Returns:
        Human-readable error message with field path prefix
    """
    errors = e.errors()
    if not errors:
        return str(e)
    first = errors[0]
    loc = ".".join(str(x) for x in first["loc"])
    msg = first["msg"]
    return f"{loc}: {msg}"


def _ensure_log_dir(log_dir: str) -> None:
    """Create the log directory if it doesn't exist.

    Called only after successful configuration validation to avoid side effects
    from invalid configurations.

    Args:
        log_dir: Directory path to create

    Raises:
        ConfigError: If directory creation fails due to permissions or filesystem errors
    """
    try:
        os.makedirs(log_dir, exist_ok=True)
    except (OSError, PermissionError) as e:
        raise ConfigError(f"Cannot create log directory {log_dir}: {e}") from e