
# code-v4infra4 Y1 (Python twin): opening a RELATIVE path for writing whose folder does not exist creates the folder.
try:
    import builtins as _y1b, io as _y1io, os as _y1o, sys as _y1s
    _y1_prev = _y1b.open
    def _y1_open(file, mode="r", *a, **kw):
        try:
            if isinstance(file, (str, _y1o.PathLike)) and any(c in str(mode) for c in "wax"):
                p = _y1o.fspath(file)
                if isinstance(p, str) and p and not _y1o.path.isabs(p) and "://" not in p:
                    d = _y1o.path.dirname(p)
                    if d and not _y1o.path.isdir(d):
                        _y1o.makedirs(d, exist_ok=True)
                        _y1s.stderr.write("[v4i4-Y1] created %s\n" % d)
        except Exception:
            pass
        return _y1_prev(file, mode, *a, **kw)
    _y1b.open = _y1_open
    _y1io.open = _y1_open
except Exception:
    pass
# pandas checks the parent folder itself before opening: patch pandas.io.common.check_parent_directory once loaded.
try:
    import builtins as _y1b2, os as _y1o2, sys as _y1s2
    _y1_imp = _y1b2.__import__
    def _y1_fix_pandas():
        m = _y1s2.modules.get("pandas.io.common")
        if m is None or getattr(m, "_y1_patched", False) or not hasattr(m, "check_parent_directory"):
            return False
        _orig = m.check_parent_directory
        def _cpd(path):
            p = str(path)
            d = _y1o2.path.dirname(p)
            if d and not _y1o2.path.isabs(p) and not _y1o2.path.isdir(d):
                _y1o2.makedirs(d, exist_ok=True)
                _y1s2.stderr.write("[v4i4-Y1] created %s\n" % d)
            return _orig(path)
        m.check_parent_directory = _cpd
        m._y1_patched = True
        return True
    def _y1_import(name, *a, **kw):
        r = _y1_imp(name, *a, **kw)
        if name.startswith("pandas") and _y1_fix_pandas():
            _y1b2.__import__ = _y1_imp
        return r
    _y1b2.__import__ = _y1_import
except Exception:
    pass
# code-v4infra4 Y5 (from b3 logs, class "package-local Python module not importable"): when a top-level import is not
# found anywhere on sys.path, look for a folder <name>/ with __init__.py (or <name>.py) inside the staged package
# (HOME = sandbox work dir; depth <= 4; virtualenv/site-packages folders skipped) and import it from there. Last finder,
# so it never shadows an installed module.
try:
    import importlib.machinery as _y5m, os as _y5o, sys as _y5s
    class _Y5Finder:
        _seen = {}
        @classmethod
        def find_spec(cls, name, path=None, target=None):
            if path is not None or "." in name:
                return None
            if name in cls._seen:
                d = cls._seen[name]
            else:
                d = None
                base = _y5o.environ.get("HOME") or _y5o.getcwd()
                for root, dirs, files in _y5o.walk(base):
                    depth = root[len(base):].count(_y5o.sep)
                    dirs[:] = sorted(x for x in dirs if not x.startswith(".") and x not in ("site-packages", "__pycache__", "venv", ".venv", "env") and depth < 4)
                    if (name in dirs and _y5o.path.isfile(_y5o.path.join(root, name, "__init__.py"))) or (name + ".py") in files:
                        d = root
                        break
                cls._seen[name] = d
            if not d:
                return None
            spec = _y5m.PathFinder.find_spec(name, [d])
            if spec is not None:
                if d not in _y5s.path:
                    _y5s.path.append(d)
                _y5s.stderr.write("[v4i4-Y5] local module %s from %s\n" % (name, d))
            return spec
    _y5s.meta_path.append(_Y5Finder)
except Exception:
    pass
