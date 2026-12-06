"""Page rendering. Layout patterns follow a sibling project's studies.html (sub line, chips, status dots, meters,
dashed empty states, uppercase mini-headings); tokens come from ds.css untouched. Weight 400 only."""
import html, json
E = html.escape

CSS = """
*{box-sizing:border-box}html,body{margin:0;background:var(--paper);color:var(--ink);font:var(--fs-base)/var(--lh) var(--sans);-webkit-font-smoothing:antialiased}
*,b,strong,h1,h2,h3,th,button,label,summary{font-weight:400!important}
body,button,input{font-family:var(--sans)}
a{color:var(--accent);text-decoration:none}a:hover{text-decoration:underline}
:focus-visible{outline:2px solid var(--accent);outline-offset:2px;border-radius:var(--radius-sm)}
.top{display:flex;align-items:center;justify-content:space-between;gap:var(--sp-3);max-width:880px;margin:0 auto;padding:var(--sp-4) var(--sp-5)}
.brand{color:var(--ink);font-size:var(--fs-lg);letter-spacing:-.01em;display:flex;align-items:center;gap:var(--sp-2)}
.brand i{width:10px;height:10px;border-radius:50%;background:var(--accent);display:inline-block}
main{max-width:880px;margin:0 auto;padding:var(--sp-6) var(--sp-5) 96px}
h1{font-size:var(--fs-3xl);line-height:var(--lh-tight);letter-spacing:-.015em;margin:0 0 var(--sp-3)}
h2{font-size:var(--fs-xl);margin:0 0 var(--sp-2)}
.sub{color:var(--soft);font-size:var(--fs-lg);margin:0 0 var(--sp-6);max-width:620px}
.mini{font-size:var(--fs-xs);letter-spacing:.06em;text-transform:uppercase;color:var(--muted);margin:var(--sp-7) 0 var(--sp-3)}
.chip{display:inline-flex;align-items:center;gap:var(--sp-2);border:1px solid var(--line);background:var(--card);color:var(--soft);border-radius:var(--pill);padding:var(--sp-1) var(--sp-3);font-size:var(--fs-sm);white-space:nowrap}
.chip .n{color:var(--ink);font-variant-numeric:tabular-nums}
.demo{font-size:var(--fs-2xs);letter-spacing:.06em;text-transform:uppercase;color:var(--warn);border:1px solid color-mix(in srgb,var(--warn) 40%,transparent);border-radius:var(--pill);padding:1px var(--sp-2);margin-left:var(--sp-2);vertical-align:middle}
.btn{display:inline-flex;align-items:center;gap:var(--sp-2);background:var(--accent);color:var(--accent-ink);border:0;border-radius:var(--pill);padding:14px 28px;font:inherit;font-size:var(--fs-lg);cursor:pointer;transition:transform var(--dur-fast) var(--ease),box-shadow var(--dur-fast) var(--ease)}
.btn:hover{text-decoration:none;transform:translateY(-1px);box-shadow:var(--shadow)}
.btn.ghost{background:transparent;color:var(--accent);border:1px solid var(--line-strong);font-size:var(--fs-base);padding:10px 20px}
.btn[disabled]{opacity:.45;cursor:not-allowed;transform:none;box-shadow:none}
.card{background:var(--card);border:1px solid var(--line);border-radius:var(--radius-lg);padding:var(--sp-5);transition:border-color var(--dur-fast),box-shadow var(--dur-fast)}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,240px),1fr));gap:var(--sp-3)}
.hero{display:flex;flex-wrap:wrap;gap:var(--sp-4);align-items:center;margin-bottom:var(--sp-5)}
.steps{list-style:none;padding:0;margin:0;display:grid;gap:var(--sp-3)}
.step{display:flex;gap:var(--sp-4);align-items:flex-start}
.step .k{flex:none;width:28px;height:28px;border-radius:50%;border:1px solid var(--line-strong);color:var(--soft);display:grid;place-items:center;font-size:var(--fs-sm)}
.step .b{flex:1;min-width:0}.step p{margin:0}.small{font-size:var(--fs-sm);color:var(--soft)}
.drop{display:block;border:1.5px dashed var(--line-strong);border-radius:var(--radius-lg);padding:var(--sp-6) var(--sp-4);text-align:center;color:var(--soft);cursor:pointer;transition:background var(--dur-fast),border-color var(--dur-fast);margin-top:var(--sp-2)}
.drop:hover,.drop.over{background:var(--accent-wash);border-color:var(--accent);color:var(--ink)}
.drop.has{border-style:solid;border-color:var(--accent);color:var(--ink)}
.drop input{position:absolute;width:1px;height:1px;opacity:0}
.field{display:block;width:100%;border:1px solid var(--line-strong);border-radius:var(--radius);padding:10px 12px;background:var(--paper);color:var(--ink);font:inherit;margin-top:var(--sp-2)}
.check{display:flex;gap:var(--sp-2);align-items:center;margin-top:var(--sp-3);color:var(--soft)}
.cost{display:flex;justify-content:space-between;gap:var(--sp-3);align-items:center;flex-wrap:wrap}
.status{display:flex;align-items:center;gap:var(--sp-2);font-size:var(--fs-sm);color:var(--soft)}
.dot{width:8px;height:8px;border-radius:50%;background:var(--c,var(--none));flex:none}
.run .dot{animation:pulse 1.2s ease-in-out infinite}@keyframes pulse{50%{opacity:.25}}
.verdict{display:flex;gap:var(--sp-3);align-items:flex-start;padding:var(--sp-3) 0;border-top:1px solid var(--line)}
.verdict:first-child{border-top:0}.verdict .dot{margin-top:9px}
.verdict .t{font-size:var(--fs-lg)}.verdict .m{font-size:var(--fs-sm);color:var(--soft)}
details.card{padding:0;margin-top:var(--sp-3)}
details.card>summary{list-style:none;cursor:pointer;padding:var(--sp-4) var(--sp-5);display:flex;justify-content:space-between;align-items:center;gap:var(--sp-3)}
details.card>summary::-webkit-details-marker{display:none}
details.card>summary .chev{color:var(--muted);transition:transform var(--dur-fast) var(--ease)}
details.card[open]>summary .chev{transform:rotate(90deg)}
details.card:hover{border-color:var(--line-strong)}
details.card .body{padding:0 var(--sp-5) var(--sp-5);border-top:1px solid var(--line)}
.pr{display:grid;grid-template-columns:minmax(0,1fr) 56px;gap:var(--sp-1) var(--sp-3);align-items:center;padding:var(--sp-3) 0;border-bottom:1px solid var(--line)}
.pr:last-child{border-bottom:0}.pr .q{font-size:var(--fs-base)}.pr .v{text-align:right;font-variant-numeric:tabular-nums;color:var(--ink)}
.pr .ds-bar{grid-column:1/-1}.pr .mean{grid-column:1/-1;font-size:var(--fs-xs);color:var(--muted)}
table{border-collapse:collapse;width:100%;font-size:var(--fs-sm);font-variant-numeric:tabular-nums}td,th{text-align:left;padding:var(--sp-2) var(--sp-2) var(--sp-2) 0;border-bottom:1px solid var(--line);vertical-align:top}th{color:var(--muted)}
.wide{overflow-x:auto}
pre{font:var(--fs-xs)/1.5 var(--mono);max-height:240px;overflow:auto;background:var(--hover);border-radius:var(--radius);padding:var(--sp-3);white-space:pre-wrap;overflow-wrap:anywhere}
.state{color:var(--soft);text-align:center;padding:var(--sp-6) var(--sp-4);border:1px dashed var(--line);border-radius:var(--radius-lg)}
.foot{margin-top:var(--sp-7);font-size:var(--fs-xs);color:var(--muted)}
.fade{animation:fade var(--dur) var(--ease)}@keyframes fade{from{opacity:0;transform:translateY(4px)}}
@media (max-width:560px){main{padding:var(--sp-5) var(--sp-4) var(--sp-7)}.top{padding:var(--sp-3) var(--sp-4)}h1{font-size:var(--fs-2xl)}.sub{font-size:var(--fs-base)}.btn{width:100%;justify-content:center}}
"""

def shell(title, body, k, credits=None, head=""):
    cred = (f"<span class=chip title='Credits are earned, never bought'><span class=n>{credits}</span> credits</span>"
            if credits is not None else "")
    return (f"<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'>"
            f"<title>{E(title)} · Kanchay</title><link rel=stylesheet href='/static/ds.css?k={k}'><style>{CSS}</style>{head}"
            f"<header class=top><a class=brand href='/?k={k}'><i></i>Kanchay</a>{cred}</header><main class=fade>{body}"
            f"<p class=foot>Local test build. Runs on this computer only. Payments and ID checks are demo.</p></main></html>")

def demo_tag(): return "<span class=demo>demo</span>"

def home(k, credits, recent):
    rec = "".join(f"<li class=verdict><span class=dot style='--c:var(--{c})'></span><div><a href='{u}'>{E(t)}</a><div class=m>{E(m)}</div></div></li>"
                  for t, m, u, c in recent)
    return shell("Home", f"""
<h1>Check a paper before anyone cites it.</h1>
<p class=sub>Kanchay reruns the code and tests the maths. Those are the checks to trust. It also logs several AI models' uncalibrated opinions, to be scored once outcomes are known.</p>
<div class=hero><a class=btn href='/check?k={k}'>Check a paper</a><a class="btn ghost" href='/demo?k={k}'>See an example result</a></div>
<p class=mini>What you get</p>
<div class=grid>
 <div class=card><h2>Code</h2><p class=small>We rerun the authors' code and compare every number with their tables.</p></div>
 <div class=card><h2>Maths</h2><p class=small>We try to state each proposition formally and prove it with sympy or Lean.</p></div>
 <div class=card><h2>AI opinion</h2><p class=small>Free AI models, given no author names, give their view. Uncalibrated: shown next to a simple stats baseline, never as a forecast.</p></div>
</div>
<p class=mini>Your checks</p>
{"<ul class=steps>" + rec + "</ul>" if rec else "<div class=state>No checks yet. Your results will appear here.</div>"}
""", k, credits)

def check(k, credits, known):
    who = ("" if known else f"""<li class=step><span class=k>1</span><div class=b><p>Who you are {demo_tag()}</p>
<p class=small>Email or ORCID. We keep only a scrambled code and show you under a pseudonym.</p>
<input class=field name=ident required autocomplete=email aria-label='Email or ORCID'>
<label class=check><input type=checkbox name=phd> I'm a PhD student (6 starter credits)</label>
<input class=field name=inst placeholder='Institution (optional)' aria-label=Institution></div></li>""")
    n = 1 if known else 2
    return shell("Check a paper", f"""
<h1>Check a paper</h1><p class=sub>Three steps. It takes a few minutes; you can leave the page open.</p>
<form id=f class=card method=post action='/submit?k={k}' enctype=multipart/form-data><ol class=steps>{who}
<li class=step><span class=k>{n}</span><div class=b><p>The paper</p>
<label class=drop id=dp tabindex=0><input type=file name=pdf accept=application/pdf required><span>Drop the PDF here, or click to choose</span></label></div></li>
<li class=step><span class=k>{n+1}</span><div class=b><p>Code and data <span class=small>(optional)</span></p>
<label class=drop id=dc tabindex=0><input type=file name=code accept=.zip><span>Drop a .zip of the replication package</span></label>
<p class=small>Without code we can only check the maths and log the AI opinion.</p></div></li>
<li class=step><span class=k>{n+2}</span><div class=b><div class=cost><div><p>Cost: 3 credits, or $4 {demo_tag()}</p>
<p class=small>{"You have " + str(credits) + " credits. " if credits is not None else ""}Credits can't be bought. Institutions can cover the fee. No money is taken in this demo.</p></div>
<button class=btn id=go disabled>Start the check</button></div></div></li></ol></form>
<script>
for(const id of ['dp','dc']){{const z=document.getElementById(id),i=z.querySelector('input'),s=z.querySelector('span');
const show=()=>{{if(i.files[0]){{s.textContent=i.files[0].name+' · '+Math.max(1,Math.round(i.files[0].size/1024))+' KB';z.classList.add('has')}};ok()}};
i.onchange=show;z.addEventListener('keydown',e=>{{if(e.key==='Enter'||e.key===' '){{e.preventDefault();i.click()}}}});
z.addEventListener('dragover',e=>{{e.preventDefault();z.classList.add('over')}});z.addEventListener('dragleave',()=>z.classList.remove('over'));
z.addEventListener('drop',e=>{{e.preventDefault();z.classList.remove('over');i.files=e.dataTransfer.files;show()}})}}
const f=document.getElementById('f'),go=document.getElementById('go');function ok(){{go.disabled=!f.checkValidity()}}
f.addEventListener('input',ok);f.addEventListener('submit',()=>{{go.disabled=true;go.textContent='Uploading…'}});
</script>""", k, credits)

# ---- result interpretation (wording only; all numbers come from stored JSON) ----
MATH_WORDS = {"verified": ("Proved", "ok"), "not-falsified": ("No counterexample found (not a proof)", "info"),
              "failed": ("Counterexample found", "danger"), "conflict": ("Checkers disagree", "warn"),
              "unproven": ("Not proved yet (no error found)", "warn"),
              "not-formalisable": ("Could not be stated formally", "none")}
QUESTIONS = [  # key, plain label, what a high value means
    ("p_headline_reproduces", "Main result reproduces", "Chance an independent rerun gets the headline number."),
    ("p_headline_robust", "Holds under other reasonable choices", "Chance the sign and significance survive alternative specifications."),
    ("p_proof_gap", "A proof has a gap", "Chance at least one formal result has a real error. Lower is better."),
    ("p_fabrication", "Signs of made-up data", "Lower is better."),
    ("p_plagiarism", "Signs of copied work", "Lower is better."),
    ("p_phacking", "Signs of result-fishing (p-hacking)", "Lower is better."),
    ("p_top_journal", "Placed in a top-5 journal", "Logged for scoring only; not a quality judgement.")]
SCORES = [("novelty", "Novelty"), ("importance", "Importance"), ("method_fit", "Method fits the question")]

def summarize(m, c, r):
    out = []
    if c:
        n, mm = c.get("numbers_compared", 0), c.get("mismatches", 0)
        v = c.get("verdict")
        col = {"reproduced": "ok", "partial": "warn", "failed": "danger"}.get(v, "none")
        t = f"Code reproduces: {n-mm}/{n} numbers match" if v == "reproduced" else f"Code: {v}" + (f", {n-mm}/{n} numbers match" if n else "")
        if v == "reproduced" and c.get("tier") == "reproduced+invariant":
            t = f"Code reproduces (invariant checks passed): {n-mm}/{n} numbers match"
        if v == "rejected": t, col = "Code: zip refused", "danger"
        why = f"Not run: {c.get('why','')}" if v == "rejected" else f"Reran in {c.get('wall_seconds')} s inside a sandbox (no network, no access to other files) and compared every number with the authors' own outputs." if c.get("sandbox", "none") != "none" else f"Reran in {c.get('wall_seconds')} s and compared every number with the authors' own outputs."
        looks = [te for te in (c.get("metamorphic") or {}).get("tests") or [] if te.get("violations") and not te.get("information")]
        if looks:
            why += " Invariant checks need a human look: " + ", ".join(te.get("name") or "test" for te in looks) + "."
        bad = [r for r in c.get("runs", []) if (isinstance(r.get("error_cells"), int) and r["error_cells"] > 0) or str(r.get("rc")) not in ("0",)]
        if bad and v != "rejected":
            ec = sum(r["error_cells"] for r in bad if isinstance(r.get("error_cells"), int) and r["error_cells"] > 0)
            hints = {"latex could not be found": "LaTeX missing", "name resolution": "needs internet", "MemoryError": "memory limit",
                     "ModuleNotFoundError": "missing package", "timeout": "time limit"}
            seen = [h for k2, h in hints.items() if any(k2 in e for r in bad for e in (r.get("errors") or []) + [str(r.get("rc")), r.get("tail", "")])]
            why += f" {len(bad)} of {len(c.get('runs', []))} runs had errors" + (f" ({ec} failing cells)" if ec else "") + (": " + ", ".join(seen) if seen else "") + "."
        out.append(("code", t, why, col))
    else:
        out.append(("code", "Code: not checked", "No replication package was uploaded.", "none"))
    if m and m.get("statements"):
        s = m["statements"]; cnt = {}
        for x in s: cnt[x["status"]] = cnt.get(x["status"], 0) + 1
        if len(cnt) == 1:
            w, col = MATH_WORDS[s[0]["status"]]; t = f"Maths: {w.lower()}" + (f" ({len(s)} statements)" if len(s) > 1 else "")
        else:
            t = "Maths: " + ", ".join(f"{v} {MATH_WORDS[k2][0].lower()}" for k2, v in cnt.items()); col = "warn"
        out.append(("math", t, f"{len(s)} formal statement(s) found and tried with sympy and Lean.", col))
    else:
        out.append(("math", "Maths: no formal statements found", "Nothing labelled as a theorem or proposition.", "none"))
    if r and r.get("referees"):
        ps = [x["calls"]["p_headline_reproduces"] for x in r["referees"] if isinstance((x.get("calls") or {}).get("p_headline_reproduces"), (int, float))]
        if ps:
            p = sum(ps) / len(ps)
            miss = len(r["referees"]) - len(ps)
            sb = (r.get("stats_baseline") or {}).get("p")
            base = f" Stats-only baseline: {round(sb*100)}%." if isinstance(sb, (int, float)) else " Stats-only baseline: not available."
            # ADR: docs/adr/0002-neutral-colour-for-ai-opinion.md
            out.append(("ref", f"AI opinion (uncalibrated): {round(p*100)}% likely to hold",
                        f"Average of {len(ps)} free AI model(s), given no author names. Not a forecast: so far no better than a coin flip on past replications." + base
                        + (f" {miss} model(s) gave no usable answer." if miss else ""), "none"))
        else:
            out.append(("ref", "AI opinion: no model answered", "Every free model failed or gave an unreadable answer. Nothing was logged for this paper.", "danger"))
    else:
        out.append(("ref", "AI opinion: not run", "", "none"))
    return out

def bar(p, inverse=False):
    col = "var(--accent)"
    return f"<div class=ds-bar role=img aria-label='{round(p*100)} percent'><i style='width:{p*100:.0f}%;--c:{col}'></i></div>"

def details_math(m):
    if not m or not m.get("statements"): return "<p class=small>No statements were found to check.</p>"
    rows = "".join(f"<tr><td>{E(x['label'])}</td><td>{E(MATH_WORDS[x['status']][0])}</td><td>{E(x['sympy']['status'])}</td><td>{E(x.get('lean',{}).get('status','-'))}</td></tr>" for x in m["statements"])
    ev = "".join(f"<p class=mini>{E(x['label'])}: the text we read</p><pre>{E(x['statement'][:1200])}</pre>" for x in m["statements"])
    lean = "".join(f"<p class=mini>{E(x['label'])}: Lean attempt</p><pre>{E(x['lean']['lean'])}</pre>" for x in m["statements"] if x.get("lean", {}).get("lean"))
    return f"<div class=wide><table><tr><th>Statement<th>Outcome<th>sympy<th>Lean</tr>{rows}</table></div>{ev}{lean}<p class=small>Model {E(m.get('model',''))}. A Lean proof only proves the statement as the model wrote it.</p>"

def details_code(c):
    if not c: return "<p class=small>Upload the replication package to have the code rerun.</p>"
    fs = c.get("files") if isinstance(c.get("files"), list) else []
    rows = "".join(f"<tr><td>{E(f['file'].split('/')[-1])}</td><td>{f.get('n_rerun','-')}/{f.get('n_orig','-')}</td><td>{f.get('n_mismatch','-')}</td><td>{f.get('decimals_found_in_paper','-')}/{f.get('decimals_in_output','-')}</td></tr>" for f in fs)
    langs = ", ".join(f"{k} ({v} files)" for k, v in c.get("languages", {}).items())
    tbl = f"<div class=wide><table><tr><th>Output file<th>Numbers rerun<th>Mismatches<th>Also in the PDF</tr>{rows}</table></div>" if rows else ""
    sb = f" Sandbox: {E(c['sandbox'])}." if c.get("sandbox") else ""
    if c.get("verdict") == "rejected": return f"<p class=small>The zip was refused before anything ran: {E(c.get('why',''))}.</p>"
    runs = "".join(f"<tr><td>{E(r['cmd'].split('/')[-1][-60:])}</td><td>{E(str(r.get('rc')))}</td><td>{E(str(r.get('error_cells', '-')))}</td><td>{E('; '.join(r.get('errors') or []) or (r.get('tail') or '')[-200:])}</td></tr>" for r in c.get("runs", []))
    rt = f"<p class=mini>Runs</p><div class=wide><table><tr><th>Run<th>Exit<th>Failing cells<th>Errors</tr>{runs}</table></div>" if runs else ""
    meta = c.get("metamorphic") or {}
    tier = (" Tier: " + E(str(c["tier"])) + ".") if c.get("tier") else ""
    looks = []
    for te in meta.get("tests") or []:
        if te.get("violations") and not te.get("information"):
            looks.append(E(str(te.get("name"))) + ": needs a human look" + ((" (" + E(str(te.get("why"))) + ")") if te.get("why") else ""))
    look_p = ("<p class=small>Invariant checks (needs a human look, not an error finding): " + "; ".join(looks) + ".</p>") if looks else (f"<p class=small>Invariant checks: {E(str(meta.get('status')))}" + (f" ({E(str(meta.get('why')))})" if meta.get("why") else "") + ".</p>" if meta.get("status") and meta.get("status") != "passed" else "")
    sr = (c.get("sample_restrictions") or {}).get("columns") or []
    sr_p = ("<p class=small>Sample restrictions (information only, not a finding): " + E(", ".join(map(str, sr))) + ".</p>") if sr else ""
    return f"<p class=small>{sb} Languages: {E(langs)}. Entry point: {E(str(c.get('entry')))}. Restricted data mentioned: {'yes' if c.get('readme_mentions_restricted_data') else 'no'}.{tier}</p>{look_p}{sr_p}{tbl}{rt}"

def _bench():
    import os
    f = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "verify", "stats_baseline.json")
    try: return json.load(open(f))["bench"]
    except Exception: return None

TRACK_LABEL = [("0.5", "Coin flip (always 50%)"), ("stats only", "Stats-only baseline (sample size and p-value, no AI)"),
               ("ensemble", "Free AI models, after calibration"), ("raw", "Free AI models, raw"), ("openrouter", "Free AI model (remote)"),
               ("prediction market", "Human prediction market")]

def track_record(sb):
    b = _bench(); out = []
    if isinstance((sb or {}).get("p"), (int, float)):
        nn, pv = f"{sb['n']:g}", f"{sb['p_value']:.3g}"
        out.append(f"<div class=pr><span class=q>Stats-only baseline for this paper</span><span class=v>{round(sb['p']*100)}%</span>{bar(sb['p'])}"
                   f"<span class=mean>From the reported headline sample size ({E(nn)}) and p-value ({E(pv)}) alone, as read by the models. No AI judgement involved.</span></div>")
    elif sb: out.append(f"<p class=small>Stats-only baseline: not available ({E(sb.get('why') or '')}).</p>")
    if b:
        lab = lambda nm: next((v for k, v in TRACK_LABEL if k in nm), nm)
        rows = "".join(f"<tr><td>{E(lab(x['name']))}</td><td>{x['brier']:.3f}</td><td>{x['brier_ci'][0]:.2f}–{x['brier_ci'][1]:.2f}</td><td>{x['auroc']:.2f}</td></tr>" for x in b["rows"])
        out.append(f"<p class=mini>Track record on {b['n']} past replications</p><div class=wide><table><tr><th>Forecaster<th>Brier (lower is better)<th>95% CI<th>AUROC</tr>{rows}</table></div>"
                   f"<p class=small>{E(b['source'])}; {b['replicated']} of {b['n']} replicated. Model rows are scored leave-one-out.</p>")
    return "".join(out)

def details_ref(r):
    if not r or not r.get("referees"): return "<p class=small>No referee calls.</p>"
    rs = r["referees"]
    out = ["<p class=small style='color:var(--warn)'>Uncalibrated AI opinion. These numbers are the models' views, not forecasts: "
           "the code rerun and the maths check above are the trusted signals.</p>", track_record(r.get("stats_baseline"))]
    for key, lab, mean in QUESTIONS:
        vs = [x["calls"][key] for x in rs if isinstance((x.get("calls") or {}).get(key), (int, float))]
        if not vs: continue
        p = sum(vs) / len(vs)
        out.append(f"<div class=pr><span class=q>{E(lab)}</span><span class=v>{round(p*100)}%</span>{bar(p)}<span class=mean>{E(mean)}</span></div>")
    sc = []
    for key, lab in SCORES:
        vs = [x["calls"][key] for x in rs if isinstance((x.get("calls") or {}).get(key), (int, float))]
        if vs: sc.append(f"<div class=pr><span class=q>{E(lab)}</span><span class=v>{sum(vs)/len(vs):.1f}/5</span>{bar(sum(vs)/len(vs)/5)}</div>")
    if sc: out.append("<p class=mini>Scores out of 5</p>" + "".join(sc))
    per = "".join(f"<p class=mini>{E(x.get('referee','').replace('model:',''))}</p>" + (f"<p class=small style='color:var(--danger)'>No usable answer: {E(x['error'])}</p>" if x.get('error') else f"<p>{E((x.get('calls') or {}).get('summary',''))}</p>")
                  + (f"<p class=small>Risks: {E(', '.join(x['calls'].get('key_risks', [])))}</p>" if (x.get('calls') or {}).get('key_risks') else "") for x in rs)
    return "".join(out) + per

def result(title, sub, m, c, r, k, credits=None, extra=""):
    summ = summarize(m, c, r)
    top = "".join(f"<div class=verdict><span class=dot style='--c:var(--{col})'></span><div><div class=t>{E(t)}</div><div class=m>{E(mm)}</div></div></div>" for _, t, mm, col in summ)
    det = {"code": ("Code", details_code(c)), "math": ("Maths", details_math(m)), "ref": ("AI opinion (uncalibrated)", details_ref(r))}
    cards = "".join(f"<details class=card><summary><span class=status><span class=dot style='--c:var(--{col})'></span><span style='color:var(--ink)'>{E(det[key][0])}</span><span class=small>· {E(t.split(': ',1)[-1])}</span></span><span class=chev aria-hidden=true>›</span></summary><div class=body>{det[key][1]}</div></details>"
                    for key, t, _, col in summ)
    return shell(title, f"<h1>{E(title)}</h1><p class=sub>{sub}</p>{extra}<div class=card>{top}</div><p class=mini>Details and evidence</p>{cards}", k, credits)

STEPS = [("math", "Maths", "Finding and testing formal statements"), ("code", "Code", "Rerunning the authors' code"),
         ("ref", "AI opinion", "Asking free AI models, without author names")]

LAB = {"done": ("ok", "Done"), "running": ("accent", "Working…"), "waiting": ("none", "Waiting"), "skipped": ("none", "Not needed"), "stopped": ("danger", "Stopped")}

def _cards(state):
    return "".join(f"<div class='card {'run' if state[key]=='running' else ''}' id=s-{key}><span class=status><span class=dot style='--c:var(--{LAB[state[key]][0]})'></span>{LAB[state[key]][1]}</span><h2 style='margin-top:var(--sp-3)'>{lab}</h2><p class=small>{sub}</p></div>" for key, lab, sub in STEPS)

def progress(k, credits, state, st, jid, meta, pos=0):
    js = "<script>setTimeout(()=>location.reload(),4000)</script>"
    if st["state"] == "queued":
        h, sub = "Waiting in line", (f"Position {pos} in the queue. " if pos else "") + "Checks run one at a time so each gets the whole machine. This page updates by itself."
    else:
        h, sub = "Checking your paper", "This page updates by itself. Rerunning code can take minutes to hours."
    return shell("Checking", f"<h1>{h}</h1><p class=sub>You're {E(meta['pseudonym'])}. Paid with {E(meta['paid_with'])}. {sub}</p><div class=grid>{_cards(state)}</div>{js}", k, credits)

def stopped(k, credits, state, st, meta, log):
    tm = st["state"] == "timeout"
    h = "This check ran out of time" if tm else "This check stopped"
    nxt = ("Long reruns may need more time than the limit allows. Partial results are shown below where they exist."
           if tm else "Nothing you uploaded was lost. Your credit was used; the run log below says where it stopped.")
    return shell(h, f"<h1>{h}</h1><p class=sub>{E(st.get('reason',''))}</p><div class='card' style='border-left:3px solid var(--danger,#b91c1c)'><p>{nxt}</p><a class='btn ghost' href='/check?k={k}'>Check another paper</a></div><div class=grid>{_cards(state)}</div>"
                 f"<details class=card><summary><span class=status>Run log</span><span class=chev>›</span></summary><div class=body><pre>{E(log)}</pre></div></details>", k, credits)

def problem(k, credits, msg):
    return shell("Upload problem", f"<h1>We couldn't take that upload</h1><p class=sub>{E(msg)}</p><div class=card><p>No credit was used.</p><a class=btn href='/check?k={k}'>Try again</a></div>", k, credits)
