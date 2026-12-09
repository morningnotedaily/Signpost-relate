"""Local screenshot helper for building the demo (not part of the app).

    python3 tools/shot.py --out shot.png [--task T-101] [--budget 1200] [--compare]

Starts its own server on a free port, drives the bundled headless Chromium, and
shuts the server down again.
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


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--task")
    ap.add_argument("--budget", type=int)
    ap.add_argument("--compare", action="store_true")
    ap.add_argument("--hover", help="item id to hover")
    ap.add_argument("--click", help="item id to click")
    ap.add_argument("--width", type=int, default=1440)
    ap.add_argument("--height", type=int, default=900)
    ap.add_argument("--wait", type=int, default=900)
    ap.add_argument("--scale", type=int, default=2)
    args = ap.parse_args()

    port = free_port()
    server = subprocess.Popen(
        [sys.executable, "-m", "signpost.cli", "serve", "--port", str(port)],
        cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    try:
        time.sleep(1.2)
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page(viewport={"width": args.width, "height": args.height},
                                    device_scale_factor=args.scale)
            page.goto(f"http://127.0.0.1:{port}/", wait_until="networkidle")
            page.wait_for_timeout(args.wait)
            if args.task:
                page.click(f'.task[data-id="{args.task}"]')
                page.wait_for_timeout(700)
            if args.budget:
                page.eval_on_selector(
                    "#budget",
                    "(el, v) => { el.value = v; el.dispatchEvent(new Event('input')); }",
                    args.budget,
                )
                page.wait_for_timeout(700)
            if args.click:
                page.click(f'.item[data-id="{args.click}"]')
                page.wait_for_timeout(400)
            if args.hover:
                page.hover(f'.item[data-id="{args.hover}"]')
                page.wait_for_timeout(400)
            if args.compare:
                page.click("#compare")
                page.wait_for_timeout(700)
            page.screenshot(path=args.out)
            print("wrote", args.out)
            browser.close()
    finally:
        server.terminate()
        server.wait(timeout=5)
    return 0


if __name__ == "__main__":
    sys.exit(main())
