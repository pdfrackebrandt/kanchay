"""code-v4infra5b: code-v4infra5 (imported unchanged, frozen set 041979783dc7) plus two fixes for defects found on
development package 19568729 during the first held-out launch, before any held-out outcome was read (the aborted
held-out outputs are quarantined unread in lean_eval/runs/heldout_v4i5_aborted_quarantine):
  Z8b PyTorch in deposit-date venvs and the shared cache comes from uv's CPU backend (--torch-backend cpu, also set as
      UV_TORCH_BACKEND for every uv call so a dependency cannot pull CUDA wheels from PyPI). Z8 used unsafe-best-match
      over the CPU index and PyPI, which installed a PyPI CUDA wheel (4.7 GB venv, disk to 1 GB free).
  Z6b the box's apt index is refreshed once per run before the first sysreqs install (Z6 failed with 404s on a stale
      index), and the install is retried once with --fix-missing.
  Disk guard: before a deposit-date venv is built, wait (up to 2 h) for 5600 MiB free; if still short, the venv is
      not built and the case is logged as z8b_disk_skip (listed separately by the scorer, never counted as replicated).
  uv cache per process (parallel lanes never delete each other's cache). UV_TORCH_BACKEND=cpu is process-global:
      any transitive torch dependency resolves to the CPU build; z8b_cuda_dirs audits each venv and the shared cache.
  Review round 3 (EG_LOG.md) conditions: apt update retried up to 3 times and only marked done on rc 0; the
      no-date-cap torch fallback is listed separately as a version departure.
Usage: python3 code_eval_v4i5b.py run MANIFEST OUTDIR [ids...]"""
import os, shutil, subprocess, sys, fcntl, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import code_eval_v4i5 as V5  # noqa: E402
import code_eval, code_check, pkg_install  # noqa: E402

code_eval.VERSION = "code-v4infra5b"
os.environ["UV_TORCH_BACKEND"] = "cpu"
RP = V5.RP
V3 = V5.V3
_apt0 = RP.apt_sysreqs
STATE = {"apt_updated": False}


def _apt(args):
    return subprocess.run(["sudo", "-n", "env", "DEBIAN_FRONTEND=noninteractive", "apt-get"] + args,
                          capture_output=True, text=True, timeout=1800)


def apt_sysreqs(pkg):
    if not STATE["apt_updated"]:
        for i in range(3):
            with open(RP.APTLOG + ".lock", "w") as lk:
                fcntl.flock(lk, fcntl.LOCK_EX)
                r = _apt(["update", "-q"])
                with open(RP.APTLOG, "a") as f:
                    f.write("apt-get update rc=%d\n%s\n" % (r.returncode, (r.stderr or "")[-300:]))
            V5.LOG5.setdefault("z6b_apt_update_rc", []).append(r.returncode)
            if r.returncode == 0:
                STATE["apt_updated"] = True
                break
            time.sleep(30)
    res = _apt0(pkg)
    if res.get("rc") not in (None, 0) and res.get("debs"):
        with open(RP.APTLOG + ".lock", "w") as lk:
            fcntl.flock(lk, fcntl.LOCK_EX)
            r = _apt(["install", "-y", "-q", "--no-install-recommends", "--fix-missing"] + res["debs"])
            with open(RP.APTLOG, "a") as f:
                f.write("%s retry --fix-missing rc=%d\n%s\n" % (pkg, r.returncode, (r.stdout or "")[-800:] + (r.stderr or "")[-300:]))
        res = dict(res, rc_retry=r.returncode)
    return res


RP.apt_sysreqs = apt_sysreqs


def _cuda(site):
    return sorted(d for d in os.listdir(site) if d.startswith(("nvidia", "triton"))) if os.path.isdir(site) else []


def install_py(pkgs, timeout=1200):
    t = sorted(p for p in pkgs if p in V5.TORCH and not pkg_install._py_installed(p))
    if t:
        pkg_install.PY_LIB.mkdir(parents=True, exist_ok=True)
        r = subprocess.run(["uv", "pip", "install", "-q", "--python", pkg_install._py(), "--target", str(pkg_install.PY_LIB),
                            "--torch-backend", "cpu"] + t, capture_output=True, text=True, timeout=timeout)
        V5.LOG5["z8b_torch_cpu"] = {"pkgs": t, "rc": r.returncode, "tail": (r.stderr or "")[-200:] if r.returncode else ""}
    out = V5._ipy(pkgs, timeout)
    V5.LOG5["z8b_cuda_dirs_cache"] = _cuda(str(pkg_install.PY_LIB))
    return out


pkg_install.install_py = install_py


def _site(py):
    r = subprocess.run([py, "-c", "import sysconfig;print(sysconfig.get_paths()['purelib'])"], capture_output=True, text=True)
    return r.stdout.strip()


def build_py(date, pkgs):
    free = shutil.disk_usage("/").free // 2 ** 20
    t0 = time.time()
    while free < 5600 and time.time() - t0 < 7200:
        time.sleep(60)
        free = shutil.disk_usage("/").free // 2 ** 20
    if free < 5600:
        V5.LOG5["z8b_disk_skip"] = {"date": date, "free_mb": free}
        return None, {"date": date, "skipped": "z8b_disk_skip free_mb=%d < 5600" % free, "installed": [], "failed": []}
    if time.time() - t0 > 60:
        V5.LOG5["z8b_disk_wait_s"] = int(time.time() - t0)
    t = sorted({p for p in pkgs if p in V5.TORCH})
    py, log = V5._bp(date, [p for p in pkgs if p not in V5.TORCH])
    if py and t:
        uvc = os.path.join(V3.X2.X2, "uvcache_%d" % os.getpid())
        env = dict(os.environ, UV_PYTHON_INSTALL_DIR=V3.X2.UVPY, UV_CACHE_DIR=uvc)
        base = ["uv", "pip", "install", "-q", "--python", py, "--torch-backend", "cpu"]
        r = subprocess.run(base + ["--exclude-newer", date + "T23:59:59Z"] + t, capture_output=True, text=True, env=env, timeout=1800)
        if r.returncode != 0:
            r = subprocess.run(base + t, capture_output=True, text=True, env=env, timeout=1800)
            log["z8_torch_no_date_cap"] = True
        log["z8b_torch_cpu"] = {"pkgs": t, "rc": r.returncode, "tail": (r.stderr or "")[-200:] if r.returncode else ""}
        subprocess.run(["rm", "-rf", uvc])
        if log.get("z8_torch_no_date_cap"):
            V5.LOG5["z8b_torch_no_date_cap"] = True
    if py:
        log["z8b_cuda_dirs"] = _cuda(_site(py))
    return py, log


V3.X2.build_py = build_py

if __name__ == "__main__":
    code_eval.run(sys.argv[2], sys.argv[3], sys.argv[4:])
