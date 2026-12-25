from __future__ import annotations

import csv
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable

from valscout.spatial.abilities import categorize_ability
from valscout.spatial.callouts import nearest_callout
from valscout.spatial.maps import get_map_definition
from valscout.spatial.setups import nearest_site


TITLE = "val"

TABLE_COLUMNS: dict[str, tuple[str, ...]] = {
    "rounds": ("series_id", "game_id", "map", "patch", "round_no", "team_id", "team_name", "side", "won", "start_ts", "comp_key"),
    "ability_casts": ("event_id", "series_id", "game_id", "round_no", "t_round_s", "player_id", "player_name", "team_id", "team_name", "agent", "ability", "category", "side", "x", "y", "z", "aim_x", "aim_y", "callout"),
    "kills": ("event_id", "series_id", "game_id", "round_no", "t_round_s", "killer_id", "killer_name", "victim_id", "victim_name", "weapon", "kx", "ky", "vx", "vy"),
    "purchases": ("event_id", "series_id", "game_id", "round_no", "t_round_s", "player_id", "player_name", "team_id", "team_name", "agent", "item", "acquired_via"),
    "weapon_holdings": ("event_id", "series_id", "game_id", "round_no", "player_id", "player_name", "team_id", "team_name", "agent", "weapon", "acquired_via", "side", "setup_x", "setup_y", "setup_t_s", "callout", "aggression"),
    "bomb_events": ("event_id", "series_id", "game_id", "round_no", "t_round_s", "action", "player_id", "player_name", "team_id", "team_name", "agent", "side", "x", "y", "callout", "site"),
}

BOMB_ACTIONS: tuple[tuple[str, str], ...] = (
    ("completed-plantbomb", "plant"),
    ("completed-defusebomb", "defuse"),
    ("completed-begindefusebomb", "defuse_started"),
)


def _norm_key(value: str) -> str:
    return "".join(char.lower() for char in value if char.isalnum())


def _first(mapping: Any, *keys: str) -> Any:
    if not isinstance(mapping, dict):
        return None
    indexed = {_norm_key(str(key)): value for key, value in mapping.items()}
    for key in keys:
        value = indexed.get(_norm_key(key))
        if value is not None:
            return value
    return None


def _id(value: Any) -> str | None:
    if isinstance(value, dict):
        value = _first(value, "id", "playerId", "teamId", "gameId", "characterId")
    return None if value is None else str(value)


def _name(value: Any) -> str | None:
    if isinstance(value, dict):
        value = _first(value, "name", "displayName", "slug")
    return None if value is None else str(value)


def _entity(event: dict[str, Any], side: str) -> dict[str, Any]:
    value = event.get(side)
    return value if isinstance(value, dict) else {}


def _nested_entity_id(entity: dict[str, Any], *keys: str) -> str | None:
    for key in keys:
        value = _first(entity, key)
        if value is not None:
            return _id(value)
    state = entity.get("state")
    for key in keys:
        value = _first(state, key)
        if value is not None:
            return _id(value)
    return None


def _walk(value: Any):
    if isinstance(value, dict):
        yield value
        for nested in value.values():
            yield from _walk(nested)
    elif isinstance(value, list):
        for nested in value:
            yield from _walk(nested)


def _timestamp(value: Any) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None


def _coord(value: Any) -> float | None:
    try:
        return float(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def _side_name(value: Any) -> str | None:
    if value is None:
        return None
    side = str(value).strip().lower()
    if side in {"defense", "defender", "defenders", "def"}:
        return "def"
    if side in {"attack", "attacker", "attackers", "atk", "offense", "offence"}:
        return "atk"
    return side


def _position(value: Any) -> dict[str, float | None]:
    position = _first(value, "position")
    if not isinstance(position, dict):
        position = value if isinstance(value, dict) else {}
    return {axis: _coord(_first(position, axis)) for axis in ("x", "y", "z")}


def _lookup_name(index: dict[str, dict[str, Any]], identifier: str | None) -> str | None:
    return _name(index.get(identifier)) if identifier is not None else None


def _read_csv(path: Path) -> list[dict[str, str]]:
    if not path.is_file():
        return []
    with path.open(newline="", encoding="utf-8-sig") as stream:
        rows = list(csv.DictReader(stream))
    # meta/ is shared by every GRID title, so drop the rows of other games such as League of Legends.
    return [row for row in rows if str(row.get("title", TITLE)).lower() == TITLE]


def load_metadata(meta_dir: str | Path) -> dict[str, Any]:
    """Load small CSV lookup tables without loading any GRID event feed into memory."""
    root = Path(meta_dir)
    tables = {name: _read_csv(root / f"{name}.csv") for name in ("teams", "players", "characters", "games", "rosters", "tournaments")}

    def by_id(rows: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
        result = {}
        for row in rows:
            identifier = _id(_first(row, "id", "teamId", "playerId", "characterId", "gameId"))
            if identifier is not None:
                result[identifier] = row
        return result

    roster_by_player: dict[str, dict[str, Any]] = {}
    for row in tables["rosters"]:
        player_id = _id(_first(row, "playerId", "player_id"))
        if player_id is not None:
            roster_by_player[player_id] = row

    series_rows = _read_csv(root.parent / "val" / "series.csv")
    return {
        "tables": tables,
        "teams": by_id(tables["teams"]),
        "players": by_id(tables["players"]),
        "characters": by_id(tables["characters"]),
        "games": by_id(tables["games"]),
        "rosters": roster_by_player,
        "series": series_rows,
    }


def _game_metadata(game_id: str | None, metadata: dict[str, Any]) -> dict[str, Any]:
    games = metadata.get("games", {})
    return games.get(game_id, {}) if game_id is not None and isinstance(games, dict) else {}


def _map_name(value: Any) -> str | None:
    if isinstance(value, dict):
        value = _first(value, "displayName", "name", "mapName")
    if value is None:
        return None
    name = str(value)
    definition = get_map_definition(name)
    return definition["name"] if definition else name


def _event_map_names(event: dict[str, Any]) -> dict[str | None, str]:
    """Return the map of every game an event mentions, keyed by game id.

    One event can carry the whole series state, which lists every game of the series with
    its own map, so maps are matched to their game id instead of taking the first one found.
    A map carried by a node without an id is stored under ``None``.
    """
    found: dict[str | None, str] = {}
    for source_name in ("target", "actor", "seriesState", "seriesStateDelta"):
        for node in _walk(event.get(source_name)):
            name = _map_name(_first(node, "map", "mapName"))
            if name:
                found.setdefault(_id(node), name)
    return found


def _event_game_id(event: dict[str, Any], metadata: dict[str, Any]) -> str | None:
    for entity_name in ("actor", "target"):
        entity = _entity(event, entity_name)
        if str(entity.get("type", "")).lower() == "game":
            return _id(entity)
        # Non-game entities can store their own id in a scoped state.game object.
        value = _nested_entity_id(entity, "gameId")
        if value:
            return value
    for state_name in ("seriesState", "seriesStateDelta"):
        state = event.get(state_name)
        for node in _walk(state):
            if str(_first(node, "type") or "").lower() == "game":
                return _id(node)
            game_id = _first(node, "gameId", "game_id")
            if game_id is not None:
                return _id(game_id)
    return None


def _round_hint(event: dict[str, Any]) -> int | None:
    for value in (event.get("target"), event.get("actor"), event.get("seriesState"), event.get("seriesStateDelta")):
        for node in _walk(value):
            candidate = _first(node, "roundNumber", "roundNo", "round_no", "number")
            if isinstance(candidate, (int, float)) and int(candidate) > 0:
                return int(candidate)
    return None


def _team_records(event: dict[str, Any]) -> list[tuple[str, str | None]]:
    found = {}
    for state_name in ("seriesState", "seriesStateDelta", "actor", "target"):
        for node in _walk(event.get(state_name)):
            node_type = str(_first(node, "type") or "").lower()
            side = _first(node, "side", "currentSide")
            team_id = _id(node) if node_type == "team" else _id(_first(node, "team", "teamId", "team_id"))
            if team_id and (node_type == "team" or side is not None):
                found[team_id] = _side_name(side)
    return list(found.items())


def _player_fields(entity: dict[str, Any], metadata: dict[str, Any]) -> dict[str, Any]:
    state = entity.get("state") if isinstance(entity.get("state"), dict) else {}
    player_id = _id(entity)
    team_id = _nested_entity_id(entity, "team", "teamId", "team_id")
    roster = metadata.get("rosters", {}).get(player_id, {}) if player_id else {}
    if team_id is None:
        team_id = _id(_first(roster, "teamId", "team_id"))
    character = _first(state, "character", "agent")
    character_id = _id(character)
    agent_name = _lookup_name(metadata.get("characters", {}), character_id) or _name(character)
    if agent_name is None and character_id:
        agent_name = _name(metadata.get("characters", {}).get(character_id, {}))
    return {
        "player_id": player_id,
        "player_name": _lookup_name(metadata.get("players", {}), player_id) or _name(state),
        "team_id": team_id,
        "team_name": _lookup_name(metadata.get("teams", {}), team_id),
        "agent": agent_name,
        "side": _side_name(_first(state, "side", "currentSide")),
        "state": state,
    }


def _weapon_name(event: dict[str, Any]) -> str | None:
    actor_delta = _entity(event, "actor").get("stateDelta")
    for scope in ("round", "game", "series"):
        weapon_kills = _first(_first(actor_delta, scope), "weaponKills")
        if isinstance(weapon_kills, dict) and len(weapon_kills) == 1:
            return next(iter(weapon_kills))

    for entity_name in ("target", "actor"):
        entity = _entity(event, entity_name)
        state = entity.get("state") if isinstance(entity.get("state"), dict) else {}
        candidates = (_first(entity, "weapon", "item"), _first(state, "weapon", "item"))
        for candidate in candidates:
            name = _name(candidate)
            if name:
                return name
    for node in _walk(event.get("action")):
        name = _name(node)
        if name:
            return name
    return None


def _is_profile_weapon(name: str | None) -> bool:
    if not name:
        return False
    normalized = _norm_key(name)
    return normalized in {"operator", "odin"} or normalized.endswith("operator") or normalized.endswith("odin")


def _ability_name(event: dict[str, Any]) -> str | None:
    for entity_name in ("target", "actor"):
        entity = _entity(event, entity_name)
        if str(entity.get("type", "")).lower() in {"ability", "characterability"}:
            state = entity.get("state")
            return _name(entity) or _name(state) or _id(entity)
        for source in (entity, entity.get("state")):
            value = _first(source, "ability", "abilityId", "abilityName")
            if value is not None:
                return _name(value) or str(value)
    return None


def _supplement_position(cast: dict[str, Any] | None) -> tuple[dict[str, float | None], float | None, float | None]:
    if not cast:
        return {"x": None, "y": None, "z": None}, None, None
    quality = str(cast.get("quality", "")).lower()
    interpolated = cast.get("interpolated") if isinstance(cast.get("interpolated"), dict) else None
    if quality == "gap_exceeded":
        frames = [frame for frame in (cast.get("frame_before"), cast.get("frame_after")) if isinstance(frame, dict)]
        frames.sort(key=lambda frame: abs(_coord(frame.get("offset_ms")) or float("inf")))
        interpolated = frames[0] if frames else None
    position = _position(interpolated)
    view = _first(interpolated, "view") if isinstance(interpolated, dict) else None
    return position, _coord(_first(view, "x")), _coord(_first(view, "y"))


def _state_position(state: Any) -> dict[str, float | None]:
    """Return the live map position carried by a full-state player entity."""
    return _position(_first(state, "position") or _first(_first(state, "game"), "position") or state)


def _inventory_weapons(state: Any) -> list[str]:
    items = _first(_first(state, "game"), "inventory")
    entries = _first(items, "items") if isinstance(items, dict) else None
    names = []
    for entry in entries if isinstance(entries, list) else []:
        quantity = _first(entry, "quantity")
        if quantity is not None and not quantity:
            continue
        name = _name(entry)
        if _is_profile_weapon(name):
            names.append(str(name))
    return names


def _bomb_action(lower_type: str) -> str | None:
    for marker, action in BOMB_ACTIONS:
        if marker in lower_type:
            return action
    return None


def _row(table: str, values: dict[str, Any]) -> dict[str, Any]:
    return {column: values.get(column) for column in TABLE_COLUMNS[table]}


POSITION_COLUMNS: dict[str, tuple[str, str]] = {
    "ability_casts": ("x", "y"),
    "weapon_holdings": ("setup_x", "setup_y"),
    "bomb_events": ("x", "y"),
}


def _assign_locations(tables: dict[str, list[dict[str, Any]]], map_by_game: dict[str, str]) -> None:
    """Resolve callouts once the map of every game is known.

    A game only reveals its map part way through its event stream, so labelling positions
    while reading would attach another map's callouts to the earliest events.
    """
    for table, (x_column, y_column) in POSITION_COLUMNS.items():
        for row in tables.get(table, []):
            map_name = map_by_game.get(row.get("game_id"))
            x, y = row.get(x_column), row.get(y_column)
            point = nearest_callout(map_name, x, y)
            row["callout"] = point.name if point else None
            if "site" in row:
                row["site"] = nearest_site(map_name, x, y)


def normalize_series(
    envelopes: Iterable[dict[str, Any]],
    supplements: Iterable[dict[str, Any]] = (),
    *,
    series_id: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> dict[str, list[dict[str, Any]]]:
    """Flatten a GRID series into normalized, tabular event records."""
    metadata = metadata or {}
    tables = {name: [] for name in TABLE_COLUMNS}
    supplement_by_event = {
        str(cast["grid_event_id"]): cast
        for cast in supplements
        if cast.get("in_grid") and cast.get("grid_event_id") is not None
    }
    rounds: dict[tuple[str | None, int], dict[str, Any]] = {}
    round_no_by_game: defaultdict[str | None, int] = defaultdict(int)
    team_sides: defaultdict[str | None, dict[str, str | None]] = defaultdict(dict)
    agents_by_game_team: defaultdict[str | None, defaultdict[str, set[str]]] = defaultdict(lambda: defaultdict(set))
    invalid_games: set[str] = set()
    seen_event_ids: set[str] = set()
    active_events: defaultdict[tuple[str, str | None, str | None], list[str]] = defaultdict(list)
    reversed_event_ids: set[str] = set()
    current_game: str | None = None
    current_round: int | None = None
    round_started: datetime | None = None
    map_by_game: dict[str, str] = {}
    patch_by_game: dict[str, str] = {}
    winner_by_round: dict[tuple[str | None, int], str] = {}

    for envelope in envelopes:
        occurred_at = envelope.get("occurredAt", envelope.get("occurred_at"))
        envelope_time = _timestamp(occurred_at)
        for event in envelope.get("events", []):
            if not isinstance(event, dict):
                continue
            event_id = _id(event)
            if event_id and event_id in seen_event_ids:
                continue
            if event_id:
                seen_event_ids.add(event_id)
            event_type = str(event.get("type", ""))
            lower_type = event_type.lower()
            if "!started-game" in lower_type:
                rolled_back_id = _event_game_id(event, metadata)
                if rolled_back_id:
                    invalid_games.add(rolled_back_id)
                continue

            identified_game = _event_game_id(event, metadata)
            if identified_game:
                current_game = identified_game
            if "started-game" in lower_type:
                target = _entity(event, "target")
                current_game = _id(target) or current_game
                if current_game:
                    round_no_by_game[current_game] = 0
                    current_round = None
                    round_started = None

            game_id = current_game
            if "-!" in lower_type:
                original_type = lower_type.replace("-!", "-", 1)
                signature = (original_type, _id(_entity(event, "actor")), _id(_entity(event, "target")))
                matching_events = active_events[signature]
                if matching_events:
                    reversed_event_ids.add(matching_events.pop())
                continue

            game_meta = _game_metadata(game_id, metadata)
            if game_id:
                if game_id not in map_by_game:
                    found = _event_map_names(event)
                    for found_id, found_map in found.items():
                        if found_id:
                            map_by_game.setdefault(found_id, found_map)
                    # An unidentified map is only safe to use when the event names one map.
                    if game_id not in map_by_game and len(set(found.values())) == 1:
                        map_by_game[game_id] = next(iter(found.values()))
                if game_id not in map_by_game:
                    metadata_map = _map_name(_first(game_meta, "map", "mapName"))
                    if metadata_map:
                        map_by_game[game_id] = metadata_map
                patch = _first(game_meta, "patch", "version")
                if patch is not None:
                    patch_by_game.setdefault(game_id, str(patch))
            for team_id, side in _team_records(event):
                if side is not None or team_id not in team_sides[game_id]:
                    team_sides[game_id][team_id] = side

            if "started-round" in lower_type or lower_type.endswith("-started-round"):
                hint = _round_hint(event)
                if hint is None or hint <= round_no_by_game[game_id]:
                    hint = round_no_by_game[game_id] + 1
                round_no_by_game[game_id] = hint
                current_round = hint
                round_started = envelope_time
                round_key = (game_id, hint)
                rounds[round_key] = {
                    "game_id": game_id,
                    "round_no": hint,
                    "start_ts": occurred_at,
                    "map": map_by_game.get(game_id),
                    "patch": patch_by_game.get(game_id),
                    "winner": None,
                }

            round_key = (game_id, current_round) if current_round is not None else None

            if "won-round" in lower_type and round_key:
                winner = _id(_entity(event, "actor")) or _nested_entity_id(_entity(event, "actor"), "team", "teamId")
                if winner:
                    winner_by_round[round_key] = winner

            actor = _entity(event, "actor")
            target = _entity(event, "target")
            actor_player = _player_fields(actor, metadata)
            target_player = _player_fields(target, metadata)
            for player in (actor_player, target_player):
                if game_id and player["team_id"] and player["agent"]:
                    agents_by_game_team[game_id][player["team_id"]].add(player["agent"])
            elapsed = None
            if envelope_time and round_started:
                elapsed = max(0.0, (envelope_time - round_started).total_seconds())

            if lower_type == "player-used-ability" or lower_type.endswith("-used-ability"):
                ability = _ability_name(event)
                cast = supplement_by_event.get(event_id or "")
                position, aim_x, aim_y = _supplement_position(cast)
                tables["ability_casts"].append(_row("ability_casts", {
                    "event_id": event_id,
                    "series_id": series_id or _id(envelope.get("seriesId")),
                    "game_id": game_id,
                    "round_no": current_round,
                    "t_round_s": elapsed,
                    "player_id": actor_player["player_id"],
                    "player_name": actor_player["player_name"],
                    "team_id": actor_player["team_id"],
                    "team_name": actor_player["team_name"],
                    "agent": actor_player["agent"],
                    "ability": ability,
                    "category": categorize_ability(ability),
                    "side": actor_player["side"],
                    "x": position["x"], "y": position["y"], "z": position["z"],
                    "aim_x": aim_x, "aim_y": aim_y, "callout": None,
                }))

            if "killed-player" in lower_type:
                killer_state = actor_player["state"]
                victim_state = target_player["state"]
                killer_position = _position(_first(killer_state, "position") or _first(killer_state, "game") or killer_state)
                victim_position = _position(_first(victim_state, "position") or _first(victim_state, "game") or victim_state)
                weapon = _weapon_name(event)
                tables["kills"].append(_row("kills", {
                    "event_id": event_id,
                    "series_id": series_id or _id(envelope.get("seriesId")),
                    "game_id": game_id,
                    "round_no": current_round,
                    "t_round_s": elapsed,
                    "killer_id": actor_player["player_id"],
                    "killer_name": actor_player["player_name"],
                    "victim_id": target_player["player_id"],
                    "victim_name": target_player["player_name"],
                    "weapon": weapon,
                    "kx": killer_position["x"], "ky": killer_position["y"],
                    "vx": victim_position["x"], "vy": victim_position["y"],
                }))

                if _is_profile_weapon(weapon):
                    x, y = killer_position["x"], killer_position["y"]
                    tables["weapon_holdings"].append(_row("weapon_holdings", {
                        "event_id": event_id, "series_id": series_id or _id(envelope.get("seriesId")),
                        "game_id": game_id, "round_no": current_round,
                        "player_id": actor_player["player_id"], "player_name": actor_player["player_name"],
                        "team_id": actor_player["team_id"], "team_name": actor_player["team_name"],
                        "agent": actor_player["agent"], "weapon": weapon, "acquired_via": "kill",
                        "side": actor_player["side"], "setup_x": x, "setup_y": y,
                        "setup_t_s": elapsed, "callout": None, "aggression": None,
                    }))

            bomb_action = _bomb_action(lower_type)
            if bomb_action and actor_player["player_id"]:
                position = _state_position(actor_player["state"])
                tables["bomb_events"].append(_row("bomb_events", {
                    "event_id": event_id, "series_id": series_id or _id(envelope.get("seriesId")),
                    "game_id": game_id, "round_no": current_round, "t_round_s": elapsed,
                    "action": bomb_action,
                    "player_id": actor_player["player_id"], "player_name": actor_player["player_name"],
                    "team_id": actor_player["team_id"], "team_name": actor_player["team_name"],
                    "agent": actor_player["agent"], "side": actor_player["side"],
                    "x": position["x"], "y": position["y"],
                    "callout": None, "site": None,
                }))

            # Full-state events list each player's inventory, which observes weapon possession
            # directly instead of inferring it from kills.
            for player in (actor_player, target_player):
                if not player["player_id"]:
                    continue
                position = _state_position(player["state"])
                for weapon in _inventory_weapons(player["state"]):
                    tables["weapon_holdings"].append(_row("weapon_holdings", {
                        "event_id": f"{event_id}:{player['player_id']}:{_norm_key(weapon)}",
                        "series_id": series_id or _id(envelope.get("seriesId")),
                        "game_id": game_id, "round_no": current_round,
                        "player_id": player["player_id"], "player_name": player["player_name"],
                        "team_id": player["team_id"], "team_name": player["team_name"],
                        "agent": player["agent"], "weapon": weapon, "acquired_via": "inventory",
                        "side": player["side"], "setup_x": position["x"], "setup_y": position["y"],
                        "setup_t_s": elapsed, "callout": None, "aggression": None,
                    }))

            if "purchased-item" in lower_type or "pickedup-item" in lower_type:
                item = _name(target.get("state")) or _name(target) or _id(target)
                acquired_via = "purchase" if "purchased-item" in lower_type else "pickup"
                player = actor_player
                tables["purchases"].append(_row("purchases", {
                    "event_id": event_id, "series_id": series_id or _id(envelope.get("seriesId")),
                    "game_id": game_id, "round_no": current_round, "t_round_s": elapsed,
                    "player_id": player["player_id"], "player_name": player["player_name"],
                    "team_id": player["team_id"], "team_name": player["team_name"],
                    "agent": player["agent"], "item": item, "acquired_via": acquired_via,
                }))
                if _is_profile_weapon(item):
                    tables["weapon_holdings"].append(_row("weapon_holdings", {
                        "event_id": event_id, "series_id": series_id or _id(envelope.get("seriesId")),
                        "game_id": game_id, "round_no": current_round,
                        "player_id": player["player_id"], "player_name": player["player_name"],
                        "team_id": player["team_id"], "team_name": player["team_name"],
                        "agent": player["agent"], "weapon": item, "acquired_via": acquired_via,
                        "side": player["side"], "setup_x": None, "setup_y": None,
                        "setup_t_s": elapsed, "callout": None, "aggression": None,
                    }))

            if "dropped-item" in lower_type:
                item = _name(target.get("state")) or _name(target) or _id(target)
                if _is_profile_weapon(item):
                    tables["weapon_holdings"].append(_row("weapon_holdings", {
                        "event_id": event_id, "series_id": series_id or _id(envelope.get("seriesId")),
                        "game_id": game_id, "round_no": current_round,
                        "player_id": actor_player["player_id"], "player_name": actor_player["player_name"],
                        "team_id": actor_player["team_id"], "team_name": actor_player["team_name"],
                        "agent": actor_player["agent"], "weapon": item, "acquired_via": "drop",
                        "side": actor_player["side"], "setup_x": None, "setup_y": None,
                        "setup_t_s": elapsed, "callout": None, "aggression": None,
                    }))

            if "ended-round" in lower_type and round_key:
                rounds[round_key]["end_ts"] = occurred_at
            if event_id:
                signature = (lower_type, _id(actor), _id(target))
                active_events[signature].append(event_id)

    # Emit one round row per team in the game so denominators remain side/team aware.
    team_ids_by_game: defaultdict[str | None, set[str]] = defaultdict(set)
    for game_id, values in team_sides.items():
        team_ids_by_game[game_id].update(values)
    for (game_id, _round_no), round_data in rounds.items():
        game_meta = _game_metadata(game_id, metadata)
        for key in ("team1Id", "team2Id", "teamAId", "teamBId", "homeTeamId", "awayTeamId"):
            team_id = _id(_first(game_meta, key))
            if team_id:
                team_ids_by_game[game_id].add(team_id)
        teams_for_game = team_ids_by_game.get(game_id) or {None}
        for team_id in teams_for_game:
            composition = sorted(agents_by_game_team[game_id].get(team_id, set()))
            tables["rounds"].append(_row("rounds", {
                "series_id": series_id,
                "game_id": game_id,
                "map": map_by_game.get(game_id) or round_data.get("map"),
                "patch": round_data.get("patch"),
                "round_no": round_data["round_no"],
                "team_id": team_id,
                "team_name": _lookup_name(metadata.get("teams", {}), team_id),
                "side": team_sides[game_id].get(team_id),
                "won": winner_by_round.get((game_id, round_data["round_no"])) == team_id if team_id else None,
                "start_ts": round_data.get("start_ts"),
                "comp_key": ",".join(composition) if len(composition) == 5 else None,
            }))

    _assign_locations(tables, map_by_game)

    if invalid_games:
        for table_rows in tables.values():
            table_rows[:] = [row for row in table_rows if row.get("game_id") not in invalid_games]
    if reversed_event_ids:
        for table_rows in tables.values():
            table_rows[:] = [
                row for row in table_rows
                if str(row.get("event_id") or "").split(":")[0] not in reversed_event_ids
            ]
    return tables