# Module 1 & 2: Interactive Dispatch UI + SQLite Database Persistence
> **Learning & Implementation Guide**  
> **Topic:** SQLite Database Architecture + Interactive Emergency Dispatch Flow in React & FastAPI

---

## TABLE OF CONTENTS
1. [Overview & Why These Modules Are Needed](#1-overview--why-these-modules-are-needed)
2. [Module 1: SQLite Incident & Dispatch Persistence](#2-module-1-sqlite-incident--dispatch-persistence)
   - [Why SQLite?](#why-sqlite)
   - [Database Schema Design](#database-schema-design)
   - [Database Manager (`backend/database.py`)](#database-manager-backenddatabasepy)
   - [Wiring SQLite into the Stream Engine & REST API](#wiring-sqlite-into-the-stream-engine--rest-api)
3. [Module 2: Interactive Map Dispatch UI](#3-module-2-interactive-map-dispatch-ui)
   - [The Problem with the Current UI](#the-problem-with-the-current-ui)
   - [Interactive Dispatch Architecture](#interactive-dispatch-architecture)
   - [Updating the Incident Response Panel & Map Handlers](#updating-the-incident-response-panel--map-handlers)
   - [Hospital Notification System ("AIIMS Green Corridor")](#hospital-notification-system-aiims-green-corridor)
4. [Step-by-Step Implementation Checklist](#4-step-by-step-implementation-checklist)

---

## 1. OVERVIEW & WHY THESE MODULES ARE NEEDED

Right now, CityPulse has a working ML inference engine, Dijkstra router, and live WebSocket telemetry. However, two major operational gaps remain:

1. **Ephemeral State (Memory Loss on Restart):** All incidents and dispatches live exclusively inside Python RAM lists (`self.incidents = []`). If you restart the server or reboot your PC, all historical incident data and dispatch logs are permanently lost.
2. **Hardcoded Dispatch Controls:** The UI currently has a button that always dispatches `AMB-03` to a fixed latitude/longitude. In a real smart city command center, a dispatcher needs to click **any** active incident on the map, review its ML severity, pick the best available ambulance, and trigger dynamic routing.

By completing these two modules:
- Every incident flagged by Random Forest + XGBoost is written to an ACID-compliant disk database (`data/citypulse.db`).
- The frontend gains a full command-and-control workflow: **Click Incident ➔ Select Ambulance ➔ Compute Dijkstra Route ➔ Notify AIIMS Trauma Centre**.

---

## 2. MODULE 1: SQLITE INCIDENT & DISPATCH PERSISTENCE

### Why SQLite?
- **Zero Server Setup:** Unlike PostgreSQL or MySQL, SQLite is an **embedded, serverless, single-file database**.
- **Python Standard Library:** Python has built-in support via the `sqlite3` module. No external services or Docker containers are required.
- **ACID Compliant:** Transactions are atomic and crash-resilient. If the power cuts out, your data remains intact.
- **Single File Storage:** The entire database lives in `data/citypulse.db`, making it easy to back up, inspect, or move.

### Database Schema Design

We need two primary relational tables:

```
┌──────────────────────────────────────────────┐
│                  INCIDENTS                   │
├──────────────────────────────────────────────┤
│ id (TEXT, PK)          : INC-0102            │
│ type (TEXT)            : Accident            │
│ severity_level (INT)   : 3                   │
│ severity_label (TEXT)  : Severe              │
│ lat (REAL)             : 28.5670             │
│ lng (REAL)             : 77.2340             │
│ road (TEXT)            : Ring Road South     │
│ description (TEXT)     : ML Flagged pileup   │
│ timestamp (TEXT)       : 09:45:12            │
│ status (TEXT)          : Active              │
│ rf_confidence (REAL)   : 88.5                │
│ predicted_speed (REAL) : 21.4                │
│ nlp_flag (INT)         : 1                   │
│ created_at (TIMESTAMP) : 2026-10-30 ...      │
└──────────────────────┬───────────────────────┘
                       │ 1
                       │
                       │ M
┌──────────────────────▼───────────────────────┐
│                  DISPATCHES                  │
├──────────────────────────────────────────────┤
│ dispatch_id (TEXT, PK) : DSP-001             │
│ ambulance_id (TEXT)    : AMB-01              │
│ incident_id (TEXT, FK) : INC-0102            │
│ dest_lat (REAL)        : 28.5670             │
│ dest_lng (REAL)        : 77.2340             │
│ eta_minutes (REAL)     : 4.8                 │
│ distance_meters (REAL) : 3200.0              │
│ status (TEXT)          : En Route            │
│ dispatched_at (TEXT)   : 09:45:30            │
└──────────────────────────────────────────────┘
```

---

### Database Manager (`backend/database.py`)

Here is the exact code that encapsulates SQLite connections and table operations:

```python
"""
CityPulse SQLite Database Manager
Provides persistent storage for incidents, dispatches, and system events.
"""

import sqlite3
import os
from datetime import datetime
from typing import List, Dict, Any

DB_PATH = "data/citypulse.db"

def get_connection():
    """Returns a SQLite connection with dict-like row access."""
    os.makedirs("data", exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    """Initializes tables if they do not exist."""
    conn = get_connection()
    cursor = conn.cursor()
    
    # 1. Incidents Table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS incidents (
            id TEXT PRIMARY KEY,
            type TEXT NOT NULL,
            severity_level INTEGER NOT NULL,
            severity_label TEXT NOT NULL,
            lat REAL NOT NULL,
            lng REAL NOT NULL,
            road TEXT NOT NULL,
            description TEXT,
            timestamp TEXT NOT NULL,
            status TEXT DEFAULT 'Active',
            rf_confidence REAL,
            predicted_speed REAL,
            nlp_flag INTEGER,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    # 2. Dispatches Table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS dispatches (
            dispatch_id TEXT PRIMARY KEY,
            ambulance_id TEXT NOT NULL,
            incident_id TEXT,
            dest_lat REAL NOT NULL,
            dest_lng REAL NOT NULL,
            eta_minutes REAL,
            distance_meters REAL,
            status TEXT DEFAULT 'Dispatched',
            dispatched_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (incident_id) REFERENCES incidents (id)
        )
    """)
    
    conn.commit()
    conn.close()
    print(f"[+] SQLite database initialized at {DB_PATH}")

def save_incident(inc: Dict[str, Any]):
    """Inserts or ignores an incident record."""
    conn = get_connection()
    cursor = conn.cursor()
    ml = inc.get('ml_metadata', {})
    cursor.execute("""
        INSERT OR IGNORE INTO incidents (
            id, type, severity_level, severity_label, lat, lng,
            road, description, timestamp, status, rf_confidence,
            predicted_speed, nlp_flag
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        inc['id'],
        inc.get('type', 'Accident'),
        inc.get('severity', 2),
        inc.get('severity_label', 'Moderate'),
        inc['lat'],
        inc['lng'],
        inc.get('road', 'Unknown Corridor'),
        inc.get('description', ''),
        inc.get('timestamp', datetime.now().strftime("%H:%M:%S")),
        inc.get('status', 'Active'),
        ml.get('rf_confidence', 0.0),
        ml.get('predicted_speed_15m', 0.0),
        1 if ml.get('nlp_emergency_flag') else 0
    ))
    conn.commit()
    conn.close()

def save_dispatch(disp: Dict[str, Any]):
    """Records a new emergency vehicle dispatch."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO dispatches (
            dispatch_id, ambulance_id, incident_id, dest_lat, dest_lng,
            eta_minutes, distance_meters, status
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        disp.get('dispatch_id', f"DSP-{int(datetime.now().timestamp())}"),
        disp['ambulance_id'],
        disp.get('incident_id'),
        disp['dest_lat'],
        disp['dest_lng'],
        disp.get('eta_minutes', 0.0),
        disp.get('distance_meters', 0.0),
        disp.get('status', 'Dispatched')
    ))
    conn.commit()
    conn.close()

def get_recent_incidents(limit: int = 50) -> List[Dict[str, Any]]:
    """Retrieves the latest incidents ordered by creation time."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM incidents ORDER BY created_at DESC LIMIT ?", (limit,))
    rows = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return rows

def get_dispatch_history(limit: int = 50) -> List[Dict[str, Any]]:
    """Retrieves recent dispatches."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM dispatches ORDER BY dispatched_at DESC LIMIT ?", (limit,))
    rows = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return rows
```

---

### Wiring SQLite into the Stream Engine & REST API

1. **In `backend/main.py`:**
   Call `init_db()` in the startup lifespan event.
2. **In `backend/kafka_consumer.py`:**
   - When a new incident is created: call `save_incident(new_inc)`.
   - When an ambulance is dispatched: call `save_dispatch(...)`.
3. **In `backend/routers/incidents.py`:**
   Add a new endpoint `GET /api/incidents/history` that queries `get_recent_incidents()` from SQLite.

---

## 3. MODULE 2: INTERACTIVE MAP DISPATCH UI

### The Problem with the Current UI
In [`src/components/IncidentResponsePanel.jsx`](src/components/IncidentResponsePanel.jsx), the button is hardcoded:
```jsx
// Current hardcoded dispatch
<button onClick={() => onDispatch('AMB-03')}>
  AMB-3 DISPATCHED
</button>
```
This means:
- The user cannot select which incident to respond to.
- The user cannot select which ambulance to send (`AMB-01` through `AMB-05`).
- The hospital alert is static.

---

### Interactive Dispatch Architecture

```
User clicks incident marker on Map 
              │
              ▼
   Sets `selectedIncident` in App state
              │
              ▼
IncidentResponsePanel displays:
  ├── Incident ID & Severity Badge (Severe / Critical)
  ├── Location (e.g. Ring Road South)
  ├── Ambulance Dropdown: [AMB-01 (Connaught Place), AMB-02 (Lodhi Rd), ...]
  ├── Calculated Distance from selected ambulance to incident
  └── "DISPATCH EMERGENCY RESPONSE" Button
              │
              ▼ Clicked
Calls apiService.dispatchAmbulance(selectedAmbulance, incident.id, incident.lat, incident.lng)
              │
              ▼
FastAPI computes dynamic Dijkstra route on Delhi OSM Graph (77 points)
              │
              ▼
Leaflet Map draws live yellow route polyline + Hospital Alert Toast pops up
```

---

### Component Integration Details

#### 1. In `src/App.jsx`:
Manage a new state variable `selectedIncident`:
```jsx
const [selectedIncident, setSelectedIncident] = useState(null);

const handleSelectIncident = (incident) => {
    setSelectedIncident(incident);
};

const handleDispatch = async (ambulanceId, incident) => {
    const res = await apiService.dispatchAmbulance({
        ambulance_id: ambulanceId,
        incident_id: incident.id,
        dest_lat: incident.lat,
        dest_lng: incident.lng
    });
    // Triggers Dijkstra polyline drawing & updates ambulance state
};
```

#### 2. In `src/components/CityOperationsMap.jsx`:
Add click event handlers on incident markers:
```jsx
<Marker 
    position={[inc.lat, inc.lng]}
    eventHandlers={{
        click: () => onSelectIncident(inc)
    }}
>
    <Popup>
        <strong>{inc.road}</strong><br/>
        Severity: {inc.severity_label}<br/>
        <button onClick={() => onSelectIncident(inc)}>Select for Dispatch</button>
    </Popup>
</Marker>
```

#### 3. In `src/components/IncidentResponsePanel.jsx`:
Render an interactive control panel:
- **Incident Summary Card:** Shows selected incident ID, road, and ML confidence.
- **Ambulance Selector:** Dropdown showing all 5 ambulances with their current road and status (`Patrolling` / `Dispatched`).
- **Dispatch Action:** Dispatches the chosen ambulance to the chosen incident coordinates.
- **Hospital Alert Banner:** Notifies **AIIMS Trauma Centre** with estimated time of arrival (ETA).

---

## 4. STEP-BY-STEP IMPLEMENTATION CHECKLIST

We can now execute this together in 4 clear steps:

- [ ] **Step 1:** Create `backend/database.py` with `init_db()`, `save_incident()`, and `save_dispatch()`.
- [ ] **Step 2:** Wire SQLite calls into `backend/main.py`, `backend/kafka_consumer.py`, and `backend/routers/incidents.py`.
- [ ] **Step 3:** Upgrade `src/components/IncidentResponsePanel.jsx` to support incident selection, ambulance dropdown, and AIIMS hospital alert.
- [ ] **Step 4:** Connect marker selection in `src/components/CityOperationsMap.jsx` and `src/App.jsx`, then test end-to-end!
