# VAL Scout

VAL Scout turns local GRID VALORANT match data into scouting reports for coaches. The local Python API powers a React and Material UI dashboard.

## What works today

- Stream compressed match feeds and ability supplements from a local GRID starter checkout. Ingest selected series or the full VALORANT index into per-series Parquet tables, with a manifest that skips unchanged inputs.
- Rebuild round context and join ability casts to the supplement by GRID event ID. Resolve player, team, and agent labels where metadata is available. Extract kills, item events, and observed Operator and Odin use.
- Query the local data through DuckDB and FastAPI. Utility reporting provides heatmap bins, ranked callout tendencies, round counts, match counts, and confidence based on sample size.
- Profile Operator or Odin observations by round, including holder shares, mapped kill positions, timing buckets, and recorded purchases. Label each defensive setup aggressive or passive against the site choke, rank setup locations and timings, and follow possession across rounds without claiming unobserved transfers.
- Report spike tendencies per team: plant rate, the site split, a plant-location heatmap, plant timing buckets and ranked plant callouts, all with the same round and match evidence.
- Suggest counters for every tendency that reaches 40% of rounds and 8 observed rounds, using editable rules in `valscout/static/antistrat_rules.yaml`.
- Self-scout our own matches, scoring how repeatable each player and ability pairing is across callouts.
- Verify the ingestion path with synthetic fixtures and the local GRID feed. Series `2748743` yielded 22 Operator kills after the importer began reading GRID's `weaponKills` deltas.

Weapon kill positions are coordinates at the kill timestamp. Purchase counts cover explicit feed events, and observed possession is a lower bound. Utility maps use cast positions by default, with optional estimated landing points for supported placeables. Each game takes the map recorded for its own id, because a single event carries the state of the whole series and lists every game with its own map. Positions that fall outside the minimap are dropped rather than drawn beside it.

## Run locally

Use Python 3.11 or newer. Keep the licensed `stl-hackathon-2026-grid-starter` checkout next to this repository. Keep raw and derived data local and out of Git.

From the VAL Scout repository root, on macOS or Linux:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'

python main.py ingest --raw ../stl-hackathon-2026-grid-starter --series 2748743
python main.py ingest --raw ../stl-hackathon-2026-grid-starter --workers 14
python main.py audit
python main.py serve --reload
```

`python main.py audit` reports, per ingested series, how often each profiled weapon was observed and through which source, so quantities the feed never records stay at zero instead of being inferred.

Omitting `--series` ingests the whole VALORANT index, which is 857 series in the current starter checkout. One series takes about 30 seconds, so use `--workers` to normalize several in parallel; 14 workers bring the full index down to roughly an hour. The dashboard only offers the teams of the series that were ingested, so import the full index to scout every team.

The CLI writes to `data/processed/` by default. Set `STL_DATA_DIR` to supply a different raw data root and `VALSCOUT_DATA_DIR` to use a different processed data directory. If ingesting with `--output`, point `VALSCOUT_DATA_DIR` at the same directory when serving. Choose other series IDs from the dataset's `val/series.csv`.

Open [interactive API docs](http://127.0.0.1:8000/docs) after the server starts.

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | `/api/health` | Check server status |
| GET | `/api/meta/options` | Populate filter choices and find team IDs |
| POST | `/api/utility/heatmap` | Query utility bins and tendencies |
| POST | `/api/operator/profile` | Query Operator or Odin observations |
| POST | `/api/plants/profile` | Query spike plant sites, locations and timing |
| POST | `/api/antistrat` | Suggest counters for repeated tendencies |
| POST | `/api/selfscout` | Review our own tendencies and predictability |

For example, query the imported series for team `3412`:

```sh
curl -fsS http://127.0.0.1:8000/api/operator/profile \
  -H 'Content-Type: application/json' \
  -d '{"team":"3412","weapon":"Operator"}'
```

## Run the dashboard

With FastAPI running on port 8000, open a second terminal from the repository root:

```sh
cd web
npm ci
npm run dev
```

Open [VAL Scout](http://127.0.0.1:5173). Select a team and switch between Utility, Operator / Odin and Self-scout. Utility and Operator / Odin also list suggested counters for every tendency that clears the evidence thresholds, and Self-scout phrases the same findings as our own habits with a repeatability score. The dashboard saves the selected view and filters in the URL. Both views use local minimaps from the [Valorant-API map catalog](https://valorant-api.com/v1/maps) (the `displayIcon` PNGs in `web/public/maps`). The plots use backend normalized coordinates directly, with the origin at the top left. Unknown maps use a grid. Enable **Show callouts** on either view to display nearby labels. Site names take priority when labels overlap. Choose a name in the callout picker to isolate its approximate catalog location. Select a utility hexagon with a click, tap, Enter or Space to see abilities and agents ranked by casts in that cell under the active filters. Use **Show cast positions** to see individual cast coordinates over the utility cells. Each hexagon represents an area, so its center can fall inside a wall even when the casts are in a corridor.

### Utility tendencies

**Top 5** ranks agent, ability and callout combinations by the percentage of matching rounds on that map, then by rounds observed. Select a pattern or choose a minimap callout to open **By area**. This view lists every matching pattern at that location, including repeat casts and the median elapsed time of casts with recorded timing. A round counts once per pattern regardless of repeat casts. The minimap keeps the full map heatmap for context.

### Keyboard and touch controls

Tap a marker or use Tab to focus it and Enter or Space to open details. Escape closes the popup and returns focus to the marker. For overlapping Operator or Odin positions, choose a round and location from **Position** and press **Details**. The popup includes the observation source, player, agent and seconds from round start when available.

### Minimap alignment

A local check sampled 60 GRID series and compared unique pre-cast player positions per game against nontransparent minimap pixels. On held-out games the original transforms placed 99.63% of 6,671 Pearl positions, 99.96% of 2,290 Breeze positions and all 4,299 Sunset positions on the floor plan. Across 12 sampled maps the lowest coverage was 97.57% on Corrode. Summit had no sample. This checks floor-plan overlap only. It cannot confirm exact positions or the accuracy of nearest-callout labels.

Use `npm run lint` to lint the frontend and `npm run build` to typecheck and generate `web/dist/`.

Run the backend tests with `python -m pytest -q`. See [TASKS.md](TASKS.md) for completed work, React dashboard priorities, and future scope.
