"use strict";
const $ = (s, r = document) => r.querySelector(s), esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const cls = b => String(b || "").replace(/ /g, "-");
const fmtP = p => p == null ? "—" : p === 0 ? "< 1e-300" : p < 1e-3 ? p.toExponential(1).replace("e", "×10^") : p.toFixed(3);
const pct = x => x == null ? "—" : (100 * x).toFixed(1) + "%";
const secs = s => s == null ? "—" : s < 90 ? s + " s" : s < 5400 ? Math.round(s / 60) + " min" : (s / 3600).toFixed(1) + " h";
const short = h => h ? h.slice(0, 12) + "…" + h.slice(-6) : "—";
const files = {};

function route() {
  const p = location.pathname, h = location.hash;
  let tab = p.startsWith("/archive") ? "archive" : h === "#method" ? "method" : "upload";
  document.querySelectorAll(".tab").forEach(t => t.classList.toggle("hidden", t.id !== tab));
  document.querySelectorAll("nav a").forEach(a => a.classList.toggle("on", a.dataset.tab === tab));
  if (tab === "archive") loadArchive();
  const m = p.match(/^\/verify\/([A-Za-z0-9-]+)/);
  if (m) /^\d{12}$/.test(m[1]) ? watch(m[1]) : openRecord(m[1]);
}
document.querySelectorAll("nav a").forEach(a => a.addEventListener("click", e => {
  e.preventDefault(); history.pushState({}, "", a.dataset.tab === "method" ? "/#method" : a.getAttribute("href")); route(); }));
addEventListener("popstate", route);

for (const kind of ["paper", "package"]) {
  const inp = $("#f-" + kind), drop = $("#drop-" + kind);
  const set = f => { files[kind] = f; drop.classList.toggle("has", !!f);
    $('.fn[data-for="' + kind + '"]').textContent = f ? f.name + " · " + (f.size / 1048576).toFixed(2) + " MB" : (kind === "paper" ? "Drop PDF or click to choose" : "Drop .zip or click to choose"); };
  inp.addEventListener("change", () => set(inp.files[0]));
  ["dragenter", "dragover"].forEach(ev => drop.addEventListener(ev, e => { e.preventDefault(); drop.classList.add("over"); }));
  ["dragleave", "drop"].forEach(ev => drop.addEventListener(ev, e => { e.preventDefault(); drop.classList.remove("over"); }));
  drop.addEventListener("drop", e => { const f = e.dataTransfer.files[0]; if (f) set(f); });
}

function upload(kind, f, onp) {
  return new Promise((res, rej) => {
    const x = new XMLHttpRequest();
    x.open("POST", "/api/upload?kind=" + kind + "&name=" + encodeURIComponent(f.name));
    x.upload.onprogress = e => e.lengthComputable && onp(e.loaded / e.total);
    x.onload = () => { const j = JSON.parse(x.responseText || "{}"); x.status === 200 ? res(j) : rej(new Error(j.error || "upload failed")); };
    x.onerror = () => rej(new Error("network error")); x.send(f);
  });
}

$("#form").addEventListener("submit", async e => {
  e.preventDefault(); const msg = $("#formmsg"); msg.className = "msg";
  if (!files.package) { msg.className = "msg err"; msg.textContent = "Choose a replication package (.zip)."; return; }
  $("#go").disabled = true;
  try {
    const body = { title: $("#title").value, doi: $("#doi").value, repair: $("#repair").checked };
    for (const k of ["paper", "package"]) if (files[k]) {
      const u = await upload(k, files[k], p => msg.textContent = "Uploading " + k + "… " + Math.round(100 * p) + "%");
      body[k] = u.token;
    }
    msg.textContent = "Queuing…";
    const r = await fetch("/api/jobs", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    const j = await r.json(); if (!r.ok) throw new Error(j.error);
    msg.textContent = ""; history.pushState({}, "", "/verify/" + j.job_id); watch(j.job_id);
  } catch (err) { msg.className = "msg err"; msg.textContent = err.message; }
  $("#go").disabled = false;
});

let timer = null;
async function watch(id) {
  clearTimeout(timer); const box = $("#job"); box.classList.remove("hidden");
  const r = await fetch("/api/jobs/" + id); if (!r.ok) { box.innerHTML = '<div class="card">No such job.</div>'; return; }
  const s = await r.json(); const t0 = s.stages.find(x => x.t_start)?.t_start;
  const sub = s.submission || {};
  box.innerHTML = '<div class="card"><p class="kicker">Job ' + esc(id) + ' · ' + esc(s.state) + '</p><h2>' + esc(sub.title || sub.package?.name || "Uploaded package") + '</h2>' +
    '<div class="cmeta">' + (s.waiting && s.state === "queued" ? esc(s.waiting) : s.state === "queued" ? "Waiting in queue" : s.state === "running" ? "Verification in progress — this page updates live" : s.state === "error" ? '<span class="msg err">' + esc(s.error) + "</span>" : "Finished " + esc(s.finished_utc)) + '</div>' +
    '<ol class="stages">' + s.stages.map(x => '<li class="st-' + x.state + '"><span class="dot"></span><div><div class="sl">' + esc(x.label) + '</div><div class="sd">' + esc(x.detail || x.state) +
    '</div></div><div class="stt">' + (x.t_start && x.t_end ? secs(Math.round(x.t_end - x.t_start)) : x.state === "running" && t0 ? "running" : "") + '</div></li>').join("") + "</ol></div>" +
    (s.report ? certificate(fromReport(s.report)) : "");
  if (s.state === "queued" || s.state === "running") timer = setTimeout(() => watch(id), 2500);
  bindCopy(box);
}

function fromReport(r) {
  const sh = r.shipped_outputs || {}, pt = r.published_tables || {}, sub = r.submission || {};
  return { id: r.job_id, badge: r.badge.label, title: sub.title || sub.package?.name, doi: sub.doi, kind: "job",
    meta: "Uploaded package · " + (r.engine?.name || "") + " · runner " + (r.outcome?.runner_version || ""),
    shipped: { compared: sh.numbers_compared, mismatches: sh.mismatches, verdict: sh.verdict },
    tables: pt.available ? pt : null, failed_runs: r.outcome?.failed_runs, reason: r.outcome?.reason,
    kv: [["Package SHA-256", sub.package?.sha256], ["Paper PDF SHA-256", sub.paper?.sha256 || "no PDF uploaded"], ["Targets SHA-256", pt.targets_sha256 || "—"],
      ["Repair rounds", r.repair?.invoked ? r.repair.rounds.length + " (" + r.repair.model + ")" : r.repair?.enabled ? "0 — not needed" : "disabled"],
      ["Runtime", secs(r.runtime_seconds)], ["Issued (UTC)", r.issued_utc], ["Certificate SHA-256", r.certificate_sha256], ["Engine commit", r.engine?.git_commit]],
    runs: r.runs, repair: r.repair, cert: "/api/jobs/" + r.job_id + "/certificate.json", files: sh.files };
}
function fromEntry(e) {
  return { id: e.key, badge: e.badge, title: e.title, doi: e.doi, kind: "archive", meta: e.batch + " · runner " + e.runner,
    shipped: e.shipped, tables: e.tables, failed_runs: e.failed_runs, reason: e.reason,
    kv: [["Zenodo record", e.id], ["Runs / failed", (e.runs ?? "—") + " / " + (e.failed_runs ?? "—")], ["Runtime", secs(e.seconds)],
      ["Repair arm", e.repair ? (e.repair.pending ? "pending (b6c still running)" : e.repair.outcome + " · " + e.repair.rounds + " round(s) · " + e.repair.model) : "—"],
      ["Could-not-run cause", e.could_not_run_cause || "—"], ["Source artefact", e.source]].concat(e.headline_outcome ? [["Held-out headline", e.headline_outcome]] : []),
    entry: e };
}

function certificate(v) {
  const sh = v.shipped || {}, pt = v.tables;
  const origin = location.origin, url = origin + "/verify/" + v.id, img = origin + "/badge/" + v.id + ".svg";
  const md = "[![" + v.badge + "](" + img + ")](" + url + ")", h = '<a href="' + url + '"><img src="' + img + '" alt="' + v.badge + '"></a>';
  const runs = (v.runs || []).map(r => "<tr><td><code>" + esc(r.cmd) + "</code>" + (r.tail ? "<pre>" + esc(r.tail) + "</pre>" : "") + "</td><td>" + esc(r.rc) + "</td></tr>").join("");
  return '<div class="card cert"><div class="seal b-' + cls(v.badge) + '"><div><div class="sk">Verifiable badge</div><div class="sv">' + esc(v.badge) + '</div></div><div class="sid">' + esc(v.id) + '</div></div>' +
    '<div class="cbody"><h2 class="ctitle">' + esc(v.title || "Untitled") + '</h2><div class="cmeta">' + esc(v.meta) + (v.doi ? ' · <a href="https://doi.org/' + esc(v.doi) + '" target="_blank" rel="noopener">' + esc(v.doi) + "</a>" : "") + "</div>" +
    '<div class="metrics"><div class="metric"><div class="mk">Shipped-output matches</div><div class="mv">' + (sh.compared ? (sh.compared - (sh.mismatches || 0)) + " / " + sh.compared : "—") +
    '</div><div class="ms">' + (sh.compared ? "regenerated numbers equal to the outputs shipped in the package" : "no shipped outputs could be compared") + '</div></div>' +
    '<div class="metric"><div class="mk">Published-table matches</div><div class="mv">' + (pt && pt.targets ? (pt.found ?? "—") + " / " + pt.targets : "—") + '</div><div class="ms">' +
    (pt && pt.targets ? (pt.found != null ? "chance rate " + pct(pt.chance_rate) + " · p = " + fmtP(pt.p_value) + (pt.label ? " · " + esc(pt.label) : "") : "targets frozen, no regenerated numbers to match") + (pt.note ? " · " + esc(pt.note) : "") : "no paper table targets") +
    '</div></div></div><p class="cmeta" style="margin:14px 0 0">' + esc(v.reason || "") + '</p><dl class="kv">' + v.kv.map(([k, x]) => "<dt>" + esc(k) + "</dt><dd>" + esc(x ?? "—") + "</dd>").join("") + "</dl>" +
    '<div class="embed"><div class="row"><img src="/badge/' + esc(v.id) + '.svg" alt="badge"><a class="btn ghost" href="/badge/' + esc(v.id) + '.svg" target="_blank">SVG badge</a>' +
    (v.cert ? '<a class="btn ghost" href="' + v.cert + '" download>Download audit certificate (.json)</a>' : '<button class="btn ghost" data-dl="' + esc(v.id) + '">Download record (.json)</button>') +
    '</div><textarea class="snip" readonly data-copy>' + esc(md) + '</textarea><textarea class="snip" readonly data-copy>' + esc(h) + "</textarea></div>" +
    '<details class="audit"><summary>Audit trail</summary><div class="in">' +
    (runs ? "<h3>Scripts run</h3><table><tr><th>command</th><th>exit</th></tr>" + runs + "</table>" : "") +
    (v.files && v.files.length ? "<h3>Shipped output files compared</h3><table><tr><th>file</th><th>compared</th><th>mismatches</th></tr>" + v.files.map(f => "<tr><td><code>" + esc(f.file) + "</code></td><td>" + esc(f.compared) + "</td><td>" + esc(f.mismatches) + "</td></tr>").join("") + "</table>" : "") +
    (pt && pt.matched ? "<h3>Published table numbers regenerated (" + pt.matched.length + ")</h3><div class=nums>" + esc(pt.matched.join("  ")) + "</div>" + (pt.unmatched?.length ? "<h3>Not regenerated (" + pt.unmatched.length + ")</h3><div class='nums miss'>" + esc(pt.unmatched.join("  ")) + "</div>" : "") : "") +
    (pt && pt.targets ? "<h3>Chance control</h3><p>Expected share of the " + pt.targets + " targets hit by decoy numbers: " + pct(pt.chance_rate) + "; binomial p-value of the observed hits: " + fmtP(pt.p_value) + ".</p>" : "") +
    (v.repair && v.repair.rounds && v.repair.rounds.length ? "<h3>Repair rounds (" + esc(v.repair.model) + ")</h3><table><tr><th>round</th><th>actions</th><th>result</th></tr>" + v.repair.rounds.map(r => "<tr><td>" + r.round + "</td><td><code>" + esc((r.actions || []).join("\n")) + "</code></td><td>" + esc(r.verdict) + " · failed " + esc(r.failed_runs) + "</td></tr>").join("") + "</table>" : "") +
    (v.entry ? "<h3>Record</h3><pre>" + esc(JSON.stringify(v.entry, null, 1)) + "</pre>" : "") + "</div></details></div></div>";
}
function bindCopy(r) {
  r.querySelectorAll("[data-copy]").forEach(t => t.onclick = () => { t.select(); navigator.clipboard?.writeText(t.value); });
  r.querySelectorAll("[data-dl]").forEach(b => b.onclick = () => { const e = ARC.entries.find(x => x.key === b.dataset.dl);
    const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([JSON.stringify(e, null, 1)], { type: "application/json" })); a.download = "kanchay-" + e.key + ".json"; a.click(); });
}

let ARC = null, FILT = "all";
async function loadArchive() {
  if (!ARC) ARC = await (await fetch("/api/archive")).json();
  const order = ["KANCHAY VERIFIED", "PAPER-VERIFIED", "PARTIAL", "FAILED", "COULD NOT RUN"];
  $("#counts").innerHTML = '<div class="count"><b>' + ARC.n + '</b>packages run</div>' + order.filter(b => ARC.counts[b]).map(b => '<div class="count"><b>' + ARC.counts[b] + '</b>' + b.toLowerCase() + "</div>").join("");
  const batches = [...new Set(ARC.entries.map(e => e.batch))];
  $("#filters").innerHTML = ["all"].concat(order.filter(b => ARC.counts[b]), batches).map(f => '<button class="chip' + (f === FILT ? " on" : "") + '" data-f="' + esc(f) + '">' + esc(f === "all" ? "All" : f) + "</button>").join("");
  $("#filters").querySelectorAll(".chip").forEach(c => c.onclick = () => { FILT = c.dataset.f; loadArchive(); });
  const rows = ARC.entries.filter(e => FILT === "all" || e.badge === FILT || e.batch === FILT);
  $("#list").innerHTML = rows.map(e => '<div class="item" data-k="' + esc(e.key) + '"><div><span class="pill t-' + cls(e.badge) + '">' + esc(e.badge) + '</span></div><div><div class="it">' + esc(e.title || "Zenodo " + e.id) +
    '</div><div class="im">' + esc(e.batch) + " · Zenodo " + esc(e.id) + (e.could_not_run_cause ? " · " + esc(e.could_not_run_cause) : "") + '</div></div><div class="ir">' +
    (e.shipped.compared ? (e.shipped.compared - e.shipped.mismatches) + "/" + e.shipped.compared + " shipped" : "no shipped compare") + "<br>" + (e.tables && e.tables.found != null ? e.tables.found + "/" + e.tables.targets + " paper tables" : "") + "</div></div>").join("");
  $("#list").querySelectorAll(".item").forEach(i => i.onclick = () => { history.pushState({}, "", "/archive/verify/" + i.dataset.k); openRecord(i.dataset.k); });
}
async function openRecord(k) {
  if (!ARC) ARC = await (await fetch("/api/archive")).json();
  const e = ARC.entries.find(x => x.key === k); if (!e) return;
  const m = document.createElement("div"); m.className = "modal";
  m.innerHTML = '<div class="box"><button class="btn ghost close" style="background:#fff">Close</button>' + certificate(fromEntry(e)) + "</div>";
  const close = () => { m.remove(); if (location.pathname !== "/archive") history.pushState({}, "", "/archive"); };
  m.onclick = ev => { if (ev.target === m) close(); }; m.querySelector(".close").onclick = close;
  document.body.appendChild(m); bindCopy(m);
}
route();
