
# code-v4infra: Python twin of the code-v3 R read-path repair. A relative or author-machine path given to open() for
# reading that does not exist is resolved by a unique path-suffix match inside the package (VERIFY_PKG_ROOT).
# Same rule as v3/rprofile_v3_extra.R: try the longest suffix first; 0 hits -> shorter suffix; >1 hits -> give up.
try:
    import builtins as _riv_b, io as _riv_io, os as _riv_o
    _riv_root = _riv_o.environ.get("VERIFY_PKG_ROOT", "")
    if _riv_root and _riv_o.path.isdir(_riv_root) and not getattr(_riv_b, "_rivendell_open_guarded", False):
        _riv_index = []
        def _riv_find(p):
            if not _riv_index:
                for dp, dn, fn in __import__("os").walk(_riv_root):
                    for n in fn + dn:
                        _riv_index.append(_riv_o.path.relpath(_riv_o.path.join(dp, n), _riv_root).replace("\\", "/"))
            parts = [x for x in str(p).replace("\\", "/").split("/") if x and x not in (".", "..") and not x.endswith(":")]
            for k in range(len(parts)):
                tail = "/".join(parts[k:])
                hit = [f for f in _riv_index if f == tail or f.endswith("/" + tail)]
                if len(hit) == 1:
                    return _riv_o.path.join(_riv_root, hit[0])
                if len(hit) > 1:
                    return None
            return None
        _riv_orig_open = _riv_b.open
        def _riv_open(file, mode="r", *a, **kw):
            try:
                if isinstance(file, (str, _riv_o.PathLike)) and not any(c in str(mode) for c in "wax+") \
                        and not _riv_o.path.exists(file) and "://" not in str(file):
                    h = _riv_find(_riv_o.fspath(file))
                    if h and _riv_o.path.isfile(h):
                        file = h
            except Exception:
                pass
            return _riv_orig_open(file, mode, *a, **kw)
        _riv_b.open = _riv_open
        _riv_io.open = _riv_open
        _riv_b._rivendell_open_guarded = True
except Exception:
    pass
