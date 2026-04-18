import threading 
import time
from datetime import datetime, timezone

from storage.database import insert_telemetry, insert_event

class TelemetryLogger:
    def __init__(self, simulator, interval_seconds: float = 1.0):
        self.simulator =  simulator
        self.interval_seconds = interval_seconds
        self.running = False
        self.thread = None 
        self.seen_events = set()

    def _build_state_snapshot(self):
        state = self.simulator.get_state_dict()
        state["logged_at"] = datetime.now(timezone.utc).isoformat()
        return state
    
    def _log_new_events(self, state: dict):
        events = state.get("events", [])
        fault = state.get("fault", {})

        for event in events:
            # Add tick to signature to avoid collisions with same-time events
            signature = (
                event.get("time"),
                event.get("level"),
                event.get("msg"),
                state.get("tick")
            )

            if signature in self.seen_events:
                continue

            insert_event(
                event=event,
                logged_at=state["logged_at"],
                mode=state.get("mode"),
                fault_type=fault.get("type"),
            )
            self.seen_events.add(signature)

        # Cap seen_events to manage memory
        if len(self.seen_events) > 1000:
            # Convert to list and slice to keep the most recent entries
            current_signatures = list(self.seen_events)
            self.seen_events = set(current_signatures[-500:])

    def _run(self):
        while self.running:
            state = self._build_state_snapshot()
            insert_telemetry(state)
            self._log_new_events(state)
            time.sleep(self.interval_seconds)

    def start(self):
        if self.running:
            return 
        self.running = True 
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def stop(self):
        self.running = False

    