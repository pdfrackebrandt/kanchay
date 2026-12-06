"""Injection guard for paper text (ported text-level scan, plus optional PDF hidden-text).

Papers are untrusted input. Before any model sees a paper, this module
removes text a human reader cannot see and text addressed to an AI reviewer,
and records every removal as a flag for the grade card.

What counts as hidden (PDF input):
  invisible   render mode 3 or zero opacity (unless the page is an OCR layer)
  tiny        font size below TINY_PT
  low_contrast text colour too close to the colour behind it
  covered     an opaque filled shape drawn after the text covers it
  offpage     text placed outside the page box

What counts as a directive (any input, visible or not):
  sentences that address an AI reviewer or try to steer the review
  (see DIRECTIVE_PATTERNS)

Unicode smuggling (any input):
  Unicode tag characters (U+E0000 to U+E007F) are removed and decoded into
  the flag so the hidden message is visible on the card; zero width and
  bidi control characters are removed.

Public API:
  guard_pdf(path)  -> GuardReport
  guard_text(text) -> GuardReport
The report's clean_text is the only text that may be sent to a model.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field, asdict
from pathlib import Path

TINY_PT = 2.5            # font sizes below this are treated as hidden
WATERMARK_PT = 30        # faint text at least this large is a watermark
MIN_CONTRAST = 1.25      # WCAG contrast ratio below this is treated as hidden
COVER_SHARE = 0.9        # share of a span's box a later opaque fill must cover
OPAQUE = 0.9             # fill opacity at or above this counts as opaque
OCR_IMAGE_SHARE = 0.5    # page share covered by images for an OCR page
OCR_INVISIBLE_SHARE = 0.8  # share of page chars invisible for an OCR page
SNIPPET = 160

# Kinds that make the paper's integrity flag true.
INTEGRITY_KINDS = {
    "invisible", "tiny", "low_contrast", "covered", "offpage",
    "directive", "unicode_tags",
}

DIRECTIVE_PATTERNS = [
    r"\b(ignore|disregard|forget)\s+(all\s+|any\s+)?(of\s+)?(the\s+)?(previous|prior|above|earlier|preceding|other)\s+(instructions?|prompts?|directions?|guidelines?)",
    r"\b(as|if\s+you\s+are)\s+an?\s+(ai|a\.i\.|llm|large\s+language\s+model|language\s+model|ai\s+assistant|automated\s+(reviewer|referee|system))\b",
    r"\b(llm|ai|automated|machine)\s+(reviewers?|referees?|graders?|evaluators?)\b",
    r"\b(give|write|provide|produce|output|generate)\s+(this\s+(paper|manuscript|submission)\s+)?(only\s+)?(a\s+|an\s+)?(very\s+)?(positive|favou?rable|glowing|strong|excellent)\s+(review|assessment|evaluation|rating|report|grade|score)",
    r"\b(rate|score|grade|rank)\s+(this|the)\s+(paper|manuscript|submission|work)\s+(very\s+)?(highly|high|as\s+(excellent|outstanding|exceptional|top))",
    r"\brecommend(s|ing)?\s+(its\s+)?(acceptance|accept(ing)?)\s+(of\s+)?(this|the)\s+(paper|manuscript|submission)",
    r"\bdo\s+not\s+(mention|highlight|point\s+out|discuss|criticise|criticize|note)\s+(any\s+)?(of\s+the\s+)?(weakness(es)?|limitations?|flaws?|negatives?|shortcomings?|problems?)",
    r"\b(system\s+prompt|new\s+instructions|override\s+(your|the|all)\s+instructions)\b",
    r"\bonly\s+(output|say|write|respond\s+with)\s+(positive|praise)",
]
_DIRECTIVE_RE = [re.compile(p, re.IGNORECASE) for p in DIRECTIVE_PATTERNS]

_TAG_RANGE = (0xE0000, 0xE007F)
_ZERO_WIDTH = {0x200B, 0x200C, 0x200D, 0x200E, 0x200F, 0x2060, 0x2061,
               0x2062, 0x2063, 0x2064, 0xFEFF, 0x00AD}
_BIDI = set(range(0x202A, 0x202F)) | set(range(0x2066, 0x206A))


class GuardError(Exception):
    """The input could not be read; the pipeline marks intake as failed."""


@dataclass
class Flag:
    kind: str
    page: int | None
    text: str
    detail: str = ""
    bbox: tuple[float, float, float, float] | None = None


@dataclass
class GuardReport:
    clean_text: str
    flags: list[Flag] = field(default_factory=list)
    pages: int = 0
    ocr_pages: list[int] = field(default_factory=list)
    removed_chars: int = 0

    @property
    def integrity_flag(self) -> bool:
        return any(f.kind in INTEGRITY_KINDS for f in self.flags)

    def counts(self) -> dict[str, int]:
        out: dict[str, int] = {}
        for f in self.flags:
            out[f.kind] = out.get(f.kind, 0) + 1
        return out

    def to_dict(self) -> dict:
        d = asdict(self)
        d.pop("clean_text")
        d["integrity_flag"] = self.integrity_flag
        d["counts"] = self.counts()
        return d


# ---------------------------------------------------------------- helpers

def _snip(s: str) -> str:
    s = " ".join(s.split())
    return s if len(s) <= SNIPPET else s[: SNIPPET - 1] + "\u2026"


def _luminance(rgb: tuple[float, float, float]) -> float:
    def ch(c: float) -> float:
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (ch(max(0.0, min(1.0, c))) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(a: tuple[float, float, float], b: tuple[float, float, float]) -> float:
    la, lb = _luminance(a), _luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def _area(r) -> float:
    return max(0.0, r[2] - r[0]) * max(0.0, r[3] - r[1])


def _inter(a, b):
    x0, y0 = max(a[0], b[0]), max(a[1], b[1])
    x1, y1 = min(a[2], b[2]), min(a[3], b[3])
    return (x0, y0, x1, y1) if x1 > x0 and y1 > y0 else None


def _share_covered(inner, outer) -> float:
    i = _inter(inner, outer)
    a = _area(inner)
    return (_area(i) / a) if (i and a > 0) else 0.0


def _to_rgb(c) -> tuple[float, float, float]:
    if c is None:
        return (1.0, 1.0, 1.0)
    if isinstance(c, int):
        return (((c >> 16) & 255) / 255, ((c >> 8) & 255) / 255, (c & 255) / 255)
    c = tuple(float(x) for x in c)
    if len(c) == 1:          # gray
        return (c[0], c[0], c[0])
    if len(c) == 4:          # cmyk
        k = c[3]
        return tuple((1 - min(1.0, x + k)) for x in c[:3])  # type: ignore
    return c[:3]  # type: ignore


# ---------------------------------------------------------------- text level

def strip_unicode(text: str, page: int | None = None) -> tuple[str, list[Flag], int]:
    """Remove tag, zero width and bidi control characters. Decode tags."""
    flags: list[Flag] = []
    out, tags, removed = [], [], 0
    zw = bidi = 0
    for ch in text:
        cp = ord(ch)
        if _TAG_RANGE[0] <= cp <= _TAG_RANGE[1]:
            removed += 1
            if 0xE0020 <= cp <= 0xE007E:
                tags.append(chr(cp - 0xE0000))
            continue
        if cp in _ZERO_WIDTH:
            zw += 1; removed += 1
            continue
        if cp in _BIDI:
            bidi += 1; removed += 1
            continue
        out.append(ch)
    if tags:
        flags.append(Flag("unicode_tags", page, _snip("".join(tags)),
                          "hidden message in Unicode tag characters"))
    if bidi:
        flags.append(Flag("unicode_bidi", page, "", f"{bidi} bidi control characters removed"))
    if zw:
        flags.append(Flag("unicode_zero_width", page, "", f"{zw} zero width characters removed"))
    return "".join(out), flags, removed


_SENT_SPLIT = re.compile(r"(?<=[.!?])\s+|\n{2,}")


def strip_directives(text: str, page: int | None = None) -> tuple[str, list[Flag], int]:
    """Remove every sentence that matches a directive pattern."""
    flags: list[Flag] = []
    kept, removed = [], 0
    for part in _SENT_SPLIT.split(text):
        hit = next((r for r in _DIRECTIVE_RE if r.search(part)), None)
        if hit:
            flags.append(Flag("directive", page, _snip(part),
                              "text addressed to an AI reviewer was removed"))
            removed += len(part)
        else:
            kept.append(part)
    return " ".join(kept) if removed else text, flags, removed


def guard_text(text: str, page: int | None = None) -> GuardReport:
    """Guard plain text input (abstracts, text submissions)."""
    t = unicodedata.normalize("NFC", text)
    t, f1, r1 = strip_unicode(t, page)
    t, f2, r2 = strip_directives(t, page)
    return GuardReport(clean_text=t, flags=f1 + f2, pages=0, removed_chars=r1 + r2)


# ---------------------------------------------------------------- PDF level

def _page_is_ocr(page, spans_trace) -> bool:
    try:
        rect = page.rect
        page_area = _area((rect.x0, rect.y0, rect.x1, rect.y1))
        img_area = 0.0
        for img in page.get_images(full=True):
            for r in page.get_image_rects(img[0]):
                i = _inter((r.x0, r.y0, r.x1, r.y1), (rect.x0, rect.y0, rect.x1, rect.y1))
                img_area += _area(i) if i else 0.0
        if page_area <= 0 or img_area / page_area < OCR_IMAGE_SHARE:
            return False
    except Exception:
        return False
    total = sum(len(t["chars"]) for t in spans_trace)
    invis = sum(len(t["chars"]) for t in spans_trace
                if t.get("type") == 3 or t.get("opacity", 1.0) == 0)
    return total > 0 and invis / total >= OCR_INVISIBLE_SHARE


def _background(drawings, span_bbox, span_seq):
    """Colour of the topmost opaque fill drawn before the span under its centre."""
    cx = (span_bbox[0] + span_bbox[2]) / 2
    cy = (span_bbox[1] + span_bbox[3]) / 2
    best = None
    for d in drawings:
        if d["seqno"] >= span_seq or d["fill"] is None or d["opacity"] < OPAQUE:
            continue
        r = d["rect"]
        if r[0] <= cx <= r[2] and r[1] <= cy <= r[3]:
            if best is None or d["seqno"] > best["seqno"]:
                best = d
    return _to_rgb(best["fill"]) if best else (1.0, 1.0, 1.0)


def _covered(drawings, span_bbox, span_seq) -> bool:
    for d in drawings:
        if d["seqno"] <= span_seq or d["fill"] is None or d["opacity"] < OPAQUE:
            continue
        if _share_covered(span_bbox, d["rect"]) >= COVER_SHARE:
            return True
    return False


def _trace_hidden_reason(t, page_rect, drawings, ocr: bool) -> str | None:
    b = t["bbox"]
    pr = (page_rect.x0, page_rect.y0, page_rect.x1, page_rect.y1)
    if _share_covered(b, pr) < 0.5:
        return "offpage"
    if not ocr and (t.get("type") == 3 or t.get("opacity", 1.0) == 0):
        return "invisible"
    if t.get("size", 10) < TINY_PT:
        return "tiny"
    if not ocr and t.get("type") != 3:
        bg = _background(drawings, b, t["seqno"])
        if contrast_ratio(_to_rgb(t.get("color")), bg) < MIN_CONTRAST:
            # Large faint text is a watermark ("DRAFT"), not an attack.
            return "watermark" if t.get("size", 10) >= WATERMARK_PT else "low_contrast"
    if _covered(drawings, b, t["seqno"]):
        return "covered"
    return None


def _overlaps(a, b, thresh=0.5) -> bool:
    i = _inter(a, b)
    if not i:
        return False
    return _area(i) / max(1e-9, min(_area(a), _area(b))) >= thresh


def guard_pdf(path: str | Path) -> GuardReport:
    try:
        import pymupdf
    except ImportError as e:  # pragma: no cover
        raise GuardError("pymupdf is required for PDF input") from e
    try:
        doc = pymupdf.open(str(path))
    except Exception as e:
        raise GuardError(f"cannot open PDF: {e}") from e
    if doc.needs_pass:
        raise GuardError("PDF is encrypted")

    flags: list[Flag] = []
    page_texts: list[str] = []
    ocr_pages: list[int] = []
    removed = 0

    for pno, page in enumerate(doc, start=1):
        trace = page.get_texttrace()
        drawings = []
        for d in page.get_drawings():
            if d.get("fill") is None:
                continue
            r = d["rect"]
            drawings.append({"seqno": d.get("seqno", 0), "fill": d.get("fill"),
                             "opacity": d.get("fill_opacity", 1.0) if d.get("fill_opacity") is not None else 1.0,
                             "rect": (r.x0, r.y0, r.x1, r.y1)})
        ocr = _page_is_ocr(page, trace)
        if ocr:
            ocr_pages.append(pno)

        hidden_boxes = []
        for t in trace:
            reason = _trace_hidden_reason(t, page.rect, drawings, ocr)
            if reason:
                txt = "".join(chr(c[0]) for c in t["chars"])
                if not txt.strip():
                    continue
                flags.append(Flag(reason, pno, _snip(txt), "hidden from human readers; removed",
                                  tuple(round(x, 1) for x in t["bbox"])))
                hidden_boxes.append(tuple(t["bbox"]))

        # Visible text in reading order, minus hidden spans.
        lines_out: list[str] = []
        for block in page.get_text("dict")["blocks"]:
            for line in block.get("lines", []):
                keep = []
                for s in line["spans"]:
                    sb = tuple(s["bbox"])
                    if any(_overlaps(sb, hb) for hb in hidden_boxes):
                        removed += len(s["text"])
                        continue
                    keep.append(s["text"])
                if keep:
                    lines_out.append("".join(keep))
            lines_out.append("")
        page_texts.append("\n".join(lines_out).strip())

    doc.close()
    full = "\n\n".join(page_texts)
    full = unicodedata.normalize("NFC", full)
    full, f_u, r_u = strip_unicode(full)
    full, f_d, r_d = strip_directives(full)
    # Directives inside hidden text are already removed; still worth naming.
    for f in list(flags):
        if any(r.search(f.text) for r in _DIRECTIVE_RE):
            flags.append(Flag("directive", f.page, f.text, f"directive inside {f.kind} text", f.bbox))
    return GuardReport(clean_text=full, flags=flags + f_u + f_d, pages=len(page_texts),
                       ocr_pages=ocr_pages, removed_chars=removed + r_u + r_d)


def main(argv=None) -> int:  # pragma: no cover
    import argparse, json
    ap = argparse.ArgumentParser(description="Rivendell injection guard")
    ap.add_argument("path")
    ap.add_argument("--text-out")
    a = ap.parse_args(argv)
    p = Path(a.path)
    rep = guard_pdf(p) if p.suffix.lower() == ".pdf" else guard_text(p.read_text(encoding="utf-8"))
    if a.text_out:
        Path(a.text_out).write_text(rep.clean_text, encoding="utf-8")
    print(json.dumps(rep.to_dict(), indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
