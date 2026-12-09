"""Build the title, CLI and closing cards for the demo video (build tool)."""

import html
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIBS = os.path.join(ROOT, ".libs", "root", "usr", "lib", "x86_64-linux-gnu")
os.environ.setdefault("LD_LIBRARY_PATH", LIBS)

from playwright.sync_api import sync_playwright  # noqa: E402

BASE = """
:root { --bg:#0b0e12; --ink:#e8eef6; --muted:#8b97a6; --accent:#7ee787; --line:#232c38; }
* { box-sizing: border-box; }
html, body { margin:0; height:100%; background:
  radial-gradient(900px 600px at 15% 0%, rgba(98,168,255,.14), transparent 60%),
  radial-gradient(800px 600px at 95% 100%, rgba(126,231,135,.10), transparent 55%),
  var(--bg); color:var(--ink);
  font-family: "Liberation Sans", "DejaVu Sans", system-ui, sans-serif; }
body { display:flex; align-items:center; justify-content:center; padding:90px; }
.mono { font-family: "Liberation Mono", "DejaVu Sans Mono", monospace; }
"""

INTRO = """
<div style="width:100%; max-width:1180px">
  <div class="mono" style="color:var(--accent); font-size:18px; letter-spacing:.24em; text-transform:uppercase">
    Relate by Neo4j Hackathon 2026
  </div>
  <h1 style="font-size:132px; line-height:1; margin:26px 0 18px; letter-spacing:-.04em">Signpost</h1>
  <div style="font-size:38px; color:#cdd8e5; line-height:1.3; max-width:980px">
    The context graph your coding agent reads<br/>before it changes code.
  </div>
  <div class="mono" style="margin-top:64px; color:var(--muted); font-size:19px">
    68 nodes · 156 edges · one .rl file · plain Cypher · no API keys
  </div>
</div>
"""

OUTRO = """
<div style="width:100%; max-width:1180px">
  <div class="mono" style="color:var(--accent); font-size:17px; letter-spacing:.2em; text-transform:uppercase">
    Run it
  </div>
  <pre class="mono" style="font-size:25px; line-height:1.75; margin:26px 0 0; color:#d7e2ee">git clone https://github.com/morningnotedaily/Signpost-relate
cd signpost-relate &amp;&amp; pip install -r requirements.txt
python -m signpost.cli context T-101
python -m signpost.cli serve</pre>
  <div style="margin-top:56px; display:flex; gap:26px; align-items:center; font-size:22px; color:var(--muted)">
    <span class="mono">github.com/morningnotedaily/Signpost-relate</span>
    <span>·</span><span>MIT</span><span>·</span><span>relate 1.6.0</span>
  </div>
</div>
"""


def cli_html() -> str:
    path = os.path.join(ROOT, "video", "cli.txt")
    lines = open(path, encoding="utf-8").read().splitlines()
    head = lines[:2]
    body = []
    for ln in lines[2:]:
        if re.match(r"^\s+4\. ", ln):
            break
        if ln.strip():
            body.append(ln)
    tail = []
    for ln in lines:
        if "superseded, do not follow" in ln or ln.strip().startswith("- ADR-014") or ln.strip().startswith("- ADR-012"):
            tail.append(ln)
    out = []
    out.append('<span style="color:#7ee787">$</span> <span style="color:#e8eef6">python -m signpost.cli context T-101 --budget 900</span>')
    out.append("")
    for ln in head:
        out.append(html.escape(ln))
    out.append("")
    for ln in body:
        esc = html.escape(ln)
        stripped = ln.strip()
        if stripped[:2].rstrip(".").isdigit():
            esc = f'<span style="color:#ffffff;font-weight:bold">{esc}</span>'
        elif stripped.startswith("why:"):
            esc = f'<span style="color:#6c7787">{esc}</span>'
        elif "superseded" in ln:
            esc = f'<span style="color:#ff9f66">{esc}</span>'
        out.append(esc)
    out.append("  …")
    out.append("")
    for ln in tail:
        esc = html.escape(ln)
        if "ADR-014" in ln or "ADR-012" in ln:
            esc = f'<span style="color:#ff9f66">{esc}</span>'
        out.append(esc)
    body_html = "\n".join(out)
    return f"""
<div style="width:100%; max-width:1360px">
  <div style="border:1px solid #2d3846; border-radius:16px; overflow:hidden; background:#0d1218;
              box-shadow:0 40px 120px -40px #000">
    <div style="display:flex; align-items:center; gap:9px; padding:11px 18px; border-bottom:1px solid #1e2733; background:#111820">
      <span style="width:11px;height:11px;border-radius:50%;background:#ff5f57"></span>
      <span style="width:11px;height:11px;border-radius:50%;background:#febc2e"></span>
      <span style="width:11px;height:11px;border-radius:50%;background:#28c840"></span>
      <span class="mono" style="margin-left:12px;color:#6c7787;font-size:14px">signpost — context pack</span>
    </div>
    <pre class="mono" style="margin:0; padding:22px 26px; font-size:17.5px; line-height:1.45; color:#b9c6d4; white-space:pre-wrap">{body_html}</pre>
  </div>
  <div class="mono" style="margin-top:22px; color:#6c7787; font-size:15px">
    — the same pack the UI renders, on stdout, ready for an agent prompt
  </div>
</div>
"""


MODEL = """
<div style="width:100%; max-width:1300px">
  <div class="mono" style="color:var(--accent); font-size:17px; letter-spacing:.2em; text-transform:uppercase">
    How it decides
  </div>
  <h2 style="font-size:52px; margin:16px 0 34px; letter-spacing:-.02em">
    Relevance is a path. So is staleness.
  </h2>
  <div style="display:grid; grid-template-columns:1fr 1fr; gap:46px">
    <div style="font-size:25px; line-height:1.55; color:#cdd8e5">
      <div style="margin-bottom:18px"><span class="mono" style="color:#7ee787">1</span>
        Walk from the task to the service it targets.</div>
      <div style="margin-bottom:18px"><span class="mono" style="color:#7ee787">2</span>
        Multiply each hop by what the edge means: <span class="mono" style="font-size:21px">ABOUT 0.95 · AFFECTED 0.90 · DOCUMENTS 0.88</span></div>
      <div style="margin-bottom:18px"><span class="mono" style="color:#7ee787">3</span>
        A superseded decision is worth <span class="mono" style="color:#ff9f66">×0.06</span> — its successor wins the slot.</div>
      <div><span class="mono" style="color:#7ee787">4</span>
        Keep the best path per node, pack it under the token budget.</div>
    </div>
    <div style="border:1px solid #2d3846; border-radius:14px; padding:26px 24px; background:#0d1218">
      <div class="mono" style="font-size:13px; color:#6c7787; letter-spacing:.14em; text-transform:uppercase; margin-bottom:18px">the walk for T-101</div>
      <div class="mono" style="font-size:18px; line-height:2.2">
        <span style="color:#ff7ab2">T-101</span>
        <span style="color:#3d4a5a">--TARGETS--&gt;</span>
        <span style="color:#4fd6d0">checkout-api</span><br/>
        <span style="color:#4fd6d0; padding-left:20px">checkout-api</span>
        <span style="color:#3d4a5a">&lt;--ABOUT--</span>
        <span style="color:#ff6b6b; text-decoration:line-through">ADR-014</span>
        <span style="font-family:Liberation Sans; font-size:15px; color:#ff6b6b">superseded</span><br/>
        <span style="color:#ff6b6b; padding-left:20px; text-decoration:line-through">ADR-014</span>
        <span style="color:#3d4a5a">&lt;--SUPERSEDES--</span>
        <span style="color:#62a8ff">ADR-031</span>
        <span style="font-family:Liberation Sans; font-size:15px; color:#7ee787">in the pack</span>
      </div>
      <div style="margin-top:22px; padding-top:18px; border-top:1px solid #1e2733; font-size:19px; color:#8b97a6">
        The agent gets <span style="color:#e8eef6">ADR-031</span> and is told that
        <span style="color:#e8eef6">ADR-014</span> was replaced — instead of the other way round.
      </div>
    </div>
  </div>
</div>
"""


def build(name: str, body: str) -> None:
    page_html = f"<html><head><meta charset='utf-8'><style>{BASE}</style></head><body>{body}</body></html>"
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1600, "height": 1000}, device_scale_factor=1)
        page.set_content(page_html)
        page.wait_for_timeout(300)
        out = os.path.join(ROOT, "video", name)
        page.screenshot(path=out)
        print("wrote", out)
        browser.close()


if __name__ == "__main__":
    os.makedirs(os.path.join(ROOT, "video"), exist_ok=True)
    build("intro.png", INTRO)
    build("model.png", MODEL)
    build("cli.png", cli_html())
    build("outro.png", OUTRO)
    sys.exit(0)
