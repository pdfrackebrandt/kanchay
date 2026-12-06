"""Free-model client. Backends: local Ollama (default), optional local selfhost,
OpenRouter ':free' models, or OpenCode Zen free models.
VERIFY_LLM=ollama:qwen2.5-coder:7b-instruct | selfhost | selfhost:<model> | openrouter:<model>:free | zen:<model>-free
OpenRouter key is read from VERIFY_OR_KEYFILE and never printed or logged.
Selfhost (OpenAI-compat, local, free) reads SELFHOST_BASE_URL / SELFHOST_API_KEY /
SELFHOST_MODEL from the environment. A box-only env file may fill them in
(SELFHOST_ENV_FILE, default /work/jobs/selfhost.env) and is never committed.
If those vars are missing or the host is down, the lane is skipped quietly.
"""
import json, os, re, sys, urllib.request, urllib.error

SPEC = os.environ.get("VERIFY_LLM", "ollama:qwen2.5-coder:7b-instruct")

def blind(text, names=()):
    text = re.sub(r"https?://\S+|www\.\S+", "<url>", text)
    text = re.sub(r"\S+@\S+\.\w+", "<email>", text)
    text = re.sub(r"(/[\w.\-]+){2,}", "<path>", text)
    for n in sorted(set(names), key=len, reverse=True):
        if len(n) > 2:
            text = re.sub(r"\b%s\b" % re.escape(n), "<name>", text)
    return text

ZEN_FREE = {"big-pickle"}  # Zen free models without a -free suffix
# "selfhost" is skipped quietly when its env is unset, so it can lead the default fallback.
FALLBACK = os.environ.get("VERIFY_LLM_FALLBACK", "selfhost,ollama:qwen2.5:7b-instruct,ollama:llama3.2:3b")
LAST = {"model": None, "errors": []}
DEFAULT_SELFHOST_ENV_FILE = "/work/jobs/selfhost.env"
DEFAULT_OLLAMA_URL = "http://localhost:11434"
# base_url -> set of names from GET /api/tags (empty = down or none listed)
_OLLAMA_TAGS = {}
_OLLAMA_SKIP_LOGGED = set()


class OllamaUnavailable(RuntimeError):
    """The requested local model is not in /api/tags; do not generate or retry."""

    def __init__(self, model=""):
        self.model = model
        super().__init__("unavailable")


def ollama_base_url():
    return os.environ.get("OLLAMA_URL", DEFAULT_OLLAMA_URL).rstrip("/")


def clear_ollama_cache():
    """Drop the per-process tags cache (tests)."""
    _OLLAMA_TAGS.clear()
    _OLLAMA_SKIP_LOGGED.clear()


def _ollama_candidates(model):
    wanted = (model or "").strip()
    if not wanted:
        return set()
    return {wanted} if ":" in wanted else {wanted, "%s:latest" % wanted}


def ollama_listed_names(base_url=None, timeout=2):
    url = (base_url or ollama_base_url()).rstrip("/")
    if url in _OLLAMA_TAGS:
        return _OLLAMA_TAGS[url]
    names = set()
    try:
        req = urllib.request.Request(url + "/api/tags")
        raw = urllib.request.urlopen(req, timeout=timeout).read()
        listing = json.loads(raw)
        entries = listing.get("models") if isinstance(listing, dict) else None
        if isinstance(entries, list):
            for entry in entries:
                if not isinstance(entry, dict):
                    continue
                name = str(entry.get("name") or entry.get("model") or "").strip()
                if name:
                    names.add(name)
    except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, OSError, ValueError):
        names = set()
    _OLLAMA_TAGS[url] = names
    return names


def ollama_model_available(model, base_url=None, timeout=2):
    return bool(_ollama_candidates(model) & ollama_listed_names(base_url, timeout))


def _log_ollama_skip(model, base_url=None):
    url = (base_url or ollama_base_url()).rstrip("/")
    key = (url, (model or "").strip())
    if key in _OLLAMA_SKIP_LOGGED:
        return
    _OLLAMA_SKIP_LOGGED.add(key)
    print("ollama model %r not listed; skipping" % model, file=sys.stderr)


def _is_ollama(spec):
    return isinstance(spec, str) and spec.startswith("ollama:")


def _ollama_model(spec):
    return spec.split(":", 1)[1] if _is_ollama(spec) else ""


DEFAULT_SELFHOST_MODEL = "qwen3.8-27b"
_THINK_RE = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)

def strip_reasoning(text):
    s = _THINK_RE.sub("", text or "")
    s = re.sub(r"</?think>", "", s, flags=re.I)
    return s.strip()

def load_selfhost_env(path=None):
    raw = path if path is not None else os.environ.get("SELFHOST_ENV_FILE") or DEFAULT_SELFHOST_ENV_FILE
    if not os.path.isfile(raw):
        return
    try:
        body = open(raw, encoding="utf-8").read()
    except OSError:
        return
    for line in body.splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        if s.startswith("export "):
            s = s[7:].strip()
        if "=" not in s:
            continue
        key, val = s.split("=", 1)
        key, val = key.strip(), val.strip().strip("'").strip('"')
        if key.startswith("SELFHOST_") and key not in os.environ:
            os.environ[key] = val

def selfhost_config():
    url = (os.environ.get("SELFHOST_BASE_URL") or "").strip()
    key = (os.environ.get("SELFHOST_API_KEY") or "").strip()
    model = (os.environ.get("SELFHOST_MODEL") or DEFAULT_SELFHOST_MODEL).strip()
    if not url or not key or not model:
        return None
    return {"base_url": url.rstrip("/"), "api_key": key, "model": model}

def selfhost_configured():
    return selfhost_config() is not None

def selfhost_spec():
    cfg = selfhost_config()
    return None if cfg is None else "selfhost:" + cfg["model"]

def _is_selfhost(spec):
    return spec == "selfhost" or spec.startswith("selfhost:")

def _review_chain():
    """SPEC then fallbacks. Prefer selfhost over default 7B Ollama when it is configured
    and VERIFY_LLM is not pinned; a listed selfhost entry is skipped if unset."""
    load_selfhost_env()
    items = []
    p = selfhost_spec()
    if p and "VERIFY_LLM" not in os.environ:
        items.append(p)
    for m in [SPEC] + [x.strip() for x in FALLBACK.split(",") if x.strip()]:
        if _is_selfhost(m):
            if not p or p in items:
                continue
            items.append(p)
            continue
        if m and m not in items:
            items.append(m)
    return items


def _open_with_slot(fn, timeout, long=False):
    """Hold one shared lane slot (hard cap 8, reserve=0 so a review can use the reserved seat)."""
    try:
        import sys
        repo = os.environ.get("ECC_REPO", "/work/jobs/repo")
        if repo not in sys.path:
            sys.path.append(repo)
        from ops import selfhost_slot as ps
    except Exception:
        return fn()
    try:
        with ps.slot(timeout=max(1.0, float(timeout)), long=bool(long), reserve=0, scale=False):
            return fn()
    except Exception as e:
        if e.__class__.__name__ == "SlotTimeout":
            raise RuntimeError("selfhost slot timeout") from e
        raise


def ask(prompt, temperature=0.0, timeout=1200, long=None):
    """Try the configured model, then free fallbacks (local selfhost, then Ollama). Raises only if every backend fails.

    long=True forces the shared long-context limiter slot (Stata translation).
    long=None leaves the decision to the limiter's is_long(prompt).
    """
    chain = _review_chain()
    errs = []
    for spec in dict.fromkeys(chain):
        for attempt in range(2):
            try:
                r = _ask1(spec, prompt, temperature, timeout, long=long); LAST["model"] = spec; LAST["errors"] = errs; return r
            except SystemExit: raise
            except OllamaUnavailable:
                _log_ollama_skip(_ollama_model(spec))
                errs.append(f"{spec}: unavailable")
                break  # no retry, no sleep
            except Exception as e:
                errs.append(f"{spec}: {type(e).__name__}")
                if "HTTP Error 4" in str(e) and "429" not in str(e): break
                import time; time.sleep(2 * (attempt + 1))
    raise RuntimeError("no free model answered: " + "; ".join(errs))

def _ask1(spec, prompt, temperature=0.0, timeout=1200, long=None):
    if _is_selfhost(spec):
        load_selfhost_env()
        cfg = selfhost_config()
        if not cfg:
            raise RuntimeError("selfhost not configured")
        model = spec.split(":", 1)[1] if ":" in spec and spec.split(":", 1)[1] else cfg["model"]
        reserved = int(os.environ.get("VERIFY_LLM_MAX_TOKENS", os.environ.get("SELFHOST_MAX_TOKENS", "2048")))
        long_flag = False
        try:
            import sys as _sys
            repo = os.environ.get("ECC_REPO", "/work/jobs/repo")
            if repo not in _sys.path:
                _sys.path.append(repo)
            from ops import selfhost_slot as ps
            ps.load_env()
            prompt = ps.truncate_to_ctx(prompt, reserved_out=reserved)
            long_flag = True if long is True else (False if long is False else ps.is_long(prompt))
        except Exception:
            long_flag = bool(long)
        long = long_flag
        body = {"model": model, "temperature": temperature,
                "max_tokens": reserved,
                "messages": [{"role": "user", "content": prompt}]}
        base = cfg["base_url"].rstrip("/")
        endpoint = base if base.endswith("/chat/completions") else base + "/chat/completions"
        req = urllib.request.Request(endpoint, json.dumps(body).encode(),
                                     {"Content-Type": "application/json", "Authorization": "Bearer " + cfg["api_key"]})
        try:
            raw = _open_with_slot(lambda: urllib.request.urlopen(req, timeout=timeout).read(), timeout, long=long)
        except RuntimeError:
            raise
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            raise RuntimeError("selfhost unreachable: " + type(e).__name__) from e
        msg = json.loads(raw)["choices"][0]["message"]
        text = msg.get("content") if isinstance(msg, dict) else ""
        if not isinstance(text, str):
            text = ""
        out = strip_reasoning(text)
        if not out:
            raise RuntimeError("selfhost reply was empty")
        return out
    backend, model = spec.split(":", 1)
    if backend == "ollama":
        if not ollama_model_available(model):
            raise OllamaUnavailable(model)
        body = {"model": model, "prompt": prompt, "stream": False,
                "options": {"temperature": temperature, "num_ctx": 8192,
                            "num_predict": int(os.environ.get("VERIFY_LLM_MAX_TOKENS", "2048"))}}  # no runaway generations
        req = urllib.request.Request(ollama_base_url() + "/api/generate", json.dumps(body).encode(),
                                     {"Content-Type": "application/json"})
        return json.loads(urllib.request.urlopen(req, timeout=timeout).read())["response"]
    if backend == "openrouter":
        if not model.endswith(":free"):
            raise SystemExit("verify: only ':free' OpenRouter models are allowed")
        key = open(os.environ["VERIFY_OR_KEYFILE"]).read().strip()
        body = {"model": model, "temperature": temperature, "max_tokens": int(os.environ.get("VERIFY_LLM_MAX_TOKENS", "2048")),
                "messages": [{"role": "user", "content": prompt}]}
        req = urllib.request.Request("https://openrouter.ai/api/v1/chat/completions", json.dumps(body).encode(),
                                     {"Content-Type": "application/json", "Authorization": "Bearer " + key})
        return json.loads(urllib.request.urlopen(req, timeout=timeout).read())["choices"][0]["message"]["content"]
    if backend == "zen":  # OpenCode Zen, free models only (key from OPENCODE_ZEN_API_KEY, never printed or logged)
        if not (model.endswith("-free") or model in ZEN_FREE):
            raise SystemExit("verify: only free OpenCode Zen models are allowed")
        body = {"model": model, "temperature": temperature, "max_tokens": int(os.environ.get("VERIFY_LLM_MAX_TOKENS", "2048")),
                "messages": [{"role": "user", "content": prompt}]}
        req = urllib.request.Request("https://opencode.ai/zen/v1/chat/completions", json.dumps(body).encode(),
                                     {"Content-Type": "application/json", "Authorization": "Bearer " + os.environ["OPENCODE_ZEN_API_KEY"],
                                      "User-Agent": "rivendell-verify"})
        return json.loads(urllib.request.urlopen(req, timeout=timeout).read())["choices"][0]["message"]["content"]
    raise SystemExit("verify: unknown backend " + backend)

def model_name():
    return SPEC
