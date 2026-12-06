"""Invariant checks on a clean reproduction: row order, column order, units of x, data dependence, and a location shift of y."""
import csv, glob, os, random, re, shutil, stat, sys, time
from pathlib import Path

sys.path.insert(0, os.path.dirname(__file__))
from numdiff import NUM, compare, nums, _ulp

DATA_DIR = re.compile(r"/data/|/raw/|/input/|/0_raw/", re.I)
FORMULA = re.compile(
    r"(?:lm|feols|felm|ivreg)\s*\(\s*([A-Za-z_]\w*)\s*~\s*([A-Za-z_]\w*)"
    r"|smf\.ols\s*\(\s*[\"']([A-Za-z_]\w*)\s*~\s*([A-Za-z_]\w*)"
    r"|pf\.feols\s*\(\s*[\"']([A-Za-z_]\w*)\s*~\s*([A-Za-z_]\w*)",
    re.I,
)
LOG_SQRT = re.compile(
    r"(?:np\.|math\.)?(?:log|log10|sqrt)\s*\(\s*(?:[A-Za-z_]\w*\[)?[\"']?%s[\"']?",
    re.I,
)

def _max_runs():
    return int(os.environ.get("VERIFY_META_MAX_RUNS", "6"))

def _max_seconds():
    return float(os.environ.get("VERIFY_META_MAX_SECONDS", "900"))

def data_files(root):
    out = []
    for f in glob.glob(root + "/**/*", recursive=True):
        if not os.path.isfile(f):
            continue
        rel = os.path.relpath(f, root)
        if DATA_DIR.search("/" + rel.replace("\\", "/")) and f.lower().endswith((".csv", ".tsv")):
            out.append(rel)
    return sorted(out)

def _delim(path):
    return "\t" if path.lower().endswith(".tsv") else ","

def _read(path):
    with open(path, newline="", encoding="utf-8", errors="ignore") as f:
        rows = list(csv.reader(f, delimiter=_delim(path)))
    return rows

def _write(path, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        csv.writer(f, delimiter=_delim(path), lineterminator="\n").writerows(rows)

def row_shuffle(path, seed=0):
    rows = _read(path)
    if len(rows) <= 1:
        return
    head, body = rows[0], rows[1:]
    rng = random.Random(seed)
    rng.shuffle(body)
    _write(path, [head] + body)

def column_reorder(path):
    rows = _read(path)
    if not rows or not rows[0]:
        return
    _write(path, [list(reversed(r)) for r in rows])

def _col_index(header, name):
    for i, h in enumerate(header):
        if h.strip() == name:
            return i
    return None

def unit_rescale(path, col, factor=10.0):
    rows = _read(path)
    if not rows:
        return False
    j = _col_index(rows[0], col)
    if j is None:
        return False
    out = [rows[0]]
    for r in rows[1:]:
        r = list(r)
        if j < len(r) and r[j] != "":
            try:
                r[j] = "%.10g" % (float(r[j].replace(",", "")) * factor)
            except ValueError:
                pass
        out.append(r)
    _write(path, out)
    return True

def y_location_shift(path, col, shift=1.0):
    """Add a constant to a named numeric column. Returns True if the column existed."""
    rows = _read(path)
    if not rows:
        return False
    j = _col_index(rows[0], col)
    if j is None:
        return False
    out = [rows[0]]
    applied = False
    for r in rows[1:]:
        r = list(r)
        if j < len(r) and r[j] != "":
            try:
                r[j] = "%.10g" % (float(r[j].replace(",", "")) + shift)
                applied = True
            except ValueError:
                pass
        out.append(r)
    _write(path, out)
    return applied

def _unit_tok(tok):
    return 2.0 * _ulp(tok)

def _location_report(a, b, shift):
    """Compare tokens after a location shift of y.

    Each token must be unchanged or moved by exactly `shift`. When the
    output prints an intercept, at least one token must move by `shift`;
    a frozen intercept is a violation. Models that do not print an
    intercept (typical within estimators) may leave every number unchanged.
    """
    ta, tb = NUM.findall(a), NUM.findall(b)
    if len(ta) != len(tb):
        return {"bad": [{"why": "token count changed", "n_before": len(ta), "n_after": len(tb)}],
                "n_shifted": 0, "n_unchanged": 0}
    bad, n_shifted, n_unchanged = [], 0, 0
    for i, (sa, sb) in enumerate(zip(ta, tb)):
        try:
            va = float(sa.replace(",", ""))
            vb = float(sb.replace(",", ""))
        except ValueError:
            continue
        tol = max(_unit_tok(sa), _unit_tok(sb), 1e-9)
        if abs(vb - va) <= tol:
            n_unchanged += 1
            continue
        if abs((vb - va) - shift) <= tol:
            n_shifted += 1
            continue
        bad.append({"index": i, "before": sa, "after": sb})
    return {"bad": bad, "n_shifted": n_shifted, "n_unchanged": n_unchanged}

def _has_intercept_label(*texts):
    return any(re.search(r"\bintercept\b", t or "", re.I) for t in texts)

def positivity_only_on(root, col):
    """True when every filter on col is a y > 0 / y >= 0 style bound (e.g. before log)."""
    texts, _ = _source_texts(root)
    blob = "\n".join(texts)
    # all restriction hits on this column
    hits = []
    for m in RESTRICTION_RE.finditer(blob):
        name = next((g for g in m.groups() if g), None)
        if name == col:
            hits.append(m)
    if not hits:
        return False
    # allow only comparisons to 0
    qcol = re.escape(col)
    pos = re.compile(
        r"['\"]" + qcol + r"['\"]\s*\]\s*(?:>|>=)\s*0(?:\.0+)?\b"
        r"|\." + qcol + r"\s*(?:>|>=)\s*0(?:\.0+)?\b",
        re.I,
    )
    return all(pos.search(blob[max(0, m.start()-40):m.end()+16]) for m in hits)

LEAD_RE = re.compile(r"\.shift\s*\(\s*-\s*\d+|\blead\s*\(", re.I)
RESTRICTION_RE = re.compile(
    r"\[\s*[A-Za-z_]\w*\s*\[\s*[\"']([A-Za-z_]\w*)[\"']\s*\]\s*(?:==|!=|<=|>=|<|>)"
    r"|\[\s*[A-Za-z_]\w*\s*\.\s*([A-Za-z_]\w*)\s*(?:==|!=|<=|>=|<|>)"
    r"|(?:subset|filter)\s*\([^)]*\b([A-Za-z_]\w*)\s*(?:==|!=|<=|>=|<|>)",
    re.I,
)
LAG_OF_RE = r"(?:lag\s*\(\s*%s\b|L(?:ag)?[._]%s\b|L_%s\b|%s\s*\.shift\s*\()"

def _source_texts(root):
    texts = []
    paths = []
    for ext in (".py", ".R", ".r", ".jl"):
        for f in glob.glob(root + "/**/*" + ext, recursive=True):
            rel = "/" + os.path.relpath(f, root).replace("\\", "/")
            if DATA_DIR.search(rel) or "/results/" in rel.lower() or "/output/" in rel.lower():
                continue
            try:
                texts.append(open(f, errors="ignore").read())
                paths.append(rel.lstrip("/"))
            except OSError:
                pass
    return texts, paths

def has_lag_of(root, col):
    pat = re.compile(LAG_OF_RE % (re.escape(col), re.escape(col), re.escape(col), re.escape(col)), re.I)
    texts, _ = _source_texts(root)
    return any(pat.search(t) for t in texts)

def has_diff_of(root, col):
    """True when the script first-differences this column (groupby.diff, .diff(), np.diff)."""
    q = re.escape(col)
    pats = [
        r"\[\s*['\"]" + q + r"['\"]\s*\]\s*\.diff\s*\(",
        r"\.\s*" + q + r"\s*\.diff\s*\(",
        r"\[\s*\[[^\]]*['\"]" + q + r"['\"][^\]]*\]\s*\]\s*\.diff\s*\(",
        r"np\.diff\s*\(\s*(?:[A-Za-z_]\w*\s*\[\s*['\"]" + q + r"['\"]|" + q + r"\b)",
    ]
    texts, _ = _source_texts(root)
    blob = "\n".join(texts)
    return any(re.search(pat, blob, re.I) for pat in pats)

def has_growth_of(root, col):
    """True when the script builds a growth rate or ratio of this column (pct_change, y/lag y)."""
    q = re.escape(col)
    pats = [
        r"\[\s*['\"]" + q + r"['\"]\s*\]\s*\.pct_change\s*\(",
        r"\.\s*" + q + r"\s*\.pct_change\s*\(",
        r"\[\s*['\"]" + q + r"['\"]\s*\]\s*/\s*[^\n]{0,80}\.shift\s*\(",
        r"\.\s*" + q + r"\s*/\s*[^\n]{0,80}\.shift\s*\(",
    ]
    texts, _ = _source_texts(root)
    blob = "\n".join(texts)
    return any(re.search(pat, blob, re.I) for pat in pats)

def has_rank_of(root, col):
    """True when the script replaces this column with its rank."""
    q = re.escape(col)
    pats = [
        r"\[\s*['\"]" + q + r"['\"]\s*\]\s*\.rank\s*\(",
        r"\.\s*" + q + r"\s*\.rank\s*\(",
        r"rankdata\s*\(\s*(?:[A-Za-z_]\w*\s*\[\s*['\"]" + q + r"['\"]|" + q + r"\b)",
        r"\brank\s*\(\s*" + q + r"\b",
    ]
    texts, _ = _source_texts(root)
    blob = "\n".join(texts)
    return any(re.search(pat, blob, re.I) for pat in pats)


def has_demean_of(root, col):
    """True when the script subtracts the (grand) mean of this column from itself."""
    q = re.escape(col)
    pats = [
        r"\[\s*['\"]" + q + r"['\"]\s*\]\s*=\s*[^\n]{0,120}\[\s*['\"]" + q + r"['\"]\s*\]\s*-\s*[^\n]{0,80}\.mean\s*\(",
        r"\.\s*" + q + r"\s*=\s*[^\n]{0,80}\." + q + r"\s*-\s*[^\n]{0,80}\.mean\s*\(",
        r"\[\s*['\"]" + q + r"['\"]\s*\]\s*-=\s*[^\n]{0,80}\.mean\s*\(",
        r"\b" + q + r"\s*<-\s*" + q + r"\s*-\s*mean\s*\(\s*" + q + r"\s*\)",
    ]
    texts, _ = _source_texts(root)
    blob = "\n".join(texts)
    return any(re.search(pat, blob, re.I) for pat in pats)


def has_within_of(root, col):
    """True when the script demeans this column within a group (within/FE transform)."""
    q = re.escape(col)
    pats = [
        r"groupby\s*\([^)]+\)\s*\[\s*['\"]" + q + r"['\"]\s*\]\s*\.transform\s*\(\s*['\"]mean['\"]",
        r"groupby\s*\([^)]+\)\s*\[[^\]]*" + q + r"[^\]]*\]\s*\.transform\s*\(\s*['\"]mean['\"]",
        r"\[\s*['\"]" + q + r"['\"]\s*\]\s*=\s*[^\n]{0,160}groupby\s*\([^)]+\)[^\n]{0,80}" + q + r"[^\n]{0,40}\.transform",
        r"within|demean.*group|group.*demean",
    ]
    # The last pattern is too loose used alone; require it only together with the column and a mean.
    texts, _ = _source_texts(root)
    blob = "\n".join(texts)
    specific = pats[:3]
    if any(re.search(pat, blob, re.I) for pat in specific):
        return True
    return bool(re.search(r"groupby\s*\([^)]+\)[^\n]{0,120}" + q + r"[^\n]{0,80}\.transform\s*\(\s*['\"]mean['\"]", blob, re.I))


def _sort_keys(call):
    """Column names passed to a sort_values(...) call."""
    keys = re.findall(r"['\"]([A-Za-z_]\w*)['\"]", call or "")
    return keys


def _wrong_index_diff_in(text, y, x):
    """True when y is differenced after sorting by the regressor x, without a panel groupby."""
    if not y or not x:
        return False
    # Find sort_values / sort_values(by=...) calls and the following .diff() of y.
    for m in re.finditer(r"\.sort_values\s*\(([^)]*)\)", text or ""):
        keys = _sort_keys(m.group(1))
        if not keys:
            continue
        # Panel / time sort is legitimate (id then t, or t alone with a later groupby).
        panel_ids = {"id", "entity", "firm", "i", "unit", "group"}
        times = {"t", "time", "year", "date", "period", "wave"}
        keyset = {k.lower() for k in keys}
        if keyset & panel_ids or keyset & times:
            continue
        if x.lower() not in keyset:
            continue
        # Window from this sort to the next 800 chars (typical two statements).
        window = (text or "")[m.end(): m.end() + 800]
        # A panel groupby before the diff makes this a legitimate FD.
        if re.search(r"\.groupby\s*\([^)]+\)", window) and re.search(r"\.diff\s*\(", window):
            # groupby then diff: OK unless the groupby is on the regressor itself only
            gm = re.search(r"\.groupby\s*\(([^)]*)\)", window)
            gkeys = {k.lower() for k in _sort_keys(gm.group(1))} if gm else set()
            if gkeys and gkeys != {x.lower()} and not (gkeys <= {x.lower()}):
                continue
        qy = re.escape(y)
        y_diff = re.search(
            r"\[\s*['\"]" + qy + r"['\"]\s*\]\s*\.diff\s*\("
            r"|\.\s*" + qy + r"\s*\.diff\s*\("
            r"|\[[^\]]*(['\"]" + qy + r"['\"])[^\]]*\]\s*\.diff\s*\("
            r"|\[\s*\[[^\]]*" + qy + r"[^\]]*\]\s*\]\s*\.diff\s*\(",
            window, re.I,
        )
        if y_diff:
            return True
    return False


def scan_wrong_index_diff(root, y=None, x=None):
    """Static check: first difference of y after sorting by the regressor x, no panel groupby."""
    if not (y and x):
        formula = find_formula(root)
        if not formula:
            return []
        y, x = formula
    hits = []
    texts, paths = _source_texts(root)
    for text, rel in zip(texts, paths):
        if _wrong_index_diff_in(text, y, x):
            hits.append(rel)
    return hits


def scan_lookahead(root):
    """Negative shifts / lead() — a future value used as if it were a lag."""
    hits = []
    texts, paths = _source_texts(root)
    for text, rel in zip(texts, paths):
        if LEAD_RE.search(text):
            hits.append(rel)
    return hits

def scan_restrictions(root):
    """Column names used in a sample filter. Information only."""
    cols = []
    texts, _ = _source_texts(root)
    for text in texts:
        for m in RESTRICTION_RE.finditer(text):
            name = next((g for g in m.groups() if g), None)
            if name and name not in cols:
                cols.append(name)
    return cols

def _is_float_token(s):
    s = (s or "").strip()
    if not s:
        return False
    try:
        float(s.replace(",", ""))
    except ValueError:
        return False
    return ("." in s) or ("e" in s.lower())

def jitter(path, seed=0):
    rows = _read(path)
    if len(rows) <= 1:
        return False
    head, body = rows[0], rows[1:]
    ncol = max((len(r) for r in rows), default=0)
    float_cols, applied = [], False
    for j in range(ncol):
        vals = []
        for r in body:
            if j < len(r) and _is_float_token(r[j]):
                vals.append(float(r[j].replace(",", "")))
        if len(vals) >= 2:
            float_cols.append((j, vals))
    if not float_cols:
        return False
    rng = random.Random(seed)
    out = [head]
    for i, r in enumerate(body):
        r = list(r)
        for j, vals in float_cols:
            if j >= len(r) or not _is_float_token(r[j]):
                continue
            mu = sum(vals) / len(vals)
            var = sum((v - mu) ** 2 for v in vals) / max(len(vals) - 1, 1)
            sd = var ** 0.5
            try:
                v = float(r[j].replace(",", ""))
            except ValueError:
                continue
            r[j] = repr(v + rng.gauss(0, 0.5 * sd) if sd else v)
            applied = True
        out.append(r)
    _write(path, out)
    return applied

def duplicate_rows(path):
    rows = _read(path)
    if len(rows) <= 1:
        return
    _write(path, [rows[0]] + rows[1:] + rows[1:])

def find_formula(root):
    """First y ~ x formula in an entry script or a file it sources. Returns (y, x) or None."""
    texts = []
    for ext in (".py", ".R", ".r", ".jl"):
        for f in glob.glob(root + "/**/*" + ext, recursive=True):
            rel = "/" + os.path.relpath(f, root).replace("\\", "/")
            if DATA_DIR.search(rel) or "/results/" in rel.lower() or "/output/" in rel.lower():
                continue
            try:
                texts.append(open(f, errors="ignore").read())
            except OSError:
                pass
    blob = "\n".join(texts)
    m = FORMULA.search(blob)
    if not m:
        return None
    groups = [g for g in m.groups() if g]
    if len(groups) >= 2:
        return groups[0], groups[1]
    return None

def takes_log_or_sqrt(root, col):
    pat = re.compile(
        r"(?:np\.|math\.)?(?:log|log10|sqrt)\s*\(\s*(?:[A-Za-z_]\w*\s*\[\s*[\"']%s[\"']|[\"']?%s[\"']?\s*\))" % (re.escape(col), re.escape(col)),
        re.I,
    )
    for ext in (".py", ".R", ".r", ".jl"):
        for f in glob.glob(root + "/**/*" + ext, recursive=True):
            rel = "/" + os.path.relpath(f, root).replace("\\", "/")
            if DATA_DIR.search(rel):
                continue
            try:
                text = open(f, errors="ignore").read()
            except OSError:
                continue
            if pat.search(text) or re.search(r"\b(?:log|sqrt)\s*\(\s*%s\b" % re.escape(col), text, re.I):
                return True
    return False

def _file_nums(text):
    return NUM.findall(text), nums(text)

def _equal_numbers(a, b):
    c = compare(a, b, rtol=1e-6)
    return c["n_mismatch"] == 0 and c["n_orig"] == c["n_rerun"]

def _multiset_equal(a, b):
    ta, tb = NUM.findall(a), NUM.findall(b)
    if len(ta) != len(tb):
        return False
    # sort by numeric value and demand pairwise close under printed precision
    def key(s):
        try:
            return float(s.replace(",", ""))
        except ValueError:
            return 0.0
    sa, sb = sorted(ta, key=key), sorted(tb, key=key)
    return _equal_numbers(" ".join(sa), " ".join(sb))

def _unit(tok):
    return 2.0 * _ulp(tok)  # one unit of the last printed digit

def _ratio_ok(before_s, after_s):
    try:
        b, a = float(before_s.replace(",", "")), float(after_s.replace(",", ""))
    except ValueError:
        return False
    if b == 0 and a == 0:
        return True
    if b == 0 or a == 0:
        return False
    unit = max(_unit(before_s), _unit(after_s))
    for r in (1.0, 10.0, 0.1, 100.0, 0.01):
        if abs(a - r * b) <= max(unit, _unit(before_s) * abs(r), _unit(after_s)):
            return True
    return False

def _rescale_violations(before, after):
    ta, tb = NUM.findall(before), NUM.findall(after)
    n = min(len(ta), len(tb))
    bad = []
    for i in range(n):
        if not _ratio_ok(ta[i], tb[i]):
            bad.append((i, ta[i], tb[i]))
    if len(ta) != len(tb):
        bad.append((n, "count", "%d vs %d" % (len(ta), len(tb))))
    return bad

def _changed(before, after):
    return not _equal_numbers(before, after)

def _collect_outputs(snap_a, snap_b):
    """Pairs of (rel, text_a, text_b) for files present in both snapshots."""
    rels = sorted(set(snap_a) & set(snap_b))
    return [(rel, snap_a[rel], snap_b[rel]) for rel in rels]

def _seed2(env):
    s1 = str(env.get("PYTHONHASHSEED", "0"))
    return "2" if s1 == "1" else "1"

def _stage_and_run(cc, src, work, env, transform=None, transform_args=()):
    root = cc.stage(src, work)
    if transform:
        for rel in data_files(root):
            transform(os.path.join(root, rel), *transform_args)
    kind, cmds = cc.plan(root)
    if kind == "not-runnable":
        return root, kind, cmds, [], [], {}
    # stamp is not required: we compare snapshots of this copy's after vs first after
    runs, nb_pairs = cc._execute(root, work, kind, cmds, env)
    after = cc.snapshot(root)
    return root, kind, runs, nb_pairs, after

def _clean(path):
    shutil.rmtree(path, ignore_errors=True)
    shutil.rmtree(path + "_executed", ignore_errors=True)

def _info_duplicate(before_txt, after_txt):
    ta, tb = NUM.findall(before_txt), NUM.findall(after_txt)
    na, nb = nums(before_txt), nums(after_txt)
    n = min(len(na), len(nb))
    unchanged = doubled = scaled707 = 0
    for i in range(n):
        b, a = na[i], nb[i]
        if abs(a - b) <= max(1e-9, 1e-6 * abs(b)):
            unchanged += 1
        elif abs(a - 2 * b) <= max(1e-9, 1e-6 * abs(2 * b)):
            doubled += 1
        elif b != 0 and abs(a / b - 0.707) <= 0.02:
            scaled707 += 1
    tot = max(n, 1)
    return {"unchanged": round(unchanged / tot, 4), "doubled": round(doubled / tot, 4),
            "scaled_0.707": round(scaled707 / tot, 4), "n": n}

def attach(res, src, work, env, first_after, first_wall, cc_mod=None):
    """Fill res['metamorphic'] and res['tier']. Verdict stays reproduced."""
    import code_check as cc
    if cc_mod is not None:
        cc = cc_mod
    tests = []
    scan = src if os.path.isdir(src) else work
    inputs = data_files(scan)

    if first_wall > _max_seconds():
        res["metamorphic"] = {"status": "skipped", "why": "first rerun exceeded VERIFY_META_MAX_SECONDS", "tests": []}
        res["tier"] = "reproduced"
        return res

    budget = _max_runs()
    used = 0
    env2 = dict(env)
    env2["PYTHONHASHSEED"] = _seed2(env)

    # 1. plain rerun, different hash seed
    used += 1
    det_work = work.rstrip("/") + "_meta_det"
    try:
        _root, _kind, runs2, _nb, after2 = _stage_and_run(cc, src, det_work, env2)
        failed2 = [r for r in runs2 if r.get("rc") != 0 or r.get("error_cells", 0) > 0]
        if _kind == "not-runnable" or failed2 or not after2:
            res["metamorphic"] = {"status": "skipped", "why": "not deterministic" if False else "determinism rerun failed", "tests": []}
            # only use "not deterministic" when we actually compared and numbers differed
            res["tier"] = "reproduced"
            return res
        pairs = _collect_outputs(first_after, after2)
        if not _all_equal(pairs):
            res["metamorphic"] = {"status": "skipped", "why": "not deterministic", "tests": []}
            res["tier"] = "reproduced"
            return res
    finally:
        _clean(det_work)

    if not inputs:
        res["metamorphic"] = {"status": "not-applicable", "why": "no csv or tsv inputs in data directories", "tests": []}
        res["tier"] = "reproduced"
        return res

    def run_transform(name, fn, args=(), how="equal"):
        nonlocal used
        if used >= budget:
            return {"name": name, "inputs": inputs, "skipped": True, "why": "run budget"}
        used += 1
        w = work.rstrip("/") + "_meta_" + name
        rec = {"name": name, "inputs": inputs, "numbers": 0, "violations": [], "first": []}
        try:
            _root, kind, runs, _nb, after = _stage_and_run(cc, src, w, env2, transform=fn, transform_args=args)
            failed = [r for r in (runs or []) if isinstance(r, dict) and (r.get("rc") != 0 or r.get("error_cells", 0) > 0)]
            if kind == "not-runnable" or failed or not after:
                rec["violations"].append("transform rerun failed")
                rec["first"] = (runs or [kind])[:1]
                return rec
            pairs = _collect_outputs(first_after, after)
            rec["numbers"] = sum(len(nums(b)) for _, b, _ in pairs)
            viol, first = [], []
            for rel, a, b in pairs:
                if how == "equal":
                    if not _equal_numbers(a, b):
                        c = compare(a, b, rtol=1e-6)
                        viol.append(rel)
                        first.extend(c.get("first_mismatches") or [])
                elif how == "multiset":
                    if not _multiset_equal(a, b):
                        viol.append(rel)
                        first.append(rel)
                elif how == "ratio":
                    bad = _rescale_violations(a, b)
                    if bad:
                        viol.append(rel)
                        first.extend(bad[:5])
                elif how == "jitter":
                    if not _changed(a, b):
                        viol.append(rel)
                elif how in ("location", "location_invariant"):
                    rec["location_mode"] = "invariant" if how == "location_invariant" else "intercept"
                    rep = _location_report(a, b, 1.0)
                    rec["n_shifted"] = rec.get("n_shifted", 0) + rep["n_shifted"]
                    rec["n_unchanged"] = rec.get("n_unchanged", 0) + rep["n_unchanged"]
                    if rep["bad"]:
                        viol.append(rel)
                        first.extend(rep["bad"][:5])
                    if _has_intercept_label(a, b):
                        rec["prints_intercept"] = True
            rec["violations"] = viol
            rec["first"] = first[:10]
            if how == "jitter" and pairs and all(not _changed(a, b) for _, a, b in pairs):
                rec["violations"] = [p[0] for p in pairs] or ["(no output change)"]
                rec["why"] = "outputs do not depend on the data"
            if how == "ratio" and viol:
                rec["why"] = "depends on the units of x, needs a human look"
            if how == "equal" and viol:
                rec["why"] = "depends on the order of rows in the data file"
            if how == "multiset" and viol:
                rec["why"] = "depends on column position"
            if how in ("location", "location_invariant"):
                # Invariant mode: a uniform shift of y is expected to leave every
                # printed number unchanged, including a printed intercept of zero.
                if how == "location" and rec.get("prints_intercept") and not rec.get("n_shifted") and not viol:
                    viol.append("(intercept did not move)")
                    rec["violations"] = viol
                if viol and not rec.get("why"):
                    rec["why"] = "a location shift of y was not absorbed by the intercept, needs a human look"
        finally:
            _clean(w)
        return rec

    tests.append(run_transform("row_shuffle", row_shuffle, (0,), "equal"))

    tests.append(run_transform("column_reorder", lambda p: column_reorder(p), (), "multiset"))

    # unit_rescale
    formula = find_formula(scan)
    if not formula:
        tests.append({"name": "unit_rescale", "inputs": inputs, "skipped": True, "why": "no regressor x in a recognised formula"})
    elif takes_log_or_sqrt(scan, formula[1]):
        tests.append({"name": "unit_rescale", "inputs": inputs, "skipped": True, "why": "code takes log or sqrt of %s" % formula[1]})
    else:
        rec = run_transform("unit_rescale", unit_rescale, (formula[1], 10.0), "ratio")
        if rec.get("violations") and not rec.get("why"):
            rec["why"] = "depends on the units of x, needs a human look"
        tests.append(rec)

    # jitter
    def _has_float(rel_root):
        for rel in data_files(rel_root if os.path.isdir(rel_root) else scan):
            base = rel_root if os.path.isdir(rel_root) else scan
            rows = _read(os.path.join(base, rel))
            if len(rows) <= 1:
                continue
            ncol = max((len(r) for r in rows), default=0)
            for j in range(ncol):
                if any(j < len(r) and _is_float_token(r[j]) for r in rows[1:]):
                    return True
        return False

    if not _has_float(scan):
        tests.append({"name": "jitter", "inputs": inputs, "skipped": True, "why": "no float column in inputs"})
    else:
        tests.append(run_transform("jitter", jitter, (0,), "jitter"))

    # y_shift: add 1 to y. For a linear model with an intercept, the intercept
    # moves by 1 and every other reported number stays put. Skip log/sqrt of y,
    # lags, first differences, and growth rates of y, where the relation does not hold.
    # Location-invariant transforms (demean, rank, within-FE) still run the check
    # in invariant mode: unchanged numbers (including a printed intercept of 0)
    # are a pass; unexpected moves are still a violation.
    formula = find_formula(scan)
    if not formula:
        tests.append({"name": "y_shift", "inputs": inputs, "skipped": True, "why": "no outcome y in a recognised formula"})
    elif (takes_log_or_sqrt(scan, formula[0]) or has_lag_of(scan, formula[0])
          or has_diff_of(scan, formula[0]) or has_growth_of(scan, formula[0])):
        tests.append({"name": "y_shift", "inputs": inputs, "skipped": True,
                      "why": "outcome is transformed, lagged, differenced, or a growth rate; location-shift relation does not apply"})
    else:
        invariant = (has_rank_of(scan, formula[0]) or has_demean_of(scan, formula[0])
                     or has_within_of(scan, formula[0]))
        rec = run_transform("y_shift", y_location_shift, (formula[0], 1.0),
                            "location_invariant" if invariant else "location")
        if rec.get("violations") and not rec.get("why"):
            rec["why"] = "a location shift of y was not absorbed by the intercept, needs a human look"
        tests.append(rec)

    # wrong_index_diff: static. Flags a first difference of y after sorting by
    # the regressor x without a panel groupby (the first_diff_by_x fault).
    # Not caught by y_shift or known_truth (any first difference cancels a
    # location shift of y, and the unstandardized slope of Δy on Δx still
    # moves by the planted δ).
    wid = scan_wrong_index_diff(scan, *(formula or (None, None)))
    if wid:
        tests.append({"name": "wrong_index_diff", "inputs": wid, "violations": wid,
                      "why": "first difference of y after sorting by the regressor, needs a human look"})
    else:
        tests.append({"name": "wrong_index_diff", "inputs": [], "skipped": True,
                      "why": "no first difference of y after sorting by the regressor"})

    # lookahead: static, no extra run. Legitimate event-study leads are also flagged
    # (documented limitation) because the tool cannot tell them from a future leak.
    leads = scan_lookahead(scan)
    if leads:
        tests.append({"name": "lookahead", "inputs": leads, "violations": leads,
                      "why": "uses a lead or future shift, needs a human look"})
    else:
        tests.append({"name": "lookahead", "inputs": [], "skipped": True, "why": "no lead or negative shift"})

    # sample restrictions: information only, never changes the tier
    cols = scan_restrictions(scan)
    res["sample_restrictions"] = {"columns": cols, "information": True}
    if cols:
        tests.append({"name": "sample_restriction", "inputs": cols, "information": True,
                      "why": "sample is restricted on: " + ", ".join(cols)})
    # A filter on the outcome is a reason to withhold the top tier, except the
    # usual positivity cut before log/sqrt, which stays information-only.
    if formula and formula[0] in cols:
        if takes_log_or_sqrt(scan, formula[0]) and positivity_only_on(scan, formula[0]):
            pass
        else:
            tests.append({"name": "outcome_filter", "inputs": [formula[0]], "violations": [formula[0]],
                          "why": "sample is filtered on the outcome, needs a human look"})

    # duplicate: information only, if a slot remains
    if used < budget:
        used += 1
        w = work.rstrip("/") + "_meta_duplicate"
        try:
            _root, kind, runs, _nb, after = _stage_and_run(cc, src, w, env2, transform=duplicate_rows)
            info = {"name": "duplicate", "inputs": inputs, "information": True}
            if after:
                pairs = _collect_outputs(first_after, after)
                blob_a = "\n".join(a for _, a, _ in pairs)
                blob_b = "\n".join(b for _, _, b in pairs)
                info["shares"] = _info_duplicate(blob_a, blob_b)
            tests.append(info)
        finally:
            _clean(w)

    ran = [t for t in tests if not t.get("skipped") and not t.get("information")]
    violated = [t for t in ran if t.get("violations")]
    if not ran and not inputs:
        status = "not-applicable"
    elif not ran:
        status = "skipped"
    elif violated:
        status = "failed"
    else:
        status = "passed"
    res["metamorphic"] = {"status": status, "tests": tests}
    res["tier"] = "reproduced+invariant" if status == "passed" else "reproduced"
    return res

def _all_equal(pairs):
    return all(_equal_numbers(a, b) for _, a, b in pairs)
