let selectedFault = "none";
let faultActive = false;

let simRunning = true;
let simSpeed = 1;

let currentState = null;

async function fetchState() {
    try {
        const res = await fetch("/api/state");
        currentState = await res.json();
        updateLiveUI(currentState);
    } catch (err) {
        console.error("fetchState failed:", err);
    }
}

async function fetchSummary() {
    try {
        const res = await fetch("/api/analytics/summary");
        const data = await res.json();
        updateSummaryUI(data);
    } catch (err) {
        console.error("fetchSummary failed:", err);
    }
}

async function fetchTelemetryHistory() {
    try {
        const res = await fetch("/api/history/telemetry?limit=120");
        const data = await res.json();

        drawTrendChart("chart_load", data, "load_pct", 100, "%");
        drawTrendChart("chart_soc", data, "battery_soc", 100, "%");
        drawTrendChart("chart_temp", data, "ups_temperature", null, "degC");
    } catch (err) {
        console.error("fetchTelemetryHistory failed:", err);
    }
}

async function fetchHistorianEvents() {
    try {
        const res = await fetch("/api/history/events?limit=50");
        const data = await res.json();
        renderHistorianEvents(data);
    } catch (err) {
        console.error("fetchHistorianEvents failed:", err);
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
        console.error("sendControl failed:", err);
    }
}

function setLoad(v) {
    document.getElementById("load_slider_value").innerText = `${v}%`;
    sendControl({ load_pct: parseFloat(v) });
}

function setSpeed(s) {
    sendControl({ sim_speed: s });
}

function togglePause() {
    simRunning = !simRunning;
    sendControl({ running: simRunning });
    document.getElementById("btn-pause").innerText = simRunning ? "Pause" : "Run";
}

function selectFault(f) {
    selectedFault = f;
    // Update UI button states
    const buttons = document.querySelectorAll('.faults .btn:not(.danger)');
    buttons.forEach(btn => {
        if (btn.innerText.toLowerCase().includes(f.replace('_', ' ')) || (f === 'none' && btn.innerText === 'Normal')) {
            btn.classList.add('active');
        } else {
            btn.classList.remove('active');
        }
    });
}

function toggleFault() {
    faultActive = !faultActive;
    sendControl({
        fault_type: selectedFault,
        fault_active: faultActive
    });
    
    const toggleBtn = document.querySelector('.btn.danger');
    if (faultActive) {
        toggleBtn.innerText = "Clear Fault";
        toggleBtn.style.background = "var(--danger)";
        toggleBtn.style.color = "white";
    } else {
        toggleBtn.innerText = "Inject Fault";
        toggleBtn.style.background = "";
        toggleBtn.style.color = "";
    }
}

function updateLiveUI(s) {
    if (!s) return;

    document.getElementById("mode_text").innerText = s.mode ?? "UNKNOWN";
    document.getElementById("input_kw").innerText = `${(s.input?.total_kw ?? 0).toFixed(1)} kW`;
    document.getElementById("output_kw").innerText = `${(s.output?.total_kw ?? 0).toFixed(1)} kW`;
    document.getElementById("load_pct").innerText = `${(s.load_pct ?? 0).toFixed(0)}%`;
    document.getElementById("battery_soc").innerText = `${(s.battery?.soc ?? 0).toFixed(0)}%`;
    document.getElementById("ups_temp").innerText = `${(s.temperature ?? 0).toFixed(1)} degC`;
    
    const slider = document.getElementById("load_slider");
    if (document.activeElement !== slider) {
        slider.value = s.load_pct ?? 0;
        document.getElementById("load_slider_value").innerText = `${(s.load_pct ?? 0).toFixed(0)}%`;
    }

    // Sync fault active state from server
    if (s.fault) {
        if (s.fault.active !== faultActive) {
            faultActive = s.fault.active;
            const toggleBtn = document.querySelector('.btn.danger');
            toggleBtn.innerText = faultActive ? "Clear Fault" : "Inject Fault";
            toggleBtn.style.background = faultActive ? "var(--danger)" : "";
            toggleBtn.style.color = faultActive ? "white" : "";
        }
        if (s.fault.type !== selectedFault) {
            selectFault(s.fault.type);
        }
    }
    
    renderLiveEvents(s.events || []);
}

function updateSummaryUI(data) {
    document.getElementById("kpi_rows").innerText = data.telemetry_rows ?? 0;
    document.getElementById("kpi_events").innerText = data.event_rows ?? 0;
    document.getElementById("kpi_avg_load").innerText = `${(data.avg_load_pct ?? 0).toFixed(1)}%`;
    document.getElementById("kpi_min_soc").innerText = `${(data.min_battery_soc_pct ?? 0).toFixed(1)}%`;
    document.getElementById("kpi_max_temp").innerText = `${(data.max_ups_temperature_c ?? 0).toFixed(1)} degC`;
    document.getElementById("kpi_avg_eff").innerText = `${(data.avg_efficiency_pct ?? 0).toFixed(1)}%`;
}

function renderLiveEvents(events) {
    const el = document.getElementById("event_log");

    if (!events.length) {
        el.innerHTML = "No Events";
        return;
    }

    el.innerHTML = events.slice().reverse().map(e => {
        const level = e.level || "INFO";
        return `
          <div class="event-row">
            <span class="event-time">${e.time ?? 
            "--:--:--"}</span>
            <span class="event-level 
            level-${level}">[${level}]</span>
            <span>${e.msg ?? ""}</span>
          </div>
        `;
    }).join("");
}

function renderHistorianEvents(events) {
    const el = document.getElementById("historian_event_log");

    if (!events.length) {
        el.innerHTML = "No logged events";
        return;
    }

    el.innerHTML = events.slice().reverse().map(e => {
        const level = e.level || "INFO";
        const t = e.event_time || e.logged_at || "--";
        return `
          <div class="event-row">
            <span class="event-time">${t}</span>
            <span class="event-level 
            level-${level}">[${level}]</span>
            <span>${e.message ?? ""}</span>
          </div>
        `;
    }).join("");
}

function drawTrendChart(canvasId, rows, field, fixedMax = null, unit = "") {
    const canvas = document.getElementById(canvasId);
    if (!canvas) return;

    const rect = canvas.getBoundingClientRect();
    canvas.width = rect.width * 2;
    canvas.height = rect.height * 2;

    const ctx = canvas.getContext("2d");
    const w = canvas.width;
    const h = canvas.height;

    ctx.clearRect(0, 0, w, h);

    ctx.fillStyle = "#0f172a";
    ctx.fillRect(0, 0, w, h);

    if (!rows || rows.length < 2) {
        ctx.fillStyle = "#94a3b8";
        ctx.font = "24px monospace";
        ctx.fillText("Not enough data", 40, h / 2);
        return;
    }

    const values = rows.map(r => Number(r[field] ?? 0));
    const minVal = Math.min(...values);
    const maxVal = fixedMax !== null ? fixedMax : Math.max(...values, minVal + 1);

    const leftPad = 70;
    const rightPad = 20;
    const topPad = 20;
    const bottomPad = 40;
    const plotW = w - leftPad - rightPad;
    const plotH = h - topPad - bottomPad;

    ctx.strokeStyle = "#334155";
    ctx.lineWidth = 1;

    for (let i = 0; i <= 4; i++) {
        const y = topPad + (plotH / 4) * i;
        ctx.beginPath();
        ctx.moveTo(leftPad, y);
        ctx.lineTo(leftPad + plotW, y);
        ctx.stroke();
    }

    ctx.strokeStyle = "#60a5fa";
    ctx.lineWidth = 4;
    ctx.beginPath();

    values.forEach((v, i) => {
        const x = leftPad + (i / (values.length - 1)) * plotW;
        const yNorm = (v - minVal) / ((maxVal - minVal) || 1);
        const y = topPad + plotH - yNorm * plotH;
        
        if (i === 0) {
            ctx.moveTo(x, y);
        } else {
            ctx.lineTo(x, y);
        }
    });

    ctx.stroke();

    ctx.fillStyle = "#94a3b8";
    ctx.font = "20px monospace";
    ctx.fillText(`${maxVal.toFixed(1)} ${unit}`, 10, topPad + 8);
    ctx.fillText(`${minVal.toFixed(1)} ${unit}`, 10, topPad + plotH);

    const latest = values[values.length - 1];
    ctx.fillStyle = "#e5e7eb";
    ctx.font = "22px monospace";
    ctx.fillText(`Latest: ${latest.toFixed(1)} ${unit}`, leftPad, h - 10);
    
}

function refreshHistorian() {
    fetchSummary();
    fetchTelemetryHistory();
    fetchHistorianEvents();
}

setInterval(fetchState, 500);
setInterval(refreshHistorian, 3000);

fetchState();
refreshHistorian();
