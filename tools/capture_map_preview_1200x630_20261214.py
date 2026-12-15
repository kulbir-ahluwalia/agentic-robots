#!/usr/bin/env python3
"""Map-focused 1200x630 social preview (og:image) of one simulation at its tour's key moment.

Steps the guided tour exactly like tools/record_tour_videos_20261214.py (viewport 1600x900, __sim.frame(1/30)), stops
--after frames past the first frame where __sim.tour.key() is true, hides the tour caption card, the camera buttons and
any "Exit tour" button, then screenshots the map canvas at device scale factor 2 from its top edge with a 1200:630 clip
(centered horizontally if the canvas is wider than that), and downsamples to 1200x630 with Lanczos.

Usage (from the repo root; needs Playwright, Google Chrome and ffmpeg):
  python tools/capture_map_preview_1200x630_20261214.py --path /demos/hospital/ --scenario stat-lab --out demos/hospital/preview.png
  python tools/capture_map_preview_1200x630_20261214.py --path /demos/senior-living/ --scenario fall-response --out demos/senior-living/preview.png
"""
import argparse, functools, http.server, json, os, socketserver, subprocess, sys, threading

from playwright.sync_api import sync_playwright

FFMPEG = os.environ.get("FFMPEG", "ffmpeg")
HIDE_JS = """(()=>{
  const hide = el => { if (el) el.style.visibility = 'hidden'; };
  for (const id of ['tourCard','tourcard','camctl']) hide(document.getElementById(id));
  for (const b of document.querySelectorAll('#mapcard button, #mapwrap button'))
    if (/exit tour/i.test(b.textContent || '')) hide(b);
})()"""


def serve(root):
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a, **k):
            pass
    h = socketserver.ThreadingTCPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=root))
    h.daemon_threads = True
    threading.Thread(target=h.serve_forever, daemon=True).start()
    return h, h.server_address[1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    ap.add_argument("--path", required=True)
    ap.add_argument("--scenario", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--after", type=int, default=45, help="frames after the first key frame (30 fps)")
    a = ap.parse_args()
    h, port = serve(a.root)
    tmp = a.out + ".dsf2_tmp.png"
    errs = []
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome", headless=True)
        ctx = b.new_context(viewport={"width": 1600, "height": 900}, device_scale_factor=2)
        pg = ctx.new_page()
        pg.on("pageerror", lambda e: errs.append(str(e)[:300]))
        pg.on("console", lambda m: errs.append(m.text[:300]) if m.type == "error" else None)
        pg.goto(f"http://127.0.0.1:{port}{a.path}?scenario={a.scenario}&autoplay=0&seed={a.seed}", wait_until="load")
        pg.wait_for_timeout(800)
        pg.evaluate("window.__sim.pauseRaf(true)")
        pg.evaluate(f"window.__sim.tour.start({json.dumps(a.scenario)})")
        n, key_at = 0, None
        while n < 3600:
            st = pg.evaluate("(()=>{window.__sim.frame(1/30); const t=window.__sim.tour;"
                             " return {done: !!t.done(), key: !!(t.key && t.key())};})()")
            if st["key"] and key_at is None:
                key_at = n
            if key_at is not None and n >= key_at + a.after:
                break
            n += 1
            if st["done"]:
                break
        pg.evaluate(HIDE_JS)
        box = pg.evaluate("(()=>{const r=document.getElementById('map').getBoundingClientRect();"
                          " return {x:r.left,y:r.top,w:r.width,h:r.height};})()")
        w, hgt = box["w"], box["w"] * 630 / 1200
        if hgt > box["h"]:
            hgt = box["h"]
            w2 = hgt * 1200 / 630
            box["x"] += (w - w2) / 2
            w = w2
        pg.screenshot(path=tmp, clip={"x": box["x"], "y": box["y"], "width": w, "height": hgt})
        clock = pg.evaluate("window.__sim.getState().clock")
        ctx.close()
        b.close()
    h.shutdown()
    subprocess.run([FFMPEG, "-hide_banner", "-loglevel", "error", "-y", "-i", tmp, "-vf", "scale=1200:630:flags=lanczos",
                    "-frames:v", "1", a.out], check=True)
    os.remove(tmp)
    ok = key_at is not None and not errs
    print(json.dumps({"ok": ok, "out": a.out, "key_frame": key_at, "frame": n, "clock": clock, "errors": errs,
                      "clip_css_px": [round(box["x"]), round(box["y"]), round(w), round(hgt)]}))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
