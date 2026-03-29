let selectedFault = "none";
let faultActive = false;

let simRunning = true;
let simSpeed = 1;

let currentState = null;

async function fetchState() {
    try {
        const res = await fetch("/api/state");
        currentState = await res.json();
        updateUI(currentState);
    } catch (err) {
        console.error("Failed to fetch state:", err);
    }
}

async function sendControl(data) {
    try {
        await fetch("/api/control", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify(data)
        });
    } catch (err) {
        console.error("Failed to send control:", err);
    }
}

function setLoad(v) {
    sendControl({ load_pct: parseFloat(v) });
}

function setSpeed(s) {
    simSpeed = s;
    sendControl({ sim_speed: s });
}

function togglePause() {
    simRunning = !simRunning;
    sendControl({ running: simRunning });
}

function selectFault(f) {
    selectedFault = f;
    console.log("Selected fault:", f);
}

function toggleFault() {
    faultActive = !faultActive;
    sendControl({
        fault_type: selectedFault,
        fault_active: faultActive
    });
}

function updateUI(s) {
    if (!s) return;

    const inputKwEl = document.getElementById("input_kw");
    const outputKwEl = document.getElementById("output_kw");
    const loadPctEl = document.getElementById("load_pct");
    const batterySocEl = document.getElementById("battery_soc");

    if (inputKwEl) inputKwEl.innerText = s.input.total_kw.toFixed(1);
    if (outputKwEl) outputKwEl.innerText = s.output.total_kw.toFixed(1);
    if (loadPctEl) loadPctEl.innerText = s.load_pct.toFixed(0) + "%";
    if (batterySocEl) batterySocEl.innerText = s.battery.soc.toFixed(0) + "%";

    renderEvents(s.events);
}

function renderEvents(events) {
    const el = document.getElementById("event_log");
    if (!el) return;

    if (!events || events.length === 0) {
        el.innerHTML = "No Events";
        return;
    }

    // Use backticks for template literals and reverse events to show newest at top
    el.innerHTML = events.slice().reverse().map(e => 
        `<div class="event ${e.level.toLowerCase()}">[${e.time}] [${e.level}] ${e.msg}</div>`
    ).join("");
}

setInterval(fetchState, 500);
fetchState();
