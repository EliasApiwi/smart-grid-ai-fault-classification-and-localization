// Transmission Control Center HMI: simulated feed. Data comes from the Python AI engine in production;
// here a deterministic scenario drives the display. URL: ?fault=AG&km=64.2&auto=1 triggers it on load.
type Pole = "A" | "B" | "C";
type PoleState = "CLOSED" | "OPEN" | "RECLOSING";

interface FaultEvent {
  type: string;
  km: number;
  confidence: number;
  tripMs: number;
  wavelet: number[];
}

const state = {
  poles: { A: "CLOSED", B: "CLOSED", C: "CLOSED" } as Record<Pole, PoleState>,
  fault: null as FaultEvent | null,
  arState: "AR READY",
  log: [] as string[],
};

const $ = (id: string): HTMLElement => document.getElementById(id) as HTMLElement;
const SVGNS = "http://www.w3.org/2000/svg";

function el(tag: string, attrs: Record<string, string | number>, text?: string): SVGElement {
  const e = document.createElementNS(SVGNS, tag);
  for (const k of Object.keys(attrs)) e.setAttribute(k, String(attrs[k]));
  if (text !== undefined) e.textContent = text;
  return e;
}

function drawCorridor(): void {
  const svg = $("corridor");
  svg.innerHTML = "";
  const x0 = 60, x1 = 940, y = 110;
  svg.appendChild(el("rect", { x: 0, y: 0, width: 1000, height: 220, fill: "#0c1722" }));
  for (let k = 0; k <= 100; k += 10) {
    const x = x0 + (x1 - x0) * k / 100;
    svg.appendChild(el("line", { x1: x, y1: 60, x2: x, y2: 160, stroke: "#1d3347", "stroke-width": 1 }));
    svg.appendChild(el("text", { x, y: 180, fill: "#6f8ea8", "font-size": 13, "text-anchor": "middle" }, k + " km"));
  }
  svg.appendChild(el("line", { x1: x0, y1: y, x2: x1, y2: y, stroke: state.fault ? "#ff8a5c" : "#4fd1ff", "stroke-width": 5 }));
  svg.appendChild(el("rect", { x: x0 - 22, y: y - 40, width: 14, height: 80, fill: "#4fd1ff" }));
  svg.appendChild(el("rect", { x: x1 + 8, y: y - 40, width: 14, height: 80, fill: "#4fd1ff" }));
  svg.appendChild(el("text", { x: x0 - 15, y: 40, fill: "#cfe8f7", "font-size": 14, "text-anchor": "middle" }, "BUS A"));
  svg.appendChild(el("text", { x: x1 + 15, y: 40, fill: "#cfe8f7", "font-size": 14, "text-anchor": "middle" }, "BUS B"));
  if (state.fault) {
    const x = x0 + (x1 - x0) * state.fault.km / 100;
    svg.appendChild(el("circle", { cx: x, cy: y, r: 22, fill: "none", stroke: "#ff3b4e", "stroke-width": 3 }));
    svg.appendChild(el("path", { d: `M ${x} ${y - 24} l -14 -40 h 28 z`, fill: "#ff3b4e" }));
    svg.appendChild(el("text", { x, y: 30, fill: "#ff6b78", "font-size": 22, "font-weight": "bold", "text-anchor": "middle" },
      "FAULT " + state.fault.km.toFixed(1) + " km"));
  }
}

function drawPoles(): void {
  $("poles").innerHTML = (["A", "B", "C"] as Pole[]).map(p => {
    const s = state.poles[p];
    const cls = s === "CLOSED" ? "closed" : s === "OPEN" ? "open" : "reclosing";
    return `<div class="pole ${cls}"><b>${p}</b><span>${s}</span></div>`;
  }).join("");
  $("ar-state").textContent = state.arState;
}

function drawBars(): void {
  const labels = ["D1 5-10k", "D2 2.5-5k", "D3 1.25-2.5k", "D4 0.6-1.25k"];
  const v = state.fault ? state.fault.wavelet : [0.03, 0.02, 0.02, 0.02];
  $("bars").innerHTML = v.map((x, i) =>
    `<div class="bar-row"><label>${labels[i]}</label><div class="bar"><i style="width:${Math.round(x * 100)}%"></i></div><em>${(x * 100).toFixed(0)}%</em></div>`
  ).join("");
}

function drawDiag(): void {
  const f = state.fault;
  $("diag").innerHTML = f
    ? `<div class="kv"><span>Class</span><b>${f.type === "AG" ? "Phase A-to-Ground (AG)" : f.type}</b></div>
       <div class="kv"><span>Distance</span><b>${f.km.toFixed(1)} km from Bus A</b></div>
       <div class="kv"><span>AI confidence</span><b>${(f.confidence * 100).toFixed(1)} %</b></div>
       <div class="kv"><span>Trip time</span><b>${f.tripMs.toFixed(1)} ms</b></div>
       <div class="conf"><i style="width:${f.confidence * 100}%"></i></div>`
    : `<div class="kv"><span>Class</span><b>Healthy</b></div><div class="kv"><span>Distance</span><b>--</b></div>`;
  const s = $("status");
  s.textContent = f ? "FAULT DETECTED" : "SYSTEM NORMAL";
  s.className = "pill " + (f ? "alarm" : "ok");
}

function drawLog(): void {
  $("log").innerHTML = state.log.slice(-7).map(l => `<li>${l}</li>`).join("");
}

function log(msg: string): void {
  const t = new Date().toISOString().substring(11, 23);
  state.log.push(`<code>${t}</code> ${msg}`);
}

function render(): void { drawCorridor(); drawPoles(); drawBars(); drawDiag(); drawLog(); }

function triggerFault(type: string, km: number): void {
  state.fault = { type, km, confidence: 0.992, tripMs: 6.4, wavelet: [0.94, 0.71, 0.38, 0.17] };
  log(`DFR trigger: db4 D1 transient on Ia (inception)`);
  log(`IED ANSI 21 Zone 1 trip, 6.4 ms`);
  state.poles.A = "OPEN";
  state.arState = "ANSI 79 SINGLE-POLE DEAD TIME 0.8 s | ANSI 25 SYNC-CHECK OK";
  log(`Pole A open, AR in progress`);
  log(`AI locator: ${type} at ${km.toFixed(1)} km (conf 99.2%)`);
  render();
  window.setTimeout(() => {
    if (!state.fault) return;
    state.poles.A = "RECLOSING"; state.arState = "ANSI 79 RECLOSING POLE A"; log("Reclose command pole A"); render();
  }, 4000);
  window.setTimeout(() => {
    if (!state.fault) return;
    state.poles.A = "CLOSED"; state.arState = "AR RECLAIM 10 s"; log("Pole A closed (reclose successful)"); render();
  }, 5500);
}

function reset(): void {
  state.fault = null; state.poles = { A: "CLOSED", B: "CLOSED", C: "CLOSED" }; state.arState = "AR READY";
  log("Reset"); render();
}

function tick(): void { $("clock").textContent = new Date().toISOString().substring(11, 19) + " UTC"; }

window.addEventListener("DOMContentLoaded", () => {
  $("btn-fault").addEventListener("click", () => triggerFault("AG", 64.2));
  $("btn-reset").addEventListener("click", reset);
  log("HMI online, feed: simulated");
  render(); tick(); window.setInterval(tick, 1000);
  const q = new URLSearchParams(window.location.search);
  if (q.get("auto") === "1") triggerFault(q.get("fault") || "AG", parseFloat(q.get("km") || "64.2"));
});
