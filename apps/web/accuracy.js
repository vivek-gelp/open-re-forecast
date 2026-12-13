// Live daily scores from data/scores/latest.json (written by services/jobs/truth_ingest).
(async () => {
  const box = document.getElementById("live-scores");
  const names = { "IN-RJ": "Rajasthan", "IN-GJ": "Gujarat", "IN-TN": "Tamil Nadu" };
  const pct = (x) => (x == null ? "n/a" : (x * 100).toFixed(1) + "%");
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
  let s;
  try {
    const r = await fetch("data/scores/latest.json", { cache: "no-store" });
    if (!r.ok) throw new Error(r.status);
    s = await r.json();
  } catch (e) {
    box.innerHTML = '<h2>Live daily scoring</h2><p class="warn">No live scores yet. Daily scoring starts once actuals are collected each morning.</p>';
    return;
  }
  const t = s.truth || {};
  const skillText = (k) => (k == null ? "n/a" : Math.abs(Math.round(k * 100)) + (k >= 0 ? "% better" : "% worse"));
  const basisText = { geographic: "all plants in the state", state_control_area: "state control area" };
  if (!s.published) {
    const n = s.matched_forecast_days || 0;
    box.innerHTML = `<h2>Live daily scoring</h2><p class="warn">Collecting: ${n} forecast-days already matched to ${esc(t.name || "actuals")} up to ${esc(t.last_day || "n/a")}. ` +
      "Scores will be published once we have confirmed which of the report's two state totals matches the actuals the model was calibrated on.</p>";
    return;
  }
  const rows = (s.scores.summary || []).filter((r) => r.tech === "re")
    .map((r) => `<tr><td>${esc(names[r.state_code] || r.state_code)}</td><td>${r.horizon === "day_ahead" ? "Tomorrow" : "Day after tomorrow"}</td>` +
      `<td>${pct(r.nmae)}</td><td>${r.n_days >= 7 ? skillText(r.skill_vs_persistence) : "after 7 days"}</td>` +
      `<td>${r.n_days} (${esc(r.first_day)} to ${esc(r.last_day)})</td></tr>`).join("");
  const table = rows
    ? `<div class="table-wrap" tabindex="0" role="region" aria-label="Live scores table"><table><thead><tr><th>State</th><th>Horizon</th><th>Average miss</th><th>Better than the simple baseline by</th><th>Days</th></tr></thead><tbody>${rows}</tbody></table></div>`
    : `<p class="warn">No forecast day has been scored yet. Live forecasts started on ${esc(s.live_since || "n/a")}; each day is scored the morning after CEA publishes its actuals (actuals so far up to ${esc(t.last_day || "n/a")}).</p>`;
  box.innerHTML = `<h2>Live daily scoring: solar + wind energy</h2>` + table +
    `<p class="note">${esc(t.attribution || "")} (${esc(basisText[s.basis] || s.basis)}), up to ${esc(t.last_day)}. ${esc(s.note || "")} Updated ${esc(s.generated_at || "n/a")}.</p>` +
    ((t.unverified_days || []).length ? `<p class="note">Not scored, because the report failed its own checks: ${(t.unverified_days || []).map((u) => esc(u.date)).join(", ")}.</p>` : "");
})();
