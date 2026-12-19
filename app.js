// Reads data/forecast/latest.json (contract state-forecast/v1) and draws the state view.
const fmt = (x, d = 0) => (x == null ? "–" : Number(x).toLocaleString("en-IN", { maximumFractionDigits: d, minimumFractionDigits: d }));
let DOC, STATE, CHART;

async function main() {
  const r = await fetch("data/forecast/latest.json", { cache: "no-store" });
  if (!r.ok) { document.querySelector("main").innerHTML = '<p class="warn">Forecast data is not available right now.</p>'; return; }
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
    ["Evening gap", `${fmt(tomorrow.evening_gap_mw)} MW`, `Day's peak demand ${fmt(tomorrow.peak_demand_mw)} MW minus ${fmt(tomorrow.wind_evening_mw)} MW evening wind (upper bound)`],
  ].map(([k, v, sub]) => `<div class="card"><div class="k">${k}</div><div class="v">${v}</div><div class="s">${sub}</div></div>`).join("");
}

function table() {
  const tb = document.querySelector("#days tbody");
  tb.innerHTML = DOC.states[STATE].days.map((d) =>
    `<tr><td>${d.date}</td><td>${fmt(d.solar_gwh, 1)}</td><td>${fmt(d.wind_gwh, 1)}</td><td>${fmt(d.demand_gwh, 0)}</td><td>${fmt(d.re_share_pct, 0)}%</td><td>${fmt(d.solar_peak_mw)}</td><td>${fmt(d.peak_demand_mw)}</td><td>${fmt(d.evening_gap_mw)}</td></tr>`).join("");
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
  const runs = Object.values(DOC.models).map((m) => m.label).join("; ");
  document.getElementById("asof").textContent =
    `Issued ${new Date(DOC.issue_time).toLocaleString("en-IN", { timeZone: "Asia/Kolkata" })} IST. Weather runs: ${runs}.` +
    (DOC.models_failed.length ? ` Not available this run: ${DOC.models_failed.join(", ")}.` : "") +
    ` Shaded band: a provisional range (fixed ±20% solar, ±35% wind, widened where models disagree), not calibrated percentiles. This live forecast is not yet scored against actuals (see Accuracy). Capacity as of ${s.capacity.solar.as_of} (MNRE).`;
}

function footer() {
  document.getElementById("footer").innerHTML = `${DOC.attribution} Data licence: ${DOC.licence}. Model ${DOC.model_version}. ` +
    "Forecasts are estimates, not official schedules.";
}

main();
