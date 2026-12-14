"""Unit tests for R1 (stdlib shadow quarantine) and R2 (nested zips, package_src)."""
import os, shutil, sys, tempfile, zipfile
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(os.path.dirname(HERE)))
import fixes_v5_3 as F, code_check
base = tempfile.mkdtemp(dir="/workspace/repro")
try:
    lib = os.path.join(base, "py"); os.makedirs(os.path.join(lib, "typing-3.7.4.3.dist-info")); os.makedirs(os.path.join(lib, "tabulate-0.9.dist-info"))
    open(os.path.join(lib, "typing.py"), "w").write("raise RuntimeError('shadow')\n"); open(os.path.join(lib, "tabulate.py"), "w").write("x=1\n")
    open(os.path.join(lib, "typing-3.7.4.3.dist-info", "RECORD"), "w").write("typing.py,sha256=x,1\n")
    open(os.path.join(lib, "tabulate-0.9.dist-info", "RECORD"), "w").write("tabulate.py,sha256=x,1\n")
    pkgsrc = os.path.join(base, "work"); os.makedirs(pkgsrc); open(os.path.join(pkgsrc, "code.py"), "w").write("# package file named like stdlib\n")
    log = []; F.quarantine_stdlib_shadows([lib, pkgsrc], log)
    assert not os.path.exists(os.path.join(lib, "typing.py")) and os.path.exists(os.path.join(lib, "tabulate.py")), log
    assert os.path.exists(os.path.join(pkgsrc, "code.py")), "package file touched"
    import subprocess
    r = subprocess.run(["/workspace/repro/pyenv/bin/python", "-c", "import typing, tabulate; print('ok')"], env=dict(PATH=os.environ["PATH"], PYTHONPATH=lib), capture_output=True, text=True)
    assert r.stdout.strip() == "ok", r.stderr
    print("R1 PASS", log)
    d = os.path.join(base, "rec"); os.makedirs(os.path.join(d, "pkg", "secureIT-project"))
    zp = os.path.join(d, "pkg", "secureIT-project", "extendingAPR-v1.0.1.zip")
    with zipfile.ZipFile(zp, "w") as z:
        z.writestr("extendingAPR/main.py", "print(1)\n"); z.writestr("extendingAPR/README.md", "run main.py\n")
    src = F.package_src(d); assert src == zp, src
    root = code_check.stage(os.path.join(d, "pkg"), os.path.join(base, "st")); log = []
    F.unpack_nested(root, code_check.safe_zip, log)
    found = [os.path.join(a, f) for a, _, fs in os.walk(root) for f in fs if f == "main.py"]
    assert found, log
    print("R2 PASS package_src->nested zip; staged dir unpack ->", os.path.relpath(found[0], root))
finally:
    shutil.rmtree(base, ignore_errors=True)
