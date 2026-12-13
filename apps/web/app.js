// Reads data/forecast/latest.json (contract state-forecast/v1) and draws the state view.
const fmt = (x, d = 0) => (x == null ? "–" : Number(x).toLocaleString("en-IN", { maximumFractionDigits: d, minimumFractionDigits: d }));
let DOC, STATE, CHART;

const day = (iso) => new Date(iso + "T00:00:00").toLocaleDateString("en-IN", { weekday: "short", day: "numeric", month: "short" });

async function main() {
  let r;
  try { r = await fetch("data/forecast/latest.json", { cache: "no-store" }); } catch (e) { r = null; }
  if (!r || !r.ok) {
    document.getElementById("cards").innerHTML = '<p class="warn">The forecast could not be loaded. Try again in a minute; if it persists, the daily run may have failed.</p>';
    return;
  }
  DOC = await r.json();
  const codes = Object.keys(DOC.states);
  const tabs = document.getElementById("tabs");
  codes.forEach((c) => {
    const b = document.createElement("button");
    b.textContent = DOC.states[c].name; b.setAttribute("role", "tab"); b.onclick = () => select(c);
    b.dataset.code = c; tabs.appendChild(b);
  });
  document.getElementById("show-models").onchange = () => draw();
  const want = new URLSearchParams(location.search).get("state");
  select(codes.includes(want) ? want : codes[0]);
  footer();
}

function select(code) {
  STATE = code;
  document.querySelectorAll("#tabs button").forEach((b) => b.setAttribute("aria-selected", b.dataset.code === code));
  history.replaceState(null, "", `?state=${code}`);
  cards(); table(); draw();
}

function cards() {
  const s = DOC.states[STATE];
  const tomorrow = s.days[1] || s.days[0];
  const cap = s.capacity;
  const el = document.getElementById("cards");
  el.innerHTML = [
    ["Solar tomorrow", `${fmt(tomorrow.solar_gwh, 1)} GWh`, `Peak ${fmt(tomorrow.solar_peak_mw)} MW of ${fmt(cap.solar.mw)} MW installed`],
    ["Wind tomorrow", `${fmt(tomorrow.wind_gwh, 1)} GWh`, `${fmt(cap.wind.mw)} MW installed`],
    ["Share of demand from solar + wind", `${fmt(tomorrow.re_share_pct, 0)}%`, `${fmt(tomorrow.re_gwh, 1)} of ${fmt(tomorrow.demand_gwh, 0)} GWh demand`],
    ["Peak demand minus evening wind", `${fmt(tomorrow.evening_gap_mw)} MW`, `Peak ${fmt(tomorrow.peak_demand_mw)} MW, wind 6-10 pm ${fmt(tomorrow.wind_evening_mw)} MW. Upper bound on what must come from other sources after sunset`],
  ].map(([k, v, sub]) => `<div class="card"><div class="k">${k}</div><div class="v">${v}</div><div class="s">${sub}</div></div>`).join("");
}

function table() {
  const tb = document.querySelector("#days tbody");
  tb.innerHTML = DOC.states[STATE].days.map((d) =>
    `<tr><td>${day(d.date)}</td><td>${fmt(d.solar_gwh, 1)}</td><td>${fmt(d.wind_gwh, 1)}</td><td>${fmt(d.demand_gwh, 0)}</td><td>${fmt(d.re_share_pct, 0)}%</td><td>${fmt(d.solar_peak_mw)}</td><td>${fmt(d.peak_demand_mw)}</td><td>${fmt(d.evening_gap_mw)}</td></tr>`).join("");
}

function draw() {
  const s = DOC.states[STATE];
  const b = s.blocks;
  const t = b.map((x) => x.start);
  const showModels = document.getElementById("show-models").checked;
  const band = (tech, color) => [
    { label: `${tech} p90`, data: b.map((x) => x[`${tech}_p90_mw`]), borderWidth: 0, pointRadius: 0, fill: "+1", backgroundColor: color + "22" },
    { label: `${tech} p10`, data: b.map((x) => x[`${tech}_p10_mw`]), borderWidth: 0, pointRadius: 0, fill: false },
    { label: `${tech[0].toUpperCase() + tech.slice(1)} (MW)`, data: b.map((x) => x[`${tech}_p50_mw`]), borderColor: color, borderWidth: 2, pointRadius: 0 },
  ];
  const ds = [...band("solar", "#d98e04"), ...band("wind", "#2a6fdb")];
  if (showModels) {
    const dashes = { ifs: [6, 3], aifs: [2, 2], gfs: [10, 4] };
    Object.keys(DOC.models).forEach((m) => ["solar", "wind"].forEach((tech) => ds.push({
      label: `${tech} ${m.toUpperCase()}`, data: b.map((x) => x[`${tech}_${m}_mw`]), borderColor: tech === "solar" ? "#d98e04" : "#2a6fdb",
      borderDash: dashes[m] || [4, 4], borderWidth: 1, pointRadius: 0 })));
  }
  document.getElementById("chart-title").textContent = `${s.name}: solar and wind, MW per 15-minute block (IST)`;
  if (CHART) CHART.destroy();
  CHART = new Chart(document.getElementById("chart"), {
    type: "line", data: { labels: t, datasets: ds },
    options: { responsive: true, maintainAspectRatio: false, interaction: { mode: "index", intersect: false },
      scales: { x: { type: "time", time: { unit: "hour", displayFormats: { hour: "d MMM HH:mm" } }, ticks: { maxTicksLimit: 12 } }, y: { title: { display: true, text: "MW" }, beginAtZero: true } },
      plugins: { legend: { labels: { filter: (i) => !/p10|p90/.test(i.text) } }, tooltip: { callbacks: { label: (c) => `${c.dataset.label}: ${fmt(c.parsed.y)} MW` } } } },
  });
  const names = { ifs: "ECMWF IFS", aifs: "ECMWF AIFS", gfs: "NOAA GFS" };
  const used = Object.keys(DOC.models).map((m) => names[m] || m.toUpperCase()).join(", ");
  document.getElementById("asof").textContent =
    `Issued ${new Date(DOC.issue_time).toLocaleString("en-IN", { timeZone: "Asia/Kolkata", dateStyle: "medium", timeStyle: "short" })} IST from the newest runs of ${used}.` +
    (DOC.models_failed.length ? ` Missing this time: ${DOC.models_failed.map((m) => names[m] || m).join(", ")}.` : "") +
    ` The shaded band is a rough range (about ±20% for solar, ±35% for wind, wider where the weather models disagree), not a calibrated probability. Installed capacity as of ${s.capacity.solar.as_of} (MNRE). How this live forecast scores: see Accuracy.`;
}

function footer() {
  document.getElementById("footer").innerHTML = `${DOC.attribution} Data licence: ${DOC.licence}. Model ${DOC.model_version}. ` +
    "Forecasts are estimates, not official schedules.";
}

main();
