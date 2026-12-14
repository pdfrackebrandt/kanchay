"""Parse the public ReScience C catalog (BibTeX) into harvest records."""
from __future__ import annotations

import re


def _field(entry: str, name: str) -> str:
    """Extract a BibTeX field, including {braced} and {{double-braced}} values."""
    m = re.search(
        r"(?is)(?<![A-Za-z_])" + re.escape(name) + r"\s*=\s*",
        entry,
    )
    if not m:
        return ""
    rest = entry[m.end():].lstrip()
    if not rest.startswith("{"):
        # unbraced: read until comma or newline
        m2 = re.match(r"([^,\n]+)", rest)
        return (m2.group(1).strip() if m2 else "")
    # consume a balanced brace expression
    depth = 0
    for i, ch in enumerate(rest):
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                val = rest[1:i]
                # unwrap one extra layer of braces if the whole value is wrapped
                val = val.strip()
                if val.startswith("{") and val.endswith("}"):
                    val = val[1:-1].strip()
                return re.sub(r"\s+", " ", val)
    return ""


def _split_entries(text: str) -> list[str]:
    parts = re.split(r"(?i)(?=@article\s*\{)", text or "")
    return [p for p in parts if re.match(r"(?i)@article\s*\{", p)]


def parse_bib(text: str) -> list[dict]:
    """Return catalog records for type=Replication articles."""
    out = []
    for e in _split_entries(text):
        typ = _field(e, "type")
        if typ.strip().lower() != "replication":
            continue
        vol = re.sub(r"\D", "", _field(e, "volume")) or "0"
        issue = re.sub(r"\D", "", _field(e, "number")) or "0"
        pages = _field(e, "pages")
        art = re.sub(r"\D", "", pages) or "0"
        lang = _field(e, "language")
        rec = {
            "id": "rescience_c_%02d_%02d_%02d" % (int(vol or 0), int(issue or 0), int(art or 0)),
            "volume": int(vol or 0),
            "issue": int(issue or 0),
            "article": int(art or 0),
            "title": _field(e, "title"),
            "year": _field(e, "year"),
            "language": lang,
            "type": typ,
            "code_url": _field(e, "code_url"),
            "article_pdf": article_pdf_url(_field(e, "url")),
            "doi": _field(e, "doi"),
        }
        out.append(rec)
    seen = {}
    uniq = []
    for rec in out:
        pid = rec["id"]
        if pid in seen:
            tail = re.sub(r"\W", "", rec.get("doi") or rec.get("title") or "")[-6:] or "x"
            rec = dict(rec)
            rec["id"] = "%s_%s" % (pid, tail.lower())
        seen[rec["id"]] = True
        uniq.append(rec)
    uniq.sort(key=lambda r: r["id"])
    return uniq


def article_pdf_url(url: str) -> str:
    """Turn a catalog article URL into a direct public PDF link when possible."""
    u = (url or "").strip()
    if not u:
        return ""
    m = re.match(
        r"https?://github.com/([^/]+)/([^/]+)/blob/([^/]+)/(.+\.pdf)$",
        u,
        re.I,
    )
    if m:
        return "https://raw.githubusercontent.com/%s/%s/%s/%s" % m.groups()
    return u


def language_is_r_or_python(lang: str) -> bool:
    s = (lang or "").strip()
    low = s.lower()
    if "python" in low:
        return True
    parts = re.split(r"[,;/]| and ", s)
    return any(p.strip() in {"R", "r"} or p.strip().lower() == "r" for p in parts)
