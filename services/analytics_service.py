from storage.database import get_connection

def get_summary_metrics():
    with get_connection() as conn:
        cur = conn.cursor()

        telemetry_count = cur.execute(
            "SELECT COUNT(*) AS count FROM telemetry"
        ).fetchone()["count"]

        event_count = cur.execute(
            "SELECT COUNT(*) AS count FROM events"
        ).fetchone()["count"]

        avg_load = cur.execute(
            "SELECT AVG(load_pct) AS value FROM telemetry"
        ).fetchone()["value"]

        max_temp = cur.execute(
            "SELECT MAX(ups_temperature) AS value FROM telemetry"
        ).fetchone()["value"]

        min_soc = cur.execute(
            "SELECT MIN(battery_soc) AS value FROM telemetry"
        ).fetchone()["value"]

        avg_eff = cur.execute(
            "SELECT AVG(efficiency) AS value FROM telemetry"
        ).fetchone()["value"]

        return {
            "telemetry_rows": telemetry_count or 0,
            "event_rows": event_count or 0,
            "avg_load_pct": round(avg_load, 2) if avg_load is not None else 0,
            "max_ups_temperature_c": round(max_temp, 2) if max_temp is not None else 0,
            "min_battery_soc_pct": round(min_soc, 2) if min_soc is not None else 0,
            "avg_efficiency_pct": round(avg_eff, 2) if avg_eff is not None else 0,
        }
    
def get_mode_distribution():
    with get_connection() as conn:
        rows = conn.execute("""
            SELECT mode, COUNT(*) AS count
            FROM telemetry
            GROUP BY mode
            ORDER BY count DESC
        """).fetchall()

        return [dict(row) for row in rows]
    
def get_event_counts():
    with get_connection() as conn:
        rows = conn.execute("""
             SELECT level, COUNT(*) AS count
             FROM events
             GROUP BY level
             ORDER BY count DESC
        """).fetchall()

        return [dict(row) for row in rows]