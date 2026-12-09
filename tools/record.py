"""Record a scripted demo of the Signpost UI with Playwright (build tool, not part of the app).

    python3 tools/record.py --out video/raw/session.webm

Starts its own server, drives the UI like a person, and prints a timing mark for
every beat so captions can be placed afterwards.
"""

import argparse
import os
import socket
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIBS = os.path.join(ROOT, ".libs", "root", "usr", "lib", "x86_64-linux-gnu")
os.environ.setdefault("LD_LIBRARY_PATH", LIBS)

from playwright.sync_api import sync_playwright  # noqa: E402

CURSOR = """
const style = document.createElement('style');
style.textContent = `
  #__cursor { position: fixed; left: -40px; top: -40px; width: 14px; height: 14px;
    border-radius: 50%; background: #eaf6ee; box-shadow: 0 0 0 2px rgba(11,14,18,.55),
    0 0 18px 6px rgba(126,231,135,.35); pointer-events: none; z-index: 99999;
    transform: translate(-50%, -50%); transition: left .07s linear, top .07s linear; }
  #__ripple { position: fixed; width: 12px; height: 12px; border-radius: 50%;
    border: 2px solid rgba(126,231,135,.85); pointer-events: none; z-index: 99998;
    transform: translate(-50%,-50%); opacity: 0; }
  #__ripple.go { animation: rip .45s ease-out; }
  @keyframes rip { 0% { opacity: .9; width: 12px; height: 12px; }
                   100% { opacity: 0; width: 54px; height: 54px; } }
`;
document.addEventListener('DOMContentLoaded', () => {
  document.head.appendChild(style);
  const c = document.createElement('div'); c.id = '__cursor'; document.body.appendChild(c);
  const r = document.createElement('div'); r.id = '__ripple'; document.body.appendChild(r);
  window.addEventListener('mousemove', (e) => {
    c.style.left = e.clientX + 'px'; c.style.top = e.clientY + 'px';
    r.style.left = e.clientX + 'px'; r.style.top = e.clientY + 'px';
  });
  window.addEventListener('mousedown', () => {
    r.classList.remove('go'); void r.offsetWidth; r.classList.add('go');
  });
});
"""


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)

    port = free_port()
    server = subprocess.Popen(
        [sys.executable, "-m", "signpost.cli", "serve", "--port", str(port)],
        cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    marks = []
    started = None

    def mark(label: str) -> None:
        marks.append((round(time.time() - started, 2), label))
        print(f"MARK {marks[-1][0]:>6.2f}  {label}", flush=True)

    try:
        time.sleep(1.2)
        with sync_playwright() as p:
            browser = p.chromium.launch()
            context = browser.new_context(
                viewport={"width": 1600, "height": 1000},
                record_video_dir=os.path.dirname(os.path.abspath(args.out)),
                record_video_size={"width": 1600, "height": 1000},
                device_scale_factor=1,
            )
            try:
                page = context.new_page()
                page.add_init_script(CURSOR)
                page.goto(f"http://127.0.0.1:{port}/", wait_until="networkidle")
                started = time.time()
                page.wait_for_timeout(400)
                mark("loaded")

                def center(selector: str):
                    box = page.locator(selector).first.bounding_box()
                    return box["x"] + box["width"] / 2, box["y"] + box["height"] / 2

                def move_to(selector: str, steps: int = 18):
                    x, y = center(selector)
                    page.mouse.move(x, y, steps=steps)
                    return x, y

                page.mouse.move(640, 300)
                page.wait_for_timeout(3000)
                mark("overview")

                # hover an incident: its path lights up in the graph
                move_to('.item[data-id="INC-108"]')
                page.wait_for_timeout(2200)
                mark("hover-incident")

                # the current decision
                move_to('.item[data-id="ADR-031"]')
                page.wait_for_timeout(300)
                page.mouse.down()
                page.mouse.up()
                page.wait_for_timeout(3000)
                mark("clicked-decision")

                # graph node hover: detail panel
                x, y = center("#graph")
                page.mouse.move(x + 90, y - 40, steps=14)
                page.wait_for_timeout(2000)
                mark("graph-hover")

                # the keyword comparison
                move_to("#compare")
                page.wait_for_timeout(250)
                page.mouse.down()
                page.mouse.up()
                page.wait_for_timeout(6000)
                mark("compare-open")
                move_to("#closemodal")
                page.mouse.down()
                page.mouse.up()
                page.wait_for_timeout(900)
                mark("compare-closed")

                # budget: drag the slider down, then up
                box = page.locator("#budget").bounding_box()
                sx = box["x"] + box["width"] * 0.54
                sy = box["y"] + box["height"] / 2
                page.mouse.move(sx, sy, steps=8)
                page.wait_for_timeout(200)
                page.mouse.down()
                page.mouse.move(box["x"] + box["width"] * 0.06, sy, steps=12)
                page.mouse.up()
                page.wait_for_timeout(2800)
                mark("budget-tight")
                page.mouse.move(box["x"] + box["width"] * 0.06, sy, steps=4)
                page.mouse.down()
                page.mouse.move(box["x"] + box["width"] * 0.42, sy, steps=14)
                page.mouse.up()
                page.wait_for_timeout(2500)
                mark("budget-restored")

                # a second task
                move_to('.task[data-id="T-105"]')
                page.wait_for_timeout(250)
                page.mouse.down()
                page.mouse.up()
                page.wait_for_timeout(3000)
                mark("task-105")
                move_to('.item[data-id="ADR-052"]')
                page.wait_for_timeout(300)
                page.mouse.down()
                page.mouse.up()
                page.wait_for_timeout(3000)
                mark("decision-052")

                # and a third, to show it is general
                move_to('.task[data-id="T-106"]')
                page.wait_for_timeout(250)
                page.mouse.down()
                page.mouse.up()
                page.wait_for_timeout(3000)
                mark("task-106")
                page.mouse.move(820, 520, steps=16)
                page.wait_for_timeout(1600)
                mark("end")
            finally:
                context.close()
                browser.close()
    finally:
        server.terminate()
        server.wait(timeout=5)

    print("marks:", marks)
    return 0


if __name__ == "__main__":
    sys.exit(main())
