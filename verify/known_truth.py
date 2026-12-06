"""Planted shift of the outcome: for a linear estimator, the coefficient on x must move by δ = sd(y)/sd(x)."""
import csv, glob, math, os, re, shutil, sys

sys.path.insert(0, os.path.dirname(__file__))
from numdiff import NUM, _ulp
import metamorphic as meta

FORMULA = re.compile(
    r"(?:lm|feols|felm|ivreg)\s*\(\s*([A-Za-z_]\w*)\s*~\s*([A-Za-z_]\w*)"
    r"|smf\.ols\s*\(\s*[\"']([A-Za-z_]\w*)\s*~\s*([A-Za-z_]\w*)"
    r"|pf\.feols\s*\(\s*[\"']([A-Za-z_]\w*)\s*~\s*([A-Za-z_]\w*)",
    re.I,
)
DATA_DIR = re.compile(r"/data/|/raw/|/input/|/0_raw/", re.I)
SKIP_SRC = re.compile(r"/data/|/raw/|/input/|/0_raw/|/results/|/output/", re.I)

def _max_seconds():
    return float(os.environ.get("VERIFY_KT_MAX_SECONDS", "900"))

def _sig3(x):
    if x == 0:
        return 0.0
    return float("%0.3g" % x)

def _sd(vals):
    n = len(vals)
    if n < 2:
        return 0.0
    mu = sum(vals) / n
    return (sum((v - mu) ** 2 for v in vals) / (n - 1)) ** 0.5

def _unit(tok):
    return 2.0 * _ulp(tok)

def _delim(path):
    return "\t" if path.lower().endswith(".tsv") else ","

def _read(path):
    with open(path, newline="", encoding="utf-8", errors="ignore") as f:
        return list(csv.reader(f, delimiter=_delim(path)))

def _write(path, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        csv.writer(f, delimiter=_delim(path), lineterminator="\n").writerows(rows)

def _col(header, name):
    for i, h in enumerate(header):
        if h.strip() == name:
            return i
    return None

def _numeric_col(rows, j):
    vals = []
    for r in rows[1:]:
        if j >= len(r) or r[j] == "":
            continue
        try:
            vals.append(float(r[j].replace(",", "")))
        except ValueError:
            return None
    return vals if len(vals) >= 2 else None

def source_text(root):
    texts = []
    for ext in (".py", ".R", ".r", ".jl"):
        for f in glob.glob(root + "/**/*" + ext, recursive=True):
            rel = "/" + os.path.relpath(f, root).replace("\\", "/")
            if SKIP_SRC.search(rel):
                continue
            try:
                texts.append(open(f, errors="ignore").read())
            except OSError:
                pass
    return "\n".join(texts)

def find_formula(root):
    """First y ~ x formula in an entry script or a file it sources. Returns (y, x) or None."""
    m = FORMULA.search(source_text(root))
    if not m:
        return None
    groups = [g for g in m.groups() if g]
    if len(groups) >= 2:
        return groups[0], groups[1]
    return None

def _why_inapplicable(text, y, x):
    """Return a short why if the formula or script is out of scope, else None."""
    # transformed outcome or regressor: log / sqrt of y or x
    trans = re.compile(r"(?:np\.|math\.)?(?:log|log10|ln|sqrt)\s*\(\s*(?:[A-Za-z_]\w*\s*\[\s*[\"']?(?:%s|%s)[\"']?|[\"']?(?:%s|%s)[\"']?)" % (
        re.escape(y), re.escape(x), re.escape(y), re.escape(x)), re.I)
    if trans.search(text) or re.search(r"\b(?:log|log10|ln|sqrt)\s*\(\s*(?:%s|%s)\b" % (re.escape(y), re.escape(x)), text, re.I):
        return "transformed outcome or regressor"
    # a square with no linear term (y ~ x**2 / I(x^2) / x^2 and x not a lone regressor)
    rhs_square = re.search(r"~\s*(?:I\s*\(\s*)?%s\s*(?:\*\*|\\^)\s*2" % re.escape(x), text)
    lone_x = re.search(r"~\s*%s\s*(?:$|[,+|)])" % re.escape(x), text) or re.search(r"~\s*%s\s*$" % re.escape(x), text, re.M)
    # also smf.ols("y ~ x") counts as a linear term
    has_linear_x = bool(re.search(r"~\s*%s\b" % re.escape(x), text)) and not rhs_square
    if rhs_square and not re.search(r"~\s*%s\s*\+" % re.escape(x), text):
        # y ~ x**2 alone
        if not re.search(r"~\s*%s\s*(?:\+|\$)" % re.escape(x), text):
            return "transformed outcome or regressor"
    # lag of y among the regressors
    if re.search(r"(?:lag\s*\(\s*%s\b|L(?:ag)?[._]%s\b|L_%s\b|%s\s*\.shift\s*\()" % (
            re.escape(y), re.escape(y), re.escape(y), re.escape(y)), text, re.I):
        return "lag of y among the regressors"
    # sample filter on y
    if re.search(
        r"(?:subset\s*\([^)]*\b%s\s*[<>=]|filter\s*\(\s*%s\s*[<>=]|\[(?:[A-Za-z_]\w*\s*\[\s*)?[\"']%s[\"'][^\]]*[<>=]|[A-Za-z_]\w*\s*\[\s*[A-Za-z_]\w*\s*\[\s*[\"']%s[\"']\s*\]\s*[<>=])" % (
            re.escape(y), re.escape(y), re.escape(y), re.escape(y)),
        text, re.I,
    ):
        return "sample filter on y"
    return None


def _transform_why(root, y, x):
    """Skip the planted slope-shift when y is a growth rate or a rank."""
    if meta.has_growth_of(root, y):
        return "growth rate or ratio of y"
    if meta.has_rank_of(root, y) or meta.has_rank_of(root, x):
        return "rank transform of y or x"
    return None


def infer_formula_from_outputs(first_after, data_cols):
    """If the script printed a simple regression table (Intercept + one data-column
    term) and the inputs have a y column, treat that as y ~ term.

    Covers packages that report a coefficient on x without writing smf.ols
    in the source (for example, writing a correlation in a regression-style table).
    """
    if not first_after or not data_cols:
        return None
    cols = {c.lower(): c for c in data_cols}
    y = cols.get("y")
    if not y:
        return None
    skip_terms = {
        "n", "r2", "r-squared", "rsq", "intercept", "const", "constant",
        "term", "estimate", "se", "std", "stderr",
    }
    for rel, text in first_after.items():
        if not text:
            continue
        lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
        if not lines:
            continue
        head = [tok.lower() for tok in re.split(r"\s+", lines[0])]
        looks_like_table = (
            "estimate" in head or "coef" in head or "coefficient" in head
            or (len(head) >= 2 and head[0] == "term")
        )
        has_intercept = any(re.match(r"(intercept|const)\b", ln, re.I) for ln in lines)
        if not (looks_like_table and has_intercept):
            continue
        terms = []
        for ln in lines[1:]:
            parts = re.split(r"\s+", ln)
            if not parts:
                continue
            name = parts[0]
            if name.lower() in skip_terms:
                continue
            if name.lower() in cols:
                terms.append(cols[name.lower()])
        if len(terms) == 1:
            return y, terms[0]
    return None


def input_tables(root):
    out = []
    for f in glob.glob(root + "/**/*", recursive=True):
        if not os.path.isfile(f) or not f.lower().endswith((".csv", ".tsv")):
            continue
        rel = os.path.relpath(f, root)
        if DATA_DIR.search("/" + rel.replace("\\", "/")):
            out.append(rel)
    if not out:
        # fall back to any csv/tsv that is not a shipped output
        for f in glob.glob(root + "/**/*", recursive=True):
            if not os.path.isfile(f) or not f.lower().endswith((".csv", ".tsv")):
                continue
            rel = "/" + os.path.relpath(f, root).replace("\\", "/")
            if re.search(r"/results/|/output/", rel, re.I):
                continue
            out.append(os.path.relpath(f, root))
    return sorted(out)

def find_yx_table(root, y, x):
    for rel in input_tables(root):
        path = os.path.join(root, rel)
        rows = _read(path)
        if not rows:
            continue
        jy, jx = _col(rows[0], y), _col(rows[0], x)
        if jy is None or jx is None:
            continue
        yv, xv = _numeric_col(rows, jy), _numeric_col(rows, jx)
        if yv is not None and xv is not None:
            return rel, yv, xv
    return None, None, None

def shift_column(path, y, x, delta):
    rows = _read(path)
    jy, jx = _col(rows[0], y), _col(rows[0], x)
    out = [rows[0]]
    for r in rows[1:]:
        r = list(r)
        try:
            yv = float(r[jy].replace(",", ""))
            xv = float(r[jx].replace(",", ""))
            r[jy] = "%.10g" % (yv + delta * xv)
        except (ValueError, IndexError):
            pass
        out.append(r)
    _write(path, out)

def _matches_delta(before_s, after_s, delta):
    try:
        b, a = float(before_s.replace(",", "")), float(after_s.replace(",", ""))
    except ValueError:
        return False
    if a == b:
        return False  # unchanged tokens are not a recovered shift
    return abs((a - b) - delta) <= max(_unit(before_s), _unit(after_s))

def _shifted_entries(first_after, after2, delta):
    found = []
    for rel in sorted(set(first_after) & set(after2)):
        ta, tb = NUM.findall(first_after[rel]), NUM.findall(after2[rel])
        n = min(len(ta), len(tb))
        for i in range(n):
            if _matches_delta(ta[i], tb[i], delta):
                found.append({"file": rel, "index": i, "before": ta[i], "after": tb[i]})
    return found

def _clean(path):
    shutil.rmtree(path, ignore_errors=True)
    shutil.rmtree(path + "_executed", ignore_errors=True)

def _seed2(env):
    s1 = str((env or {}).get("PYTHONHASHSEED", "0"))
    return "2" if s1 == "1" else "1"

def attach(res, src, work, env, first_after, first_wall, cc_mod=None):
    """Fill res['known_truth']. Does not change res['verdict']."""
    import code_check as cc
    if cc_mod is not None:
        cc = cc_mod
    rec = {"status": "not-applicable"}
    if first_wall > _max_seconds():
        rec.update(status="skipped", why="first rerun exceeded VERIFY_KT_MAX_SECONDS")
        res["known_truth"] = rec
        return res
    scan = src if os.path.isdir(src) else work
    formula = find_formula(scan)
    inferred = False
    if not formula:
        rel0, _, _ = find_yx_table(scan, "y", "x")
        data_cols = []
        if rel0:
            header = _read(os.path.join(scan, rel0))
            data_cols = header[0] if header else []
        elif input_tables(scan):
            header = _read(os.path.join(scan, input_tables(scan)[0]))
            data_cols = header[0] if header else []
        formula = infer_formula_from_outputs(first_after, data_cols)
        inferred = bool(formula)
    if not formula:
        rec["why"] = "no formula found"
        res["known_truth"] = rec
        return res
    y, x = formula
    rec.update(formula="%s ~ %s" % (y, x), y=y, x=x)
    if inferred:
        rec["formula_source"] = "output_table"
    why = _why_inapplicable(source_text(scan), y, x) or _transform_why(scan, y, x)
    if why:
        rec["why"] = why
        res["known_truth"] = rec
        return res
    rel, yv, xv = find_yx_table(scan, y, x)
    if not rel:
        rec["why"] = "no CSV input" if not input_tables(scan) else "y and x are not numeric columns of one csv or tsv input"
        res["known_truth"] = rec
        return res
    sdy, sdx = _sd(yv), _sd(xv)
    if sdx == 0:
        rec["why"] = "sd(x) is 0"
        res["known_truth"] = rec
        return res
    delta = _sig3(sdy / sdx)
    rec["delta"] = delta
    env2 = dict(env or {})
    env2["PYTHONHASHSEED"] = _seed2(env or {})
    kt_work = work.rstrip("/") + "_kt"
    try:
        root2 = cc.stage(src, kt_work)
        # the staged copy may have a single top folder; locate the same relative table
        tables = [p for p in [os.path.join(root2, rel)] if os.path.isfile(p)]
        if not tables:
            # search by basename under data dirs
            for cand in input_tables(root2):
                if os.path.basename(cand) == os.path.basename(rel) or cand == rel:
                    tables = [os.path.join(root2, cand)]
                    break
        if not tables:
            rec.update(status="skipped", why="could not find the input table in the staged copy")
            res["known_truth"] = rec
            return res
        shift_column(tables[0], y, x, delta)
        kind, cmds = cc.plan(root2)
        if kind == "not-runnable":
            rec.update(status="skipped", why="planted-shift rerun was not runnable")
            res["known_truth"] = rec
            return res
        runs, _nb = cc._execute(root2, kt_work, kind, cmds, env2)
        failed = [r for r in runs if r.get("rc") != 0 or r.get("error_cells", 0) > 0]
        after2 = cc.snapshot(root2)
        if failed or not after2:
            rec.update(status="skipped", why="planted-shift rerun failed")
            res["known_truth"] = rec
            return res
        found = _shifted_entries(first_after, after2, delta)
        rec["shifted"] = found
        if found:
            rec["status"] = "recovered"
        else:
            rec["status"] = "not-recovered"
            rec["why"] = "planted effect not recovered; expected for nonlinear models, otherwise needs a human look"
    finally:
        _clean(kt_work)
    res["known_truth"] = rec
    return res
