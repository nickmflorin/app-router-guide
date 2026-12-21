#!/usr/bin/env python3
"""
Export every guide diagram as a standalone .svg file.

    python3 scripts/build_diagram_svgs.py [OUTDIR]

Reads the built site (build/output/app-router-guide_html/) and writes one file per
<figure class="diagram"> into OUTDIR (default: build/output/app-router-guide_md/diagrams/),
named from the figure's content id: "<page>::diagram::<n>" -> "<page>-<n>.svg".

The SVG in the page is the source of truth, so the exported file is that same SVG,
made to stand on its own:
  - the fill-dg-* / stroke-dg-* classes are resolved to their colors from the compiled
    stylesheet and written into an embedded <style>, so the file needs no site CSS;
  - the card the page draws around a diagram (surface background, border, rounded
    corners, 14px padding) is drawn into the file, so it reads on a dark background too;
  - text without its own font-family gets the site's sans stack.

GitHub and most Markdown viewers render such a file through an <img>, which allows an
embedded <style> but no scripts or external resources; the files use neither.
"""
import glob
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(ROOT, "build", "output", "app-router-guide_html")
DEFAULT_OUT = os.path.join(ROOT, "build", "output", "app-router-guide_md", "diagrams")

PAD = 14  # the page's `figure.diagram svg { padding: 14px }`

FIGURE_RE = re.compile(
    r'<figure\b[^>]*class="diagram"[^>]*data-content-id="([^"]+)"[^>]*>(.*?)</figure>', re.S)
SVG_RE = re.compile(r"<svg\b([^>]*)>(.*?)</svg>", re.S)


def css_tokens(css):
    """Every `--name: value` custom property in the compiled stylesheet."""
    return dict(re.findall(r"(--[\w-]+):([^;}]+)", css))


def resolve(value, tokens, depth=0):
    """Replace var(--x) with its value, following chains of variables."""
    if depth > 10:
        return value
    out = re.sub(r"var\((--[\w-]+)\)", lambda m: tokens.get(m.group(1), m.group(0)), value)
    return resolve(out, tokens, depth + 1) if "var(" in out else out


def class_rules(css, tokens):
    """The diagram color classes, as `.cls{prop:value}` rules with variables resolved."""
    rules = {}
    for name, body in re.findall(r"\.((?:fill|stroke)-dg-[\w-]+)\{([^}]*)\}", css):
        rules[name] = resolve(body, tokens)
    return rules


def standalone(attrs, inner, rules, tokens):
    vb = re.search(r'viewBox="([^"]+)"', attrs)
    if not vb:
        raise ValueError("diagram svg has no viewBox")
    x, y, w, h = (float(v) for v in vb.group(1).replace(",", " ").split())
    used = sorted({c for cs in re.findall(r'class="([^"]+)"', inner) for c in cs.split()})
    missing = [c for c in used if c not in rules]
    if missing:
        raise ValueError(f"no CSS rule for diagram classes: {', '.join(missing)}")

    surface = resolve("var(--color-surface)", tokens)
    line = resolve("var(--color-line)", tokens)
    sans = resolve("var(--font-sans)", tokens).replace('"', "'")

    vx, vy, vw, vh = x - PAD, y - PAD, w + 2 * PAD, h + 2 * PAD
    num = lambda v: f"{v:g}"
    style = "\n".join(
        [f"svg {{ font-family: {sans}; }}"]
        + [f".{c} {{ {rules[c]} }}" for c in used])
    # Keep the diagram's own attributes other than sizing and viewBox.
    keep = re.sub(r'\s(?:viewBox|width|height|class|style)="[^"]*"', "", attrs).strip()
    keep = re.sub(r'\sxmlns(?::\w+)?="[^"]*"', "", " " + keep).strip()
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{num(vx)} {num(vy)} {num(vw)} {num(vh)}"'
        f' width="{num(vw)}" height="{num(vh)}"{(" " + keep) if keep else ""}>\n'
        f"<style>\n{style}\n</style>\n"
        f'<rect x="{num(vx + 0.5)}" y="{num(vy + 0.5)}" width="{num(vw - 1)}" height="{num(vh - 1)}"'
        f' rx="12" fill="{surface}" stroke="{line}"/>\n'
        f"{inner.strip()}\n</svg>\n")


def file_name(content_id):
    page, _, n = content_id.split("::")
    return f"{page}-{n}.svg"


def export(outdir=DEFAULT_OUT):
    css_files = glob.glob(os.path.join(SITE, "_astro", "*.css"))
    if not css_files:
        sys.exit("build_diagram_svgs: no compiled CSS in the built site; run `npm run build` first")
    css = "".join(open(p, encoding="utf-8").read() for p in css_files)
    tokens = css_tokens(css)
    rules = class_rules(css, tokens)

    if os.path.isdir(outdir):
        for old in glob.glob(os.path.join(outdir, "*.svg")):
            os.remove(old)
    os.makedirs(outdir, exist_ok=True)

    pages = [os.path.join(SITE, "index.html")] + sorted(glob.glob(os.path.join(SITE, "sections", "*.html")))
    count = 0
    for page in pages:
        html = open(page, encoding="utf-8").read()
        for cid, body in FIGURE_RE.findall(html):
            m = SVG_RE.search(body)
            if not m:
                continue
            svg = standalone(m.group(1), m.group(2), rules, tokens)
            with open(os.path.join(outdir, file_name(cid)), "w", encoding="utf-8") as f:
                f.write(svg)
            count += 1
    print(f"diagrams: {count} svg files -> {os.path.relpath(outdir, ROOT)}/")
    return count


if __name__ == "__main__":
    export(sys.argv[1] if len(sys.argv) > 1 else DEFAULT_OUT)
