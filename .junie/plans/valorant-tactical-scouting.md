---
sessionId: session-261202-015113-3vtc
---

# Requirements

### Overview & Goals
Build **VAL Scout**, a web app that turns local GRID VALORANT match data into visual scouting reports for Cloud9 VALORANT and Game Changers coaches. Coaches should spend less time on manual VOD review because the app shows, on the map itself, where opponents place utility and where their Operator players set up. Every insight shows the evidence behind it, such as "12/20 rounds", the number of matches, and the sample size.

### Scope
**In scope**
- Ingesting local GRID files from the Cloud9 × JetBrains hackathon starter layout:
  - `val/series.csv`
  - `val/events_{seriesId}_grid.jsonl.zst`
  - `val-ability-supplements/{seriesId}.jsonl.zst`
  - `meta/*.csv`
- Utility Placement & Ability Analysis, prioritised in this order: placeables (Cypher trapwire/cam, Killjoy alarmbot/turret, Vyse walls, Chamber trademark, Deadlock sensors), then recon, smokes, reactive stall, flashes.
- An Operator/Odin Profiler covering:
  - buy and possession rate
  - which players and agents use it
  - defensive setup locations
  - aggressive vs passive angles
  - timing buckets in the round
  - how possession moves between players and agents
- Dynamic filters: opponent team, map, player, agent, composition, patch, side, weapon, ability, round-time window.
- Heatmaps that use both colour density and hard numbers, with an evidence panel.
- Rule-based anti-strat suggestions for Cloud9.
- Self-scouting mode that runs the same analysis on Cloud9's own matches.

**Out of scope**
- Live GRID API pulling. Data comes only from local files.
- Exact reconstruction of where abilities land. The app uses the cast position from the supplement, plus a projection along the aim direction where it is available.
- A chatbot or LLM interface.
- User accounts and authentication.

### User Stories
- As a coach, I want to pick an opponent and a map and see a heatmap of their Sentinel utility, so I can tell where traps will be without scrubbing VODs.
- As a coach, I want to see an opponent's main Operator player, where they hold, and when, so we can plan how to deal with it.
- As a player, I want simple wording like "60% of rounds (12/20) Cypher trapwire at B Main", so I understand the tendency right away.
- As a coach, I want suggested counters for each strong tendency, so prep turns into a game plan.
- As a coach, I want to run the same analysis on Cloud9, so we can find our own predictable habits.

### Functional Requirements
- **Filters**: every view responds to a shared filter bar. Choices are limited to values that exist in the data, e.g. only maps the selected team has played.
- **Utility view**:
  - Shows the map minimap with a density heatmap and clickable callout zones.
  - Each zone shows its frequency (`n/N rounds`, %).
  - A sidebar ranks the top tendencies, e.g. "Opponent A uses Sentinel utility at B Main in 60% (12/20) of defense rounds on Bind".
- **Operator view**:
  - Shows buy and possession rate per team: rounds with an Operator out of total rounds.
  - Shows each player's share of Operator rounds, broken down by agent.
  - Shows a setup heatmap for defense, with each setup labelled aggressive or passive.
  - Shows a timing breakdown in 0–20s, 20–40s, 40s+ buckets, e.g. "80% 0–20s at A Long".
  - Shows a possession timeline across rounds and matches.
- **Evidence**: every card shows the rounds analysed, the matches analysed, the date and patch range, and a confidence label (Low <10 rounds, Medium 10–24, High ≥25).
- **Anti-strat**: every tendency at or above a threshold (default ≥40% and ≥8 rounds) gets one or more suggested counters, each with the data that triggered it.
- **Self-scout**: a toggle sets the team to Cloud9 and switches the wording to "our tendencies". It adds a predictability score per player/ability, based on how concentrated their locations are.

### Non-Functional Requirements
- Coaches should not need any technical knowledge: plain-language labels, no raw coordinates by default (a hover tooltip shows X/Y).
- Ingesting the full starter dataset should finish in minutes. After that, every filter query should return in under 1 second from the local DuckDB/Parquet store.
- Runs locally with `uvicorn` plus the `vite` dev server. Python 3.11+, Node 18+.

# Technical Design

### Current Implementation
The repository is an empty PyCharm project. It contains only the sample `main.py`, so this is a greenfield build. The data follows the official hackathon starter layout (`cloud9esports/stl-hackathon-2026-grid-starter`):
- Each series is one zstd-compressed JSONL file of event envelopes: `{occurredAt, events:[{id, type, actor, target, ...}]}`.
- Relevant event types include `player-used-ability`, `player-killed-player`, purchase/inventory events, and round start/end events.
- The ability supplement adds each cast's interpolated `position` and aim, keyed by `grid_event_id`.
- `meta/` holds the teams, players, characters, games and rosters CSVs.

### Key Decisions
- **Architecture: FastAPI backend + React (Vite, TypeScript) frontend**, as the user chose. Python handles parsing and analytics. React handles the interactive map overlays.
- **Storage: normalised Parquet tables queried with DuckDB.** There is no server to run, SQL aggregations are fast, and the filtering logic is easy to reuse.
- **Spatial model: GRID game coordinates → minimap UV → callout zones.** The conversion uses each map's `xMultiplier`, `yMultiplier`, `xScalarToAdd` and `yScalarToAdd`, plus the callout points from valorant-api.com, saved to `data/static/maps.json` so no network is needed at runtime. Each event is assigned to its nearest callout, which gives coaches readable locations like "B Main".
- **Heatmaps are computed on the server as hex/grid bins.** Each bin carries counts and round sets, so the frontend draws them and the hard numbers always match the evidence panel.
- **Landing location: cast position by default.** For placeables, an optional projection along the aim direction is behind a toggle and labelled "estimated".
- **Aggressive vs passive Operator angles** are measured by distance from the defended site anchor, normalised per map. "Aggressive" means beyond the site's choke callout toward attacker space. The thresholds are in config so they can be tuned.
- **Operator holder detection**: a player has an Operator in a round if they bought it in that round or appear holding it in a kill or state snapshot. The setup position is the player's first known position as a defender holding the Operator, or the position of their first Operator kill or death.
- **Anti-strat engine: declarative rules in YAML**, evaluated against tendency records. The output can be explained and coaches can edit the rules.

### Proposed Changes
1. **Ingest** (`valscout/ingest/`):
   - Stream each `.jsonl.zst` with `zstandard`.
   - Rebuild game, round, side and round-clock context from round-start events.
   - Join the ability supplement on event id.
   - Fill in names from the meta CSVs.
   - Write Parquet tables. This is idempotent and tracked per series in a manifest.
2. **Spatial** (`valscout/spatial/`): coordinate conversion, callout assignment, site anchors, and the ability-category taxonomy (`placeable`, `recon`, `smoke`, `stall`, `flash`) in `abilities.yaml`.
3. **Analytics** (`valscout/analytics/`):
   - `filters.py` turns a `ScoutFilter` into a DuckDB WHERE clause.
   - `utility.py` computes heatmaps and tendencies.
   - `operator.py` computes buy rate, holders, setups, timing and possession changes.
   - `evidence.py` computes sample sizes and confidence.
   - `antistrat.py` evaluates the rules.
   - `selfscout.py` computes the predictability score: 1 minus normalised Shannon entropy over callouts.
4. **API** (`valscout/api/`): FastAPI routers that return Pydantic models. CORS is enabled for the Vite dev server.
5. **Frontend** (`web/`):
   - React + TS + Vite, with TanStack Query for data fetching.
   - The map is a minimap image with an SVG overlay for hex bins and callouts.
   - Recharts for bar charts and timelines.
   - Filter state lives in the URL query string, so coaches can share views.

### Data Models / Contracts
```python

# Parquet tables (core columns)

rounds(series_id, game_id, map, patch, round_no, team_id, side, won, start_ts, comp_key)
ability_casts(event_id, series_id, game_id, round_no, t_round_s, player_id, team_id,
              agent, ability, category, side, x, y, z, aim_x, aim_y, callout)
weapon_holdings(series_id, game_id, round_no, player_id, team_id, agent, weapon,
                acquired_via, side, setup_x, setup_y, setup_t_s, callout, aggression)
kills(series_id, game_id, round_no, t_round_s, killer_id, victim_id, weapon, kx, ky, vx, vy)

class ScoutFilter(BaseModel):
    team: str; map: str | None; players: list[str] = []; agents: list[str] = []
    comp: str | None; patch: list[str] = []; side: Literal['atk','def'] | None
    weapon: str | None; abilities: list[str] = []; categories: list[str] = []
    t_from: int = 0; t_to: int = 100

class Evidence(BaseModel):
    rounds: int; total_rounds: int; matches: int; pct: float
    confidence: Literal['low','medium','high']; date_range: tuple[str, str]

class HeatBin(BaseModel): u: float; v: float; count: int; rounds: int
class Tendency(BaseModel):
    id: str; text: str; callout: str; u: float; v: float; evidence: Evidence
class AntiStrat(BaseModel): tendency_id: str; title: str; detail: str; rule_id: str
```
API endpoints:
- `GET /api/meta/options?team=&map=` returns the filter choices.
- `POST /api/utility/heatmap` returns `{bins: HeatBin[], tendencies: Tendency[]}`.
- `POST /api/operator/profile` returns `{buy_rate: Evidence, holders: [...], setups: HeatBin[], timing: [...], possession: [...], tendencies}`.
- `POST /api/antistrat` returns `AntiStrat[]`.
- `POST /api/selfscout` returns the same payloads plus `predictability`.

### File Structure
```
val_scout/
├── main.py                    # replaced: CLI entry (ingest | serve)
├── pyproject.toml             # fastapi, uvicorn, duckdb, pyarrow, zstandard, pydantic, pyyaml, pytest
├── valscout/
│   ├── config.py              # data paths, thresholds
│   ├── ingest/{reader.py, normalize.py, pipeline.py}
│   ├── spatial/{maps.py, callouts.py}
│   ├── analytics/{filters.py, evidence.py, utility.py, operator.py, antistrat.py, selfscout.py}
│   ├── api/{app.py, routers/{meta,utility,operator,antistrat,selfscout}.py, schemas.py}
│   └── static/{maps.json, abilities.yaml, antistrat_rules.yaml}
├── tests/                     # pytest + small fixture .jsonl.zst
├── data/                      # gitignored: raw/ (starter repo), processed/*.parquet
└── web/
    ├── package.json, vite.config.ts
    ├── public/minimaps/*.png
    └── src/{api/, components/{FilterBar,MapCanvas,EvidenceBadge,TendencyList,AntiStratPanel}, pages/{UtilityPage,OperatorPage,SelfScoutPage}}
```

### Architecture Diagram
```mermaid
graph LR
  RAW[GRID jsonl.zst + supplements + meta] --> ING[ingest pipeline]
  MAPS[maps.json callouts] --> ING
  ING --> PQ[(Parquet + DuckDB)]
  PQ --> AN[analytics]
  RULES[antistrat_rules.yaml] --> AN
  AN --> API[FastAPI]
  API --> WEB[React dashboard]
```

### Risks
- **GRID field names or event types differ from what is assumed.** Mitigation: the first ingest step checks the starter repo's `AGENTS.md` and supplement `README.md`, and all field access goes through `normalize.py`.
- **Sparse position data for Operator setups.** Mitigation: fall back to the positions of the holder's kills or deaths, and show a lower confidence label when that happens.
- **Small sample sizes.** Mitigation: tendencies need a minimum round count, and every card has a confidence badge.
- **Coordinate conversion errors.** Mitigation: unit tests with known callout points, plus a debug overlay toggle.

# Testing

### Validation Approach
- `pytest` covers ingest, spatial conversion and analytics, using a small fixture series made from a real starter file.
- API contract tests use FastAPI `TestClient`.
- The frontend is checked with `npm run build` (type-check) and a smoke check against the running API.

### Key Scenarios
- Ingest one starter series. Expected: the round count matches the round-end events, and every `player-used-ability` row with `in_grid` supplement data has a position and a callout.
- Utility heatmap for a known team and map. Expected: the bin counts add up to the filtered cast count, and tendency percentages equal rounds-with-cast divided by total rounds.
- Operator profile. Expected: the buy rate, the holder shares (adding up to 100%) and the timing buckets are consistent with the raw holdings table.
- Anti-strat. Expected: a fabricated tendency at 60%/12 rounds triggers the matching rule, and one at 30% does not.
- Self-scout returns Cloud9 data with a predictability value between 0 and 1.

### Edge Cases
- Filters that match no data return empty bins and a "no data" evidence entry, not an error.
- Rounds or series with missing supplement rows are excluded from placement statistics and counted in the evidence.
- Overtime rounds and side swaps are labelled with the correct side.
- An unknown map or ability name falls back to an `other` category.

### Test Changes
New test files: `tests/test_reader.py`, `test_normalize.py`, `test_spatial.py`, `test_utility.py`, `test_operator.py`, `test_antistrat.py`, `test_api.py`.

# Delivery Steps

### ✓ Step 1: Scaffold project and build the GRID ingest pipeline
Running `python main.py ingest --raw data/raw` turns the local starter files into normalised Parquet tables.
- Add `pyproject.toml` with the dependencies, the `valscout/` package and `config.py`, and replace the sample `main.py` with a CLI that has `ingest` and `serve` commands.
- Write `ingest/reader.py`: a streaming zstd JSONL reader for the events and supplement files.
- Write `ingest/normalize.py`:
  - rebuild rounds, sides and round time
  - extract ability casts, joined to the supplement on `grid_event_id`
  - extract kills, purchases and weapon holdings
  - fill in names from `meta/*.csv`
  - check field names against the starter repo's `AGENTS.md` and supplement README
- Write `ingest/pipeline.py`: writes the Parquet tables and an idempotent per-series manifest.
- Add a fixture series and the `test_reader.py` / `test_normalize.py` tests.

### ✓ Step 2: Add spatial layer and utility placement analytics with API
`POST /api/utility/heatmap` returns filtered heatmap bins and ranked tendencies, each with evidence.
- Add `static/maps.json` (coordinate conversion factors and callouts, with site anchors and chokes) and `static/abilities.yaml` (ability-to-category taxonomy, placeables first).
- Write `spatial/maps.py` and `spatial/callouts.py`, and set `callout` and `category` during ingest.
- Write `analytics/filters.py` (ScoutFilter to SQL), `evidence.py` (sample sizes and confidence) and `utility.py` (hex bins, tendencies per callout and ability, optional estimated landing point).
- Add the FastAPI app with CORS, `routers/meta.py` (filter options) and `routers/utility.py`.
- Add the `test_spatial.py`, `test_utility.py` and API contract tests.

### ✓ Step 3: Implement Operator/Odin profiler analytics and API
`POST /api/operator/profile` returns buy rate, holders, setup heatmap, aggression, timing buckets and possession changes.
- Write `analytics/operator.py`:
  - possession per round
  - holder share by player and agent
  - defensive setup positions, with a kill/death fallback
  - aggressive or passive label based on distance to the site anchor
  - 0–20s, 20–40s and 40s+ timing buckets
  - how possession moves between players and agents across rounds and matches
- Generate tendency text such as "80% 0–20s at A Long", with evidence attached.
- Add `routers/operator.py` and the `test_operator.py` tests.

### ✓ Step 4: Build the React coach dashboard for utility and operator views
Coaches can filter and explore utility and Operator tendencies on interactive minimaps in the browser.
- Scaffold `web/` with Vite, React, TypeScript and TanStack Query, and add the minimap images in `public/minimaps/`.
- Build the `FilterBar` component, with filter state kept in the URL query string and options loaded from `/api/meta/options`.
- Build `MapCanvas` (SVG hex-bin heatmap, callout labels, hover tooltips with `n/N` counts), `EvidenceBadge` and `TendencyList`.
- Build `UtilityPage` and `OperatorPage`: holder share chart, timing bars, possession timeline and setup heatmap.
- Check with `npm run build` and a smoke run against the API.

### ✓ Step 5: Add anti-strat suggestions and Cloud9 self-scouting
Strong tendencies show suggested counters for Cloud9, and a self-scout view shows Cloud9's own predictable habits.
- Add `static/antistrat_rules.yaml` with rules for trap and placeable hotspots, smoke patterns and early aggressive Operator angles (e.g. clear utility first, flash or drone before peeking, delay the push past 20s).
- Write `analytics/antistrat.py` to evaluate the rules against tendencies (≥40% and ≥8 rounds) and `routers/antistrat.py`.
- Write `analytics/selfscout.py` (team fixed to Cloud9, predictability score from entropy over callouts) and `routers/selfscout.py`.
- Add `AntiStratPanel` to the utility and operator pages, and a `SelfScoutPage` with "our tendencies" wording.
- Add the `test_antistrat.py` and self-scout tests.