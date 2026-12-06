
# code-v4infra3 X1 (Python twin): an absolute executable path in subprocess calls / os.system that does not exist here
# is replaced by the tool of the same base name on PATH (shutil.which). Existing and relative commands unchanged.
try:
    import os as _x1o, shutil as _x1s, subprocess as _x1p, shlex as _x1q
    def _x1fix(a):
        try:
            if isinstance(a, (list, tuple)) and a and isinstance(a[0], str):
                f = a[0]
                if (f.startswith("/") or (len(f) > 2 and f[1] == ":")) and not _x1o.path.exists(f):
                    w = _x1s.which(_x1o.path.basename(f.replace("\\", "/")).removesuffix(".exe"))
                    if w:
                        __import__("sys").stderr.write("[v4i3-X1] %s -> %s\n" % (f, w))
                        return [w] + list(a[1:])
            elif isinstance(a, str):
                parts = a.split(None, 1)
                if parts:
                    f = parts[0].strip("\"'")
                    if (f.startswith("/") or (len(f) > 2 and f[1] == ":")) and not _x1o.path.exists(f):
                        w = _x1s.which(_x1o.path.basename(f.replace("\\", "/")).removesuffix(".exe"))
                        if w:
                            __import__("sys").stderr.write("[v4i3-X1] %s -> %s\n" % (f, w))
                            return w + (" " + parts[1] if len(parts) > 1 else "")
        except Exception:
            pass
        return a
    _x1_init = _x1p.Popen.__init__
    def _x1_popen(self, args, *a, **kw):
        return _x1_init(self, _x1fix(args), *a, **kw)
    _x1p.Popen.__init__ = _x1_popen
    _x1_sys = _x1o.system
    _x1o.system = lambda c: _x1_sys(_x1fix(c))
except Exception:
    pass
