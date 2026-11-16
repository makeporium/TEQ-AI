# Phase 12 - Stream Joins and an Audit Trail

## What a stream join is

A join combines records that belong together. For CityPulse, a camera observation and weather reading can be joined if they are close in time and place.

## Example

```text
camera: 10:00:02, Ring Road, possible collision
weather: 09:59:50, nearby, light rain
result: one joined event with camera and weather information
```

## What an audit trail is

An audit trail records what happened and why. For each decision, save source event IDs, time, location, model version, confidence, route result, and who/what triggered it.

## What exists now

SQLite saves incidents and dispatches. `IncidentAuditModal` displays a dossier-style view. This is useful, but it does not yet store a complete source-to-decision chain from Kafka/Spark.

## Do next

Add an `event_id` to every message. When an incident is created, save the IDs of its inputs and the model/rule version that made the decision.

Next: `14_PHASE_13_CITIZEN_SOS_AND_VISION_GENERALIZATION.md`.
