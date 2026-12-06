"""Paper setup context for formal-v6: the paper's definition-like environments in order of appearance and its model or
setup section, from the LaTeX source, within a character budget. Only the formalizer sees it; the gate keeps the local
excerpt of formal-v3."""
import os, re, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "v3"))
import defs

ENV = re.compile(r"\\begin\{(definition|defn|assumption|assumptions|notation|setup|model|axiom|condition)\*?\}(.*?)\\end\{\1\*?\}",
                 re.S | re.I)
SECTION = re.compile(r"\\(?:sub)?section\*?\{([^{}]*)\}")
SETUP_TITLE = re.compile(r"model|set[- ]?up|preliminar|framework|environment|notation|definition|primitives|basic", re.I)


def body(tex):
    i = tex.find("\\begin{document}")
    return tex[i:] if i >= 0 else tex


def setup_section(tex, limit):
    heads = list(SECTION.finditer(tex))
    for k, h in enumerate(heads):
        if SETUP_TITLE.search(h.group(1)):
            end = heads[k + 1].start() if k + 1 < len(heads) else len(tex)
            return "Section: " + h.group(1) + "\n" + tex[h.end():end][:limit]
    return ""


def context(src_dir, budget=16000):
    """Definitions and the setup section of the paper, or "" when the source is missing."""
    if not os.path.isdir(src_dir):
        return ""
    tex = body(defs.strip_comments(defs.source_text(src_dir)))
    envs = ["[%s] %s" % (m.group(1).lower(), m.group(2).strip()) for m in ENV.finditer(tex)]
    env_txt = "\n\n".join(envs)[: budget // 2]
    sec = setup_section(tex, budget - len(env_txt))
    out = (("Definitions and assumptions in the paper, in order:\n" + env_txt + "\n\n") if env_txt else "") + sec
    return out[:budget].strip()
