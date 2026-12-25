# VAL Scout tasks

## Completed

- [x] Add Python project setup and local `ingest` and `serve` commands.
- [x] Stream GRID Zstandard JSONL feeds and join ability supplements by event ID.
- [x] Normalize rounds, sides, elapsed times, ability casts, kills, item events, and weapon observations into Parquet. Use metadata labels where available.
- [x] Track normalized outputs in a manifest and invalidate older partitions when normalization changes.
- [x] Add map coordinate transforms, callout lookup, and ability categories.
- [x] Add DuckDB queries and FastAPI health, metadata, and utility endpoints. Return heatmap bins, ranked tendencies, and round and match evidence.
- [x] Fix GRID weapon extraction and match attribution for kill events. Validate the importer against series `2748743`.
- [x] Add the initial Operator/Odin profile endpoint with observed round counts, holder shares, recorded purchases, kill positions, and timing buckets.
- [x] Verify the backend with reader, normalization, pipeline, spatial, analytics, and API tests.

## React dashboard

- [x] Scaffold `web/` with React, Material UI, TypeScript, Vite, and TanStack Query. Proxy local requests to FastAPI.
- [x] Build a shared filter bar with team, map, player, agent, composition, patch, side, and round-time controls where each endpoint supports them. Add ability and category filters to Utility and a weapon selector to Operator/Odin. Populate choices from `/api/meta/options` and keep selections in the URL.
- [x] Add local minimaps for all 13 supported maps and share the backend coordinate frame across both views.
- [x] Check minimap overlap against GRID pre-cast positions for 12 maps and show individual cast positions over correctly scaled heatmap cells.
- [ ] Check Summit when match data is available and investigate remaining misses on Corrode. Verify callout anchors independently before using them as overlay labels.
- [x] Add Top 5 and By area views linked to minimap callouts, with cast counts and median timing.
- [x] Build the Utility view with coordinate heatmap bins, ranked tendencies, and round evidence.
- [x] Add responsive callout overlays and a callout picker to both minimap views.
- [x] Show per-hex ability, agent and cast counts on click, tap or keyboard selection.
- [x] Add keyboard and touch details for Operator/Odin positions, including a picker for overlapping observations.
- [x] Build the Operator/Odin view with holder shares, timing bars, and observed kill positions. Label the source of each observation and explain incomplete purchase coverage.
- [x] Handle loading, errors, and empty results in both views. Verify keyboard access to filters and map details.
- [x] Verify the production build and smoke-test both views in Firefox with locally imported series `2748743`. Verify that a team can be loaded from the URL and stays selected when switching views.

## Finish the Operator/Odin profiler

- [x] Audit several indexed series for purchase, inventory, and transfer coverage. Report coverage and keep unobserved quantities unknown.
- [x] Identify direct defensive setup positions where the feed supports them. Label kill or death positions as fallback observations with their own provenance.
- [x] Define and test the site-anchor heuristic for aggressive and passive setups. Leave the classification unknown when the evidence is insufficient.
- [x] Add an evidence-backed setup heatmap and ranked location and timing tendencies.
- [x] Add a possession timeline across rounds and matches. Distinguish observed changes in holder from confirmed transfers and avoid inferring transfers across missing observations.

## Counters and self-scouting

- [x] Add evidence-backed gameplay counter suggestions for repeated utility and Operator tendencies. Test the planned thresholds of at least 40% and at least 8 observed rounds.
- [x] Add a Cloud9 self-scout view with callout repetition and predictability scoring, backed by the same sample counts.
- [x] Integrate counter suggestions and self-scouting into the React dashboard after the two primary views work end to end.

## Dataset coverage

- [x] Ingest the full local VALORANT index instead of single series, so the dashboard offers every team. Add parallel `--workers` normalization.
- [x] Assign callouts and sites after a series is fully read, so events are not labelled with another map's callouts.
- [x] Extract spike plant and defuse events with planter positions, and report plant rate, site split, plant heatmap, timing and ranked plant callouts.
- [x] Observe weapon possession from full-state inventories where the feed carries them, alongside the kill and death fallbacks.

- [x] Give each game of a series its own map, and drop positions that fall outside the minimap.

Remaining: re-ingest the dataset so the stored maps are rebuilt, verify Summit when match data is available, and keep auditing weapon coverage as more series are ingested.

The planned scope uses local GRID files. Live GRID API ingestion, exact ability landing reconstruction, chat, and account authentication are outside the current scope.
