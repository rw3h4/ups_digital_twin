import os
import sqlite3
from contextlib import contextmanager

DB_PATH = os.path.join("data", "ups_twin.db")

def ensure_data_dir():
    os.makedirs("data", exist_ok=True)

@contextmanager
def get_connection():
    ensure_data_dir()
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row 
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()

def init_db():
    with get_connection() as conn:
        cur = conn.cursor()

        cur.execute("""
                    CREATE TABLE IF NOT EXISTS telemetry (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        logged_at TEXT NOT NULL,
                        tick INTEGER,
                        mode TEXT,
                        load_pct REAL,
                        input_kw REAL,
                        output_kw REAL,
                        input_kva REAL,
                        output_kva REAL,
                        efficiency REAL,
                        input_frequency REAL,
                        output_frequency REAL,
                        battery_soc REAL,
                        battery_voltage REAL,
                        battery_current REAL,
                        battery_temperature REAL,
                        battery_energy_kwh REAL,
                        ups_temperature REAL,
                        runtime_minutes REAL,
                        fault_type TEXT,
                        fault_active INTEGER,
                        sim_speed INTEGER
                        )
                    """)
        
        cur.execute("""
                    CREATE TABLE IF NOT EXISTS events (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        logged_at TEXT NOT NULL,
                        event_time TEXT,
                        level TEXT,
                        message TEXT,
                        mode TEXT,
                        fault_type TEXT)
                    """)
        
        cur.execute("""
                    CREATE INDEX IF NOT EXISTS idx_telemetry_logged_at 
                    ON telemetry(logged_at)
                    """)
        
        cur.execute("""
        CREATE INDEX IF NOT EXISTS idx_events_logged_at
        ON events(logged_at)
                    """)
        
def insert_telemetry (state: dict):
    battery = state.get("battery", {})
    input_side = state.get("input", {})
    output_side = state.get("output", {})
    fault = state.get("fault", {})

    with get_connection() as conn:
        conn.execute("""
        INSERT INTO telemetry (
            logged_at,
            tick,
            mode,
            load_pct,
            input_kw,
            output_kw,
            input_kva,
            output_kva,
            efficiency,
            input_frequency,
            output_frequency,
            battery_soc,
            battery_voltage,
            battery_current,
            battery_temperature,
            battery_energy_kwh,
            ups_temperature,
            runtime_minutes,
            fault_type,
            fault_active,
            sim_speed
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 
                     ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
     state["logged_at"],
     state.get("tick"),
     state.get("mode"),
     state.get("load_pct"),
     input_side.get("total_kw"),
     output_side.get("total_kw"),
     input_side.get("total_kva"),
     output_side.get("total_kva"),
     state.get("efficiency"),
     input_side.get("frequency"),
     output_side.get("frequency"),
     battery.get("soc"),
     battery.get("voltage"),
     battery.get("current"),
     battery.get("temperature"),
     battery.get("energy_kwh"),
     state.get("temperature"),
     state.get("runtime_minutes"),
     fault.get("type"),
     1 if fault.get("active") else 0,
     state.get("sim_speed"),
    
    ))
        
def insert_event(event: dict, logged_at: str, mode: str = None, fault_type: str = None):
    with get_connection() as conn:
        conn.execute("""
        INSERT INTO events (
            logged_at,
            event_time,
            level,
            message,
            mode,
            fault_type
        )
        VALUES (?, ?, ?, ?, ?, ?)
        """, (
            logged_at,
            event.get("time"),
            event.get("level"),
            event.get("msg"),
            mode,
            fault_type,
        ))


def get_recent_telemetry(limit: int = 100):
    with get_connection() as conn:
        rows =  conn.execute("""
        SELECT *
        FROM telemetry
        ORDER BY id DESC
        LIMIT ?
        """, (limit,)).fetchall()

    return [dict(row) for row in reversed(rows)]

def get_recent_events(limit: int = 100):
    with get_connection() as conn:
        rows = conn.execute("""
        SELECT * 
        FROM events
        ORDER BY id DESC
        LIMIT ?                    
        """, (limit,)).fetchall()

    return [dict(row) for row in reversed(rows)]
        

