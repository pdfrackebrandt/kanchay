"""Paper-definition retrieval for formal-v3: finds where the notions a claim uses are introduced in the paper's LaTeX source
(definition-like environments, emphasised first uses, and the macros the claim uses) and returns a bounded excerpt."""
import glob, os, re

TERM = re.compile(r"\\(?:textbf|emph|textit|textsc|mathrm|operatorname|mathcal|mathbb|mathfrak)\{([^{}]{1,60})\}")
ACRO = re.compile(r"(?<![\\\w])([A-Z]{2,8}[a-z]?)(?![\w])")
MACRO_USE = re.compile(r"\\([A-Za-z]+)")
STD = set("""begin end left right frac sum prod int in le ge leq geq neq to mapsto infty cdot cdots ldots dots times subset subseteq supseteq
cup cap setminus emptyset forall exists mid quad qquad text textbf emph textit mathrm mathcal mathbb mathfrak operatorname alpha beta gamma
delta epsilon varepsilon zeta eta theta vartheta iota kappa lambda mu nu xi pi rho sigma tau upsilon phi varphi chi psi omega Gamma Delta
Theta Lambda Xi Pi Sigma Phi Psi Omega max min sup inf lim log exp sqrt hat bar tilde vec dot overline underline mathbf boldsymbol label
ref eqref cite citep citet item enumerate itemize xspace iff implies Rightarrow Leftarrow rightarrow leftarrow Longleftrightarrow
Leftrightarrow langle rangle vert Vert lvert rvert lVert rVert prime partial nabla approx sim simeq equiv propto succ succeq prec preceq
ne not neg lor land vee wedge bigcup bigcap circ ast star dagger ell mathsf texttt displaystyle limits nolimits big Big bigg Bigg
textstyle scriptstyle hspace vspace noindent par newline footnote ensuremath arg argmax argmin det dim ker""".split())
SKIP_ACRO = {"THE", "AND", "FOR", "NOT", "IID", "PDF", "CDF", "LHS", "RHS", "QED"}


def source_text(src_dir):
    """All .tex files of a paper, main-looking file first."""
    fs = sorted(glob.glob(os.path.join(src_dir, "**", "*.tex"), recursive=True))
    fs.sort(key=lambda f: 0 if "\\begin{document}" in open(f, errors="ignore").read() else 1)
    return "\n".join(open(f, errors="ignore").read() for f in fs)


def strip_comments(t):
    return re.sub(r"(?<!\\)%[^\n]*", "", t)


def key_terms(statement):
    terms = []
    for m in TERM.finditer(statement):
        terms.append(m.group(1).strip())
    for m in ACRO.finditer(re.sub(r"\\[A-Za-z]+", " ", statement)):
        if m.group(1) not in SKIP_ACRO:
            terms.append(m.group(1))
    out = []
    for t in terms:
        if len(t) >= 2 and t not in out and not t.isdigit():
            out.append(t)
    return out[:12]


def macros_used(statement, tex):
    names = [n for n in dict.fromkeys(MACRO_USE.findall(statement)) if n not in STD]
    lines = []
    for n in names:
        m = re.search(r"\\(?:re)?newcommand\*?\s*\{?\\%s\}?[^\n]*|\\def\\%s[^\n]*|\\DeclareMathOperator\*?\{\\%s\}[^\n]*" % (n, n, n), tex)
        if m:
            lines.append(m.group(0)[:200])
    return lines


def _paragraph(tex, pos, width=1400):
    a = tex.rfind("\n\n", 0, pos)
    b = tex.find("\n\n", pos)
    a = max(a if a >= 0 else 0, pos - width)
    b = min(b if b >= 0 else len(tex), pos + width)
    return tex[a:b].strip()


DEF_TITLES = re.compile(r"definition|axiom|assumption|condition|notation|model|setup|property|properties", re.I)


def def_envs(preamble):
    names = {"definition", "defn", "assumption", "axiom", "condition", "notation", "setup", "model"}
    for m in re.finditer(r"\\newtheorem\*?\{(\w+)\}(?:\[\w+\])?\{([^{}]*)\}", preamble):
        if DEF_TITLES.search(m.group(2)):
            names.add(m.group(1))
    return names


DEFINING = re.compile(r"\\b(we say|is said|is called|we call|define|denote|for (?:every|all|each|any)|satisf|requires|if and only if)\\b", re.I)


def score(doc, pos, para):
    """How much the text around a term occurrence looks like the place that defines it."""
    near = doc[max(0, pos - 120):pos]
    s = 0
    if re.search(r"\\(textbf|emph|textit|paragraph|item)\b", near):
        s += 2
    s += min(para.count("$"), 12) / 6.0
    s += 1 if DEFINING.search(para) else 0
    s -= 2 if re.search(r"\\cite[tp]?\{", para) else 0
    if re.search(r"\\item\[[^\]]*$", near) or re.search(r"\\textbf\{[^{}]*$", near):
        s += 3
    if doc.rfind("\\begin{proof}", 0, pos) > doc.rfind("\\end{proof}", 0, pos):
        s -= 3
    return s


def aliases(term, preamble):
    out = [term]
    for m in re.finditer(r"\\(?:re)?newcommand\*?\s*\{?\\(\w+)\}?(?:\[\d\])?\s*\{(.*)\}", preamble):
        if re.search(r"(?<![A-Za-z])%s(?![A-Za-z])" % re.escape(term), m.group(2)):
            out.append("\\" + m.group(1))
    return out


def excerpt(src_dir, statement, budget=6000):
    """Returns the definitions excerpt for a claim, or '' when the source is missing or nothing relevant is found."""
    if not src_dir or not os.path.isdir(src_dir):
        return ""
    tex = strip_comments(source_text(src_dir))
    i = tex.find("\\begin{document}")
    preamble, doc = (tex[:i], tex[i:]) if i >= 0 else ("", tex)
    names = def_envs(preamble)
    envre = re.compile(r"\\begin\{(%s)\*?\}(.*?)\\end\{\1\*?\}" % "|".join(map(re.escape, sorted(names))), re.S)
    envs = [(m.start(), m.group(0)) for m in envre.finditer(doc)]
    parts, seen = [], set()
    mac = macros_used(statement, preamble)
    if mac:
        parts.append("Macros:\n" + "\n".join(mac))
    for t in key_terms(statement):
        al = aliases(t, preamble)
        hit = None
        for pos, e in envs:
            if any(re.search(re.escape(a) + r"(?![A-Za-z])", e) for a in al):
                hit = (pos, e[:1500])
                break
        if hit is None:
            best = None
            for a in al:
                for m in re.finditer(re.escape(a) + r"(?![A-Za-z])", doc):
                    para = _paragraph(doc, m.start())
                    sc = score(doc, m.start(), para)
                    if best is None or sc > best[0]:
                        best = (sc, m.start(), para)
            if best:
                hit = (best[1], best[2])
        if hit and hit[0] not in seen and not any(hit[1][:150] in q or q[:150] in hit[1] for q in parts):
            seen.add(hit[0])
            parts.append(hit[1])
    for pos, e in envs:
        if sum(len(p) for p in parts) > budget:
            break
        if pos not in seen and not any(e[:150] in q for q in parts):
            seen.add(pos)
            parts.append(e[:1500])
    out, n = [], 0
    for p in parts:
        if n + len(p) > budget:
            break
        out.append(p)
        n += len(p)
    return "\n\n".join(out)
