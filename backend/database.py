"""
CityPulse SQLite Database Manager
Provides persistent ACID-compliant storage for incidents, dispatches, and system telemetry.
"""

import sqlite3
import os
from datetime import datetime
from typing import List, Dict, Any

DB_PATH = "data/citypulse.db"

def get_connection():
    """Returns a SQLite connection with dictionary row access."""
    os.makedirs("data", exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    """Initializes tables for incidents and dispatches if they don't exist."""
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
    try:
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
    except Exception as e:
        print(f"[!] SQLite save_incident error: {e}")

def save_dispatch(disp: Dict[str, Any]):
    """Records a new emergency vehicle dispatch."""
    try:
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
    except Exception as e:
        print(f"[!] SQLite save_dispatch error: {e}")

def get_recent_incidents(limit: int = 50) -> List[Dict[str, Any]]:
    """Retrieves recent incidents from database."""
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM incidents ORDER BY created_at DESC LIMIT ?", (limit,))
        rows = [dict(row) for row in cursor.fetchall()]
        conn.close()
        return rows
    except Exception as e:
        print(f"[!] SQLite get_recent_incidents error: {e}")
        return []

def get_dispatch_history(limit: int = 50) -> List[Dict[str, Any]]:
    """Retrieves recent dispatches from database."""
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM dispatches ORDER BY dispatched_at DESC LIMIT ?", (limit,))
        rows = [dict(row) for row in cursor.fetchall()]
        conn.close()
        return rows
    except Exception as e:
        print(f"[!] SQLite get_dispatch_history error: {e}")
        return []
