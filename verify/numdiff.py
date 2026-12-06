"""Compare numbers in two text outputs (orig vs rerun), with tolerance.
Usage: numdiff.py ORIG RERUN [--rtol 1e-6] [--atol 0]  -> JSON summary to stdout."""
import re, sys, json, argparse, difflib
NUM = re.compile(r'(?<![A-Za-z_])-?\d+(?:,\d{3})*(?:\.\d+)?(?:[eE][-+]?\d+)?')
def nums(s): return [float(x.replace(',', '')) for x in NUM.findall(s)]
def _ulp(t):
    """Half a unit in the last printed place of token t (1.66667 -> 5e-6; 2.5e-3 -> 5e-5)."""
    m, _, e = t.replace(',', '').lower().partition('e')
    d = len(m.split('.')[1]) if '.' in m else 0
    return 0.5 * 10 ** (-d + (int(e) if e else 0))

def _close(x, y, sx, sy, rtol, atol):
    return abs(x - y) <= max(atol + rtol * abs(x), max(_ulp(sx), _ulp(sy)) * 1.0001)

class _Tok:
    """Equality uses the numeric tolerance so SequenceMatcher does not treat precision variants as edits."""
    __slots__ = ("s", "v", "rtol", "atol")
    def __init__(self, s, rtol, atol):
        self.s, self.v, self.rtol, self.atol = s, float(s.replace(',', '')), rtol, atol
    def __eq__(self, other):
        return isinstance(other, _Tok) and _close(self.v, other.v, self.s, other.s, self.rtol, self.atol)
    def __hash__(self):
        return 0  # close-but-unequal tokens must not split the eq/hash contract; autojunk is off

def compare(a, b, rtol=1e-6, atol=0.0):
    """Align tokens with SequenceMatcher, then compare. Close numbers (rtol or printed precision) count as equal
    so an extra token does not shift every later pair. Unmatched tokens count as mismatches."""
    ta, tb = NUM.findall(a), NUM.findall(b)
    na, nb = [float(x.replace(',', '')) for x in ta], [float(x.replace(',', '')) for x in tb]
    A = [_Tok(s, rtol, atol) for s in ta]
    B = [_Tok(s, rtol, atol) for s in tb]
    mism = []
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(a=A, b=B, autojunk=False).get_opcodes():
        if tag == "equal":
            continue
        if tag == "replace":
            n = min(i2 - i1, j2 - j1)
            for k in range(n):
                mism.append((i1 + k, na[i1 + k], nb[j1 + k]))
            for k in range(n, i2 - i1):
                mism.append((i1 + k, na[i1 + k], None))
            for k in range(n, j2 - j1):
                mism.append((j1 + k, None, nb[j1 + k]))
        elif tag == "delete":
            for k in range(i1, i2):
                mism.append((k, na[k], None))
        elif tag == "insert":
            for k in range(j1, j2):
                mism.append((k, None, nb[k]))
    return {"n_orig": len(na), "n_rerun": len(nb), "n_compared": min(len(na), len(nb)),
            "n_mismatch": len(mism), "count_equal": len(na) == len(nb),
            "first_mismatches": mism[:10], "all_mismatches": mism}

if __name__ == "__main__":
    p = argparse.ArgumentParser(); p.add_argument("orig"); p.add_argument("rerun")
    p.add_argument("--rtol", type=float, default=1e-6); p.add_argument("--atol", type=float, default=0.0)
    a = p.parse_args()
    print(json.dumps(compare(open(a.orig).read(), open(a.rerun).read(), a.rtol, a.atol)))
