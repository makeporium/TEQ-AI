# Phase 7 - Road Networks and Dijkstra Routing

## The idea

A road map can be represented as a graph:

- an intersection is a **node**;
- a road segment is an **edge**;
- each edge has a **cost**, such as travel time.

Dijkstra’s algorithm finds the route with the smallest total cost.

## What exists now

`data/delhi_osm_graph.graphml` (`6,792` nodes, `16,650` edges) caches Central Delhi's drivable network. `backend/graph_router.py` safely resolves `MultiDiGraph` `AtlasView` parallel edges (`_best_edge_attrs`), evaluates speed-weighted travel times (`_parse_speed_kmh`), penalizes edges within `550 m` of active incidents (`incident_zones`), and computes `35×` bypass detours (`compute_diversion_corridor`). `select_best_ambulance()` compares actual Dijkstra route ETAs alongside LSTM corridor speed forecasts.

## Current limitation

Edge base speeds come from OpenStreetMap `maxspeed`/`highway` metadata combined with simulated corridor loop speeds rather than live municipal loop detectors.

## Do next

For every ambulance, calculate a real route to the incident. Select the smallest route ETA, not the nearest point on a map. Then test a slow/closed road and prove that the route changes.

Next: `09_PHASE_8_TIME_SERIES_TRAFFIC_FORECASTING.md`.
