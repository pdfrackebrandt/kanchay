"""Verbatim quote extractors for official external-set labels.

Patterns are deliberately narrow. A match is only a candidate quote; the
caller must confirm the quote is a substring of the source text and must
not invent wording. If both an error-present and a clean-reproduced
pattern match, the report is ambiguous and unlabeled.
"""
from __future__ import annotations

import re

ERR_PATS = [
    re.compile(r'(we|the replicators|this report|our (?:analysis|reproduction|replication)|i)\b.{0,100}(identified|found|caught|discovered|detected|uncovered).{0,100}coding error', re.I),
    re.compile(r'coding error in the (?:study.?s |original |authors.? |replication )?(?:code|package|script|files|analysis)', re.I),
    re.compile(r'(?:authors|we) acknowledge.{0,80}(?:error|errors) in the (?:code|script|replication|original)', re.I),
    re.compile(r'(?:minor |a )coding error.{0,40}(?:in the|while reproducing)', re.I),
    re.compile(r'error in the (?:original |authors.? )?code', re.I),
    re.compile(r'coding errors were identified', re.I),
    re.compile(r'we record one minor coding error', re.I),
    re.compile(r'we identified a coding error', re.I),
]

CLEAN_PATS = [
    re.compile(r'this (?:study|paper|article) is computationally reproducible', re.I),
    re.compile(r'computationally reproducible using (?:their|the|the authors)', re.I),
    re.compile(r'we (?:successfully )?reproduced (?:the )?(?:main |original |authors.? )?(?:results|findings|estimates|paper)', re.I),
    re.compile(r'we were able to reproduce', re.I),
    re.compile(r'we do not find any coding errors', re.I),
    re.compile(r'did not identify any coding errors', re.I),
    re.compile(r'I found no coding errors', re.I),
    re.compile(r'successfully reproduced.{0,60}(?:main|original|authors|all|the results|the study|key)', re.I),
    re.compile(r'we find no coding errors', re.I),
    re.compile(r'no coding errors were found', re.I),
    re.compile(r'the results are computationally reproducible', re.I),
]

# ReScience / independent-replication articles often use these forms.
# Error-present still requires an error in the downloaded package's code,
# not a mere failure to replicate an original paper.
RESCIENCE_CLEAN_PATS = CLEAN_PATS + [
    re.compile(r'we (?:have )?reproduced the (?:original |main |published )?(?:results|findings|figures|tables)', re.I),
    re.compile(r'we obtain(?:ed)? (?:the )?(?:same|identical|comparable) results', re.I),
    re.compile(r'our results (?:are|were) consistent with the original', re.I),
    re.compile(r'we confirm(?:ed)? the original (?:results|findings|paper)', re.I),
    re.compile(r'the original (?:results|findings) were (?:successfully )?reproduced', re.I),
]
RESCIENCE_ERR_PATS = ERR_PATS + [
    re.compile(r'coding error in (?:our|the published|the replication) (?:code|implementation|package|scripts?)', re.I),
    re.compile(r'(?:bug|error) in (?:our|the) (?:published |replication )?(?:code|implementation|package)', re.I),
]

_CHECKLIST = re.compile(
    r"Raw data provided|Cleaning code provided|Fully Partial|Reproducible from analysis data x",
    re.I,
)
_GENERIC = re.compile(
    r"in the (?:existing )?literature|across (?:many|multiple) (?:papers|studies|articles)|"
    r"coding errors in the literature",
    re.I,
)


def dehyph(t: str) -> str:
    t = re.sub(r"(?m)^\s*\d+\s+", "", t)
    t = re.sub(r"(?<=[A-Za-z])\d{3,4}(?=[A-Za-z])", "", t)
    t = re.sub(r"(\w)-\n\s*", r"\1", t)
    return re.sub(r"\s+", " ", t)


def sentence_around(text: str, start: int, end: int, limit: int = 450) -> str:
    a = max(text.rfind(". ", 0, start), text.rfind(".\n", 0, start))
    a = 0 if a < 0 else a + 2
    dots = [i for i in (text.find(". ", end), text.find(".", end)) if i >= 0]
    b = (min(dots) + 1) if dots else len(text)
    q = text[a:b].strip()
    q = re.sub(r"^\d{2,4}\s+", "", q)
    q = re.sub(r"^.*\bx\s+(?=We\s|I\s|The\s)", "", q)
    if re.search(r"Raw data provided|Cleaning code provided|Fully Partial", q, re.I):
        q = text[max(0, start - 40):min(len(text), end + 180)].strip()
        q = re.sub(r"^\d{2,4}\s+", "", q)
    if len(q) > limit:
        q = text[max(a, start - 80):min(len(text), end + 160)].strip()
        q = re.sub(r"^\d{2,4}\s+", "", q)
    return q


def first_span(pats, text: str):
    hits = []
    for pat in pats:
        for m in pat.finditer(text):
            if _CHECKLIST.search(m.group(0)):
                continue
            hits.append((m.start(), m.end(), m.group(0)))
    hits.sort()
    return hits[0] if hits else None


def classify_quotes(text: str, *, kind: str = "i4r"):
    """Return {verdict, quote} or {verdict: None, reason}.

    ``kind`` is ``i4r`` or ``rescience``. The returned quote is always a
    substring of ``text`` (after the same whitespace-joining used to
    search).
    """
    if kind == "rescience":
        err_pats, clean_pats = RESCIENCE_ERR_PATS, RESCIENCE_CLEAN_PATS
    else:
        err_pats, clean_pats = ERR_PATS, CLEAN_PATS
    body = dehyph(text or "")
    err = first_span(err_pats, body)
    clean = first_span(clean_pats, body)
    if err and clean:
        return {"verdict": None, "quote": None, "reason": "ambiguous"}
    if not err and not clean:
        return {"verdict": None, "quote": None, "reason": "no_quote"}
    span = err or clean
    quote = sentence_around(body, span[0], span[1])
    if not quote or len(quote) < 20:
        return {"verdict": None, "quote": None, "reason": "short_quote"}
    if quote not in body:
        return {"verdict": None, "quote": None, "reason": "quote_not_verbatim"}
    if _GENERIC.search(quote):
        return {"verdict": None, "quote": None, "reason": "generic_literature"}
    # A failure to replicate the original, without an error in the
    # downloaded code, is not error_present.
    if err and re.search(
        r"could not be replicated|unable to reproduce the original|failed to replicate the original",
        quote,
        re.I,
    ) and not re.search(r"coding error|error in (?:our|the) (?:published |replication )?(?:code|implementation|package)", quote, re.I):
        return {"verdict": None, "quote": None, "reason": "unreplicated_original"}
    return {
        "verdict": "error_present" if err else "clean_reproduced",
        "quote": quote,
        "reason": None,
    }
