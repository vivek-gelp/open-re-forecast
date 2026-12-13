// Reads data/forecast/zones.json (contract zone-forecast/v1) and data/scores/zones.json (zone-scores/v1).
const fmt = (x, d = 0) => (x == null || Number.isNaN(x) ? "–" : Number(x).toLocaleString("en-GB", { maximumFractionDigits: d, minimumFractionDigits: d }));
const NAMES = { ifs: "ECMWF IFS", aifs: "ECMWF AIFS", gfs: "NOAA GFS" };
const SERIES = { wind_onshore: "Onshore wind", wind_offshore: "Offshore wind", solar: "Solar", wind_total: "All wind", wind_solar_total: "Wind + solar" };
const COLOURS = { wind_onshore: "#2a6fdb", wind_offshore: "#0b3d91", solar: "#d98e04" };
let DOC, SCORES, ZONE, CHART;

async function getJSON(url) {
  try { const r = await fetch(url, { cache: "no-store" }); return r.ok ? r.json() : null; } catch (e) { return null; }
}

async function main() {
  [DOC, SCORES] = await Promise.all([getJSON("data/forecast/zones.json"), getJSON("data/scores/zones.json")]);
  if (!DOC || !DOC.zones || !Object.keys(DOC.zones).length) {
    document.getElementById("cards").innerHTML = '<p class="warn">The European forecast could not be loaded. It is published each morning from about 05:00 UTC; try again in a minute.</p>';
    return;
  }
  const codes = Object.keys(DOC.zones).sort((a, b) => (a === "DE" ? -1 : b === "DE" ? 1 : DOC.zones[a].name.localeCompare(DOC.zones[b].name)));
  const tabs = document.getElementById("tabs");
  codes.forEach((c) => {
    const b = document.createElement("button");
    b.textContent = DOC.zones[c].name; b.setAttribute("role", "tab"); b.dataset.code = c; b.onclick = () => select(c);
    tabs.appendChild(b);
  });
  const want = (new URLSearchParams(location.search).get("zone") || "").toUpperCase().replace("DE-LU", "DE");
  select(codes.includes(want) ? want : codes[0]);
  document.getElementById("footer").innerHTML = `<p>${DOC.attribution} Licence ${DOC.licence}. Model ${DOC.model_version}. Forecasts are estimates, not official schedules.</p>`;
}

function select(code) {
  ZONE = code;
  document.querySelectorAll("#tabs button").forEach((b) => b.setAttribute("aria-selected", b.dataset.code === code));
  history.replaceState(null, "", `?zone=${code}`);
  cards(); draw(); skill();
}

function dayHours(z) {
  const idx = z.in_delivery_day ? z.in_delivery_day.map((k, i) => (k ? i : -1)).filter((i) => i >= 0) : z.hourly.time.map((_, i) => i);
  return idx;
}

function energy(z, key, idx) {
  const v = z.hourly[key];
  return v ? idx.reduce((a, i) => a + (v[i] || 0), 0) / 1000 : null;
}

function cards() {
  const z = DOC.zones[ZONE];
  const idx = dayHours(z);
  const cap = (t) => (z.installed_mw[t] ? z.installed_mw[t].mw : null);
  const windCap = (cap("wind_onshore") || 0) + (cap("wind_offshore") || 0);
  const wind = z.hourly.wind_total_mw ? energy(z, "wind_total_mw", idx) : energy(z, "wind_onshore_mw", idx);
  const windPeak = Math.max(...idx.map((i) => (z.hourly.wind_total_mw || z.hourly.wind_onshore_mw || [])[i] || 0));
  const solar = energy(z, "solar_mw", idx);
  const bt = (z.backtest || {}).wind_onshore || (z.backtest || {}).solar || {};
  const ours = bt.ours ? bt.ours.nmae_pct_of_capacity : null;
  const pers = bt.persistence ? bt.persistence.nmae_pct_of_capacity : null;
  const date = new Date(z.delivery_day + "T12:00:00Z").toLocaleDateString("en-GB", { weekday: "long", day: "numeric", month: "long" });
  const list = [];
  if (wind != null) list.push(["Wind", `${fmt(wind, 0)} GWh`, `Peak ${fmt(windPeak)} MW of ${fmt(windCap)} MW installed`]);
  if (solar != null) list.push(["Solar", `${fmt(solar, 0)} GWh`, `${fmt(cap("solar"))} MW installed`]);
  if (ours != null) list.push(["Backtest miss", `${fmt(ours, 1)}%`, `of capacity, hourly (${(bt === (z.backtest || {}).solar) ? "solar" : "onshore wind"}); ${fmt(pers, 1)}% for the same hour two days before`]);
  document.getElementById("cards").innerHTML =
    `<p class="card-date" style="grid-column:1/-1;margin:0">For <strong>${date}</strong> (${z.tz.split("/")[1].replace("_", " ")} time)</p>` +
    list.map(([k, v, s]) => `<div class="card"><div class="k">${k}</div><div class="v">${v}</div><div class="s">${s}</div></div>`).join("");
}

function draw() {
  const z = DOC.zones[ZONE];
  const idx = dayHours(z);
  const city = z.tz.split("/")[1].replace("_", " ");
  const t = idx.map((i) => new Date(z.hourly.time[i]).toLocaleTimeString("en-GB", { timeZone: z.tz, hour: "2-digit", minute: "2-digit" }));
  const ds = ["wind_onshore", "wind_offshore", "solar"].filter((k) => z.hourly[`${k}_mw`]).map((k) => ({
    label: `${SERIES[k]} (MW)`, data: idx.map((i) => z.hourly[`${k}_mw`][i]), borderColor: COLOURS[k], backgroundColor: COLOURS[k],
    borderWidth: 2, pointRadius: 0, tension: 0.2 }));
  document.getElementById("chart-title").textContent = `${z.name}: wind and solar, MW per hour (${city} time)`;
  if (CHART) CHART.destroy();
  if (typeof Chart === "undefined") return;
  CHART = new Chart(document.getElementById("chart"), {
    type: "line", data: { labels: t, datasets: ds },
    options: { responsive: true, maintainAspectRatio: false, interaction: { mode: "index", intersect: false },
      scales: { x: { ticks: { maxTicksLimit: 12 } },
        y: { title: { display: true, text: "MW" }, beginAtZero: true } },
      plugins: { tooltip: { callbacks: { label: (c) => `${c.dataset.label}: ${fmt(c.parsed.y)} MW` } } } },
  });
  const used = (DOC.models || []).map((m) => NAMES[m] || m).join(", ");
  const issued = new Date(DOC.issue_time).toLocaleString("en-GB", { timeZone: "UTC", dateStyle: "medium", timeStyle: "short" });
  document.getElementById("asof").innerHTML =
    `Issued ${issued} UTC from the ${new Date(DOC.run).toISOString().slice(0, 10)} 00 UTC runs of ${used}.` +
    (DOC.partial_blend ? ' <span class="flag">Early issue: not all three weather models are in yet; an update follows before the auction.</span>' : "") +
    ` Each point is the mean over the hour that starts at that time. Installed capacity as of ${Object.values(z.installed_mw)[0].as_of}.`;
}

function skill() {
  const z = DOC.zones[ZONE];
  const bt = z.backtest || {};
  const pct = (m, k) => (m && m[k] ? `${fmt(m[k].nmae_pct_of_capacity, 1)}%` : "–");
  document.querySelector("#skill tbody").innerHTML = Object.keys(SERIES).filter((k) => bt[k] && bt[k].ours).map((k) =>
    `<tr><td>${SERIES[k]}</td><td><strong>${pct(bt[k], "ours")}</strong></td><td>${pct(bt[k], "persistence")}</td><td>${pct(bt[k], "tso")}</td></tr>`).join("");
  const live = SCORES && SCORES.summary ? SCORES.summary.filter((r) => r.zone === ZONE && r.window_days === 30) : [];
  document.getElementById("live-note").textContent = live.length
    ? `Live, last ${live[0].n_days} days: ` + live.map((r) => `${SERIES[r.series] || r.series} ${fmt(r.nmae_pct_of_capacity, 1)}%`).join(", ") + ` (actuals: Energy-Charts).`
    : "Live scoring starts the day after the first forecast's delivery day; the first scores appear here then.";
}

main();
