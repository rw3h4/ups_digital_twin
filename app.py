import threading
import time

from flask import Flask, jsonify, request, render_template

from ups_model import UPSSimulator 

app = Flask(__name__)

simulator = UPSSimulator()

def simulator_loop():
    while True:
        if simulator.running:
            simulator.step()

        time.sleep(simulator.tick_interval / simulator.sim_speed)

sim_thread = threading.Thread(target=simulator_loop, daemon=True)
sim_thread.start()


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


@app.route("/")
def dashboard():
    return render_template("index.html")


if __name__ == "__main__":
    print("=" * 60)
    print("UPS Digital Twin - 100KVA 3-Phase")
    print("East African Grid: 415V L-L / 240V L-N / 50Hz")
    print("Dashboard: https://localhost:5000")
    print("=" * 60)

    app.run(host="0.0.0.0", port=5000, debug=False)

    