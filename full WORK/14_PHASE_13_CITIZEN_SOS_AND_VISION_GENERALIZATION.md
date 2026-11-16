# Phase 13 - Citizen SOS and Checking Video Generalisation

## Citizen SOS

A citizen SOS is typed text such as “two cars crashed near AIIMS; smoke and trapped passengers.” The project sends this text to FastAPI, runs a TF-IDF + Logistic Regression classifier, creates a local incident, stores it, and can request a route.

This is a working local demonstration. It is not a connection to 112, police, hospitals, or an ambulance service.

## Vision generalisation

A model is useful only if it works on new videos, not only the clip it saw during development. Test different daylight, camera angle, traffic density, rain, and road types.

## Current limitations

- SOS location comes from a selected landmark, not automatic address extraction.
- Severity rules include hand-written critical words.
- The current YOLO collision heuristic has not been evaluated on a labelled held-out set.
- There is no real audio model.

## Do next

Create a small labelled evaluation sheet for unseen accident and normal videos. Record every false alarm and missed event. Keep user text clearly marked as a manual demo input.

Next: `15_PHASE_14_IEEE_FINAL_PROJECT_RESEARCH_PAPER.md`.
