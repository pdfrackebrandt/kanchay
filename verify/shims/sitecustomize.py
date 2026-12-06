"""Rivendell compatibility shim (labelled in every report that uses it): Python 3.11 removed random.sample() on
sets; older Pythons converted the set with tuple(population). Restore exactly that conversion. Results that depend
on set iteration order (e.g. string hashing) may still differ from the authors' run."""
import random as _r
_orig = _r.Random.sample
def _sample(self, population, k, *a, **kw):
    if isinstance(population, (set, frozenset)): population = tuple(population)
    return _orig(self, population, k, *a, **kw)
_r.Random.sample = _sample
_r.sample = _r._inst.sample

# Compatibility: ignore os.chdir to a path that does not exist (author-machine dirs).
try:
    import os as _riv_os
    if not getattr(_riv_os, "_rivendell_chdir_guarded", False):
        _riv_orig_chdir = _riv_os.chdir
        def _riv_chdir(path):
            try:
                if _riv_os.path.isdir(path):
                    return _riv_orig_chdir(path)
            except (TypeError, OSError):
                pass
            return None
        _riv_os.chdir = _riv_chdir
        _riv_os._rivendell_chdir_guarded = True
except Exception:
    pass
