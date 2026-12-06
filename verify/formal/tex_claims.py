"""Theorem-like statements from an arXiv LaTeX source. Usage: tex_claims.py SRC_DIR [max_claims]"""
import gzip, io, json, os, re, sys, tarfile

CLAIM_KINDS = ("theorem", "proposition", "lemma", "corollary", "claim", "fact", "observation", "result")
CONTEXT_KINDS = ("definition", "assumption", "condition", "axiom", "hypothesis")
MAX_CLAIMS = 5


def unpack(blob, dest):
    os.makedirs(dest, exist_ok=True)
    try:
        with tarfile.open(fileobj=io.BytesIO(blob)) as t:
            for m in t.getmembers():
                if m.isfile() and not m.name.startswith("/") and ".." not in m.name and m.size < 20_000_000:
                    t.extract(m, dest, filter="data")
        return
    except tarfile.TarError:
        pass
    try:
        data = gzip.decompress(blob)
    except OSError:
        data = blob
    if data[:4] == b"%PDF":
        open(os.path.join(dest, "paper.pdf"), "wb").write(data)
    else:
        open(os.path.join(dest, "main.tex"), "wb").write(data)


def strip_comments(s):
    return re.sub(r"(?<!\\)%.*", "", s)


def read_tex(src):
    texs = {}
    for root, _, fs in os.walk(src):
        for f in fs:
            if f.endswith(".tex"):
                p = os.path.join(root, f)
                texs[os.path.relpath(p, src)] = strip_comments(open(p, errors="ignore").read())
    mains = [k for k, v in texs.items() if "\\documentclass" in v and "\\begin{document}" in v]
    if not mains:
        return ""
    main = sorted(mains, key=lambda k: -len(texs[k]))[0]
    seen = set()

    def expand(name, depth=0):
        seen.add(name)
        text = texs[name]
        base = os.path.dirname(name)

        def sub(m):
            ref = m.group(2).strip()
            for cand in (ref, ref + ".tex", os.path.join(base, ref), os.path.join(base, ref + ".tex")):
                cand = os.path.normpath(cand)
                if cand in texs and cand not in seen and depth < 6:
                    return expand(cand, depth + 1)
            return ""
        return re.sub(r"\\(input|include|subfile)\{([^}]*)\}", sub, text)
    return expand(main)


def macros(tex):
    out = {}
    for m in re.finditer(r"\\(?:re)?newcommand\*?\{?\\([A-Za-z]+)\}?\s*\{", tex):
        i, depth = m.end(), 1
        while i < len(tex) and depth:
            depth += {"{": 1, "}": -1}.get(tex[i], 0); i += 1
        if depth == 0 and len(tex[m.end():i - 1]) < 200:
            out[m.group(1)] = tex[m.end():i - 1]
    for m in re.finditer(r"\\def\\([A-Za-z]+)\{([^{}]{0,200})\}", tex):
        out.setdefault(m.group(1), m.group(2))
    return out


def env_kinds(tex):
    kinds = {}
    for m in re.finditer(r"\\(?:newtheorem|declaretheorem)\*?\{([^}]+)\}(?:\[[^\]]*\])?\{([^}]+)\}", tex):
        kinds[m.group(1).strip()] = m.group(2).strip().lower()
    for m in re.finditer(r"\\newtheorem\*?\{([^}]+)\}\[([^\]]+)\]\{([^}]+)\}", tex):
        kinds[m.group(1).strip()] = m.group(3).strip().lower()
    for k in CLAIM_KINDS + CONTEXT_KINDS:
        kinds.setdefault(k, k)
    return kinds


def _kind(display):
    for k in CLAIM_KINDS + CONTEXT_KINDS:
        if display.startswith(k):
            return k
    return None


def apply_macros(s, mac):
    for _ in range(2):
        s = re.sub(r"\\([A-Za-z]+)(?![A-Za-z])", lambda m: mac[m.group(1)] if m.group(1) in mac and "#" not in mac[m.group(1)] else m.group(0), s)
    return s


def clean(s):
    s = re.sub(r"\\label\{[^}]*\}", "", s)
    s = re.sub(r"\\(cite[tpa]?\w*|ref|eqref|autoref|cref|Cref)\*?(\[[^\]]*\])*\{[^}]*\}", "[ref]", s)
    s = re.sub(r"\b[A-Z][a-zA-Z'\-]+(?:,? (?:and|&) [A-Z][a-zA-Z'\-]+| et al\.?)?,? \(?(?:19|20)\d\d[a-z]?\)?", "[cite]", s)
    return re.sub(r"\s+", " ", s).strip()


def claims(tex, max_claims=MAX_CLAIMS):
    body = tex.split("\\begin{document}", 1)[-1]
    kinds, mac = env_kinds(tex), macros(tex)
    names = "|".join(sorted((re.escape(k) for k in kinds), key=len, reverse=True))
    pat = re.compile(r"\\begin\{(%s)\*?\}(\[[^\]]*\])?(.*?)\\end\{\1\*?\}" % names, re.S)
    out, context, n = [], [], {}
    for m in pat.finditer(body):
        kind = _kind(kinds.get(m.group(1), ""))
        if not kind:
            continue
        text = clean(apply_macros(m.group(3), mac))
        if len(text) < 15:
            continue
        if kind in CONTEXT_KINDS:
            context.append(text[:800])
            continue
        n[kind] = n.get(kind, 0) + 1
        before = clean(apply_macros(re.sub(r"\\begin\{proof\}.*?\\end\{proof\}", " ", body[max(0, m.start() - 4000):m.start()], flags=re.S), mac))[-1500:]
        out.append({"label": "%s %d" % (kind.capitalize(), n[kind]), "title": (m.group(2) or "").strip("[]"),
                    "statement": text[:2500], "context": " || ".join(context[-3:])[:2500], "preceding_text": before})
        if len(out) >= max_claims:
            break
    return out


if __name__ == "__main__":
    print(json.dumps(claims(read_tex(sys.argv[1]), int(sys.argv[2]) if len(sys.argv) > 2 else MAX_CLAIMS), indent=1))
