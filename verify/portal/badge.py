"""Embeddable SVG badge (shields-style, self-contained, no outside requests)."""
from html import escape
TONE = {"KANCHAY VERIFIED": "#1F7A4D", "PAPER-VERIFIED": "#1D6A7A", "PARTIAL": "#A86A12", "FAILED": "#B3261E",
        "COULD NOT RUN": "#5F6B76", "IN PROGRESS": "#5B3E8E"}


def _w(s):
    return int(sum(7.4 if c.isupper() or c.isdigit() else 6.2 if c != " " else 3.6 for c in s)) + 20


def svg(label):
    left = "Kanchay"; c = TONE.get(label, "#5F6B76"); a, b = _w(left), _w(label); W = a + b
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="22" role="img" aria-label="%s: %s">'
            '<title>%s: %s</title><linearGradient id="g" x2="0" y2="100%%"><stop offset="0" stop-color="#fff" stop-opacity=".08"/>'
            '<stop offset="1" stop-opacity=".08"/></linearGradient><clipPath id="r"><rect width="%d" height="22" rx="4"/></clipPath>'
            '<g clip-path="url(#r)"><rect width="%d" height="22" fill="#18212A"/><rect x="%d" width="%d" height="22" fill="%s"/>'
            '<rect width="%d" height="22" fill="url(#g)"/></g><g fill="#fff" font-family="Inter,Verdana,Helvetica,Arial,sans-serif" '
            'font-size="11" font-weight="600" text-anchor="middle" letter-spacing=".3"><text x="%d" y="15">%s</text>'
            '<text x="%d" y="15">%s</text></g></svg>') % (W, left, escape(label), left, escape(label), W, a, a, b, c, W,
                                                         a // 2, left, a + b // 2, escape(label))
