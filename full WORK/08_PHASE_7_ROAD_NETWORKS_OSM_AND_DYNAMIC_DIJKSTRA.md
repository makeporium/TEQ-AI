# Phase 7 - Road Networks and Dijkstra Routing

## The idea

A road map can be represented as a graph:

- an intersection is a **node**;
- a road segment is an **edge**;
- each edge has a **cost**, such as travel time.

Dijkstra’s algorithm finds the route with the smallest total cost.

## What exists now

`data/delhi_osm_graph.graphml` is a cached Delhi road graph. `backend/graph_router.py` finds nearby nodes and calculates a NetworkX shortest path. A dispatch call puts the returned polyline on the React map.

## Current limitation

The selected ambulance is often chosen by straight-line distance. The routing call uses a default speed and does not receive the LSTM forecast. The green civilian diversion route is still drawn from fixed coordinates.

## Do next

For every ambulance, calculate a real route to the incident. Select the smallest route ETA, not the nearest point on a map. Then test a slow/closed road and prove that the route changes.

Next: `09_PHASE_8_TIME_SERIES_TRAFFIC_FORECASTING.md`.
