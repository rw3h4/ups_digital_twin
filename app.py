import threading
import time

from flask import Flask, jsonify, request, render_template

from ups_model import UPSSimulator 
from storage.database import init_db, get_recent_telemetry, get_recent_events
from services.telemtry_logger import TelemetryLogger
from services.analytics_service import (
    get_summary_metrics,
    get_mode_distribution,
    get_event_counts
)

app = Flask(__name__)

simulator = UPSSimulator()

def simulator_loop():
    while True:
        start_time = time.time()
        if simulator.running:
            try:
                simulator.step()
            except Exception as e:
                print(f"Error in simulator step: {e}")
        
        # Calculate sleep time based on simulation speed and interval
        elapsed = time.time() - start_time
        sleep_time = (simulator.tick_interval / simulator.sim_speed) - elapsed
        if sleep_time > 0:
            time.sleep(sleep_time)
        else:
            # If the step took too long, yield to other threads briefly
            time.sleep(0.001)

sim_thread = threading.Thread(target=simulator_loop, daemon=True)
sim_thread.start()

init_db()
telemetry_logger = TelemetryLogger(simulator, interval_seconds=1.0)
telemetry_logger.start()


@app.route("/api/state")
def get_state():
    return jsonify(simulator.get_state_dict())


@app.route("/api/control", methods=["POST"])
def control():
    data = request.get_json() or {}

    if "load_pct" in data:
        simulator.set_load(float(data["load_pct"]))

    if "fault_type" in data:
        simulator.set_fault(
            data["fault_type"],
            data.get("fault_active", False)
        )

    if "mode" in data:
        simulator.set_mode(data["mode"])
    
    if "sim_speed" in data:
        simulator.set_sim_speed(int(data["sim_speed"]))
    
    if "running" in data:
        simulator.running = bool(data["running"])

    return jsonify({"ok": True})


@app.route("/api/history/telemetry")
def history_telemetry():
    limit = int(request.args.get("limit", 100))
    limit = max(1, min(limit, 5000))
    return jsonify(get_recent_telemetry(limit))


@app.route("/api/history/events")
def history_events():
    limit = int(request.args.get("limit", 100))
    limit = max(1, min(limit, 5000))
    return jsonify(get_recent_events(limit))


@app.route("/api/analytics/summary")
def analytics_summary():
    return jsonify(get_summary_metrics())


@app.route("/api/analytics/modes")
def analytics_modes():
    return jsonify(get_mode_distribution())


@app.route("/api/analytics/events")
def analytics_events():
    return jsonify(get_event_counts())


@app.route("/")
def dashboard():
    return render_template("index.html")


if __name__ == "__main__":
    print("=" * 60)
    print("UPS Digital Twin - 100KVA 3-Phase")
    print("East African Grid: 415V L-L / 240V L-N / 50Hz")
    print("Historian: SQLite Enabled")
    print("Dashboard: https://localhost:5000")
    print("=" * 60)

    app.run(host="0.0.0.0", port=5000, debug=False)

    