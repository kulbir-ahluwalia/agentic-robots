#!/usr/bin/env python3
"""Headless check of one agentic-robots.ai page in real Google Chrome (Playwright, channel=chrome).

Serves the repo root on 127.0.0.1 so absolute links (/demos/...) resolve like on GitHub Pages.
For each viewport: loads the page, records console errors/warnings, page errors, failed requests and
any request that leaves 127.0.0.1 (the demos must be fully self-contained), checks horizontal overflow,
takes screenshots. If the page exposes window.__sim (the simulation test hook), it also advances the
simulation through the given sim-second checkpoints, screenshots each, runs optional commands and
dumps getState(). Writes <out>/report.json and exits 1 on any error, external request or overflow.

Usage (from the repo root, with Playwright installed: pip install playwright; uses the system Google Chrome):
  python tools/verify_demo_page_headless_chrome_20261214.py --path /demos/hospital/ --out verify-out/hospital \
    --checkpoints 0,900,3600,10800 --commands '["deliver insulin to room 204"]' --scenario all
"""
import argparse, json, os, sys, threading, functools, http.server, socketserver, time

from playwright.sync_api import sync_playwright

VIEWPORTS = {"desktop": dict(width=1440, height=900), "laptop": dict(width=1280, height=760),
             "mobile": dict(width=390, height=844)}


def serve(root):
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=root)
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a, **k):
            pass
    handler = functools.partial(Quiet, directory=root)
    httpd = socketserver.ThreadingTCPServer(("127.0.0.1", 0), handler)
    httpd.daemon_threads = True
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, httpd.server_address[1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                    help="site root (default: the repo this script lives in)")
    ap.add_argument("--path", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--viewports", default="desktop,mobile")
    ap.add_argument("--checkpoints", default="")
    ap.add_argument("--commands", default="[]")
    ap.add_argument("--scenario", default="", help="scenario id, or 'all' to run every id in __sim.scenarios()")
    ap.add_argument("--fullpage", action="store_true")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    httpd, port = serve(a.root)
    base = f"http://127.0.0.1:{port}"
    report = {"url": base + a.path, "viewports": {}, "ok": True, "problems": []}
    cps = [float(x) for x in a.checkpoints.split(",") if x.strip()]
    cmds = json.loads(a.commands)
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        for vp in a.viewports.split(","):
            ctx = browser.new_context(viewport=VIEWPORTS[vp], device_scale_factor=2 if vp == "mobile" else 1)
            page = ctx.new_page()
            rec = {"console": [], "pageerrors": [], "failed": [], "external": [], "shots": [], "states": [],
                   "commands": [], "scenarios": []}
            page.on("console", lambda m, r=rec: r["console"].append({"type": m.type, "text": m.text[:500]})
                    if m.type in ("error", "warning") else None)
            page.on("pageerror", lambda e, r=rec: r["pageerrors"].append(str(e)[:800]))
            page.on("requestfailed", lambda q, r=rec: r["failed"].append(q.url))
            page.on("request", lambda q, r=rec: r["external"].append(q.url)
                    if not (q.url.startswith(base) or q.url.startswith("data:") or q.url.startswith("blob:")) else None)
            t0 = time.time()
            page.goto(base + a.path, wait_until="load")
            page.wait_for_timeout(1500)
            rec["load_s"] = round(time.time() - t0, 2)
            rec["overflow_x"] = page.evaluate("(()=>{window.scrollTo(100000, window.scrollY); const x=window.scrollX; window.scrollTo(0,0); return x;})()")
            shot = os.path.join(a.out, f"{vp}_00_load.png")
            page.screenshot(path=shot, full_page=a.fullpage)
            rec["shots"].append(shot)
            has_sim = page.evaluate("typeof window.__sim === 'object' && window.__sim !== null")
            rec["has_sim"] = has_sim
            if has_sim:
                scen = []
                if a.scenario == "all":
                    scen = page.evaluate("window.__sim.scenarios ? window.__sim.scenarios() : []") or []
                elif a.scenario:
                    scen = [a.scenario]
                for sid in (scen or [None]):
                    tag = sid or "default"
                    if sid:
                        page.evaluate(f"window.__sim.loadScenario({json.dumps(sid)})")
                        page.wait_for_timeout(300)
                    done = 0.0
                    for cp in cps:
                        if cp > done:
                            t1 = time.time()
                            page.evaluate(f"window.__sim.runFor({cp - done})")
                            rec.setdefault("runFor_wall_s", []).append(round(time.time() - t1, 2))
                            done = cp
                        page.wait_for_timeout(350)
                        shot = os.path.join(a.out, f"{vp}_{tag}_t{int(cp):06d}.png")
                        page.screenshot(path=shot)
                        rec["shots"].append(shot)
                        st = page.evaluate("window.__sim.getState()")
                        rec["states"].append({"scenario": tag, "t": cp, "state": st})
                    rec["scenarios"].append(tag)
                for c in cmds:
                    res = page.evaluate(f"window.__sim.command({json.dumps(c)})")
                    page.evaluate("window.__sim.runFor(1200)")
                    page.wait_for_timeout(300)
                    rec["commands"].append({"text": c, "result": res,
                                            "state_after": page.evaluate("window.__sim.getState()")})
                if cmds:
                    shot = os.path.join(a.out, f"{vp}_zz_after_commands.png")
                    page.screenshot(path=shot)
                    rec["shots"].append(shot)
            if a.fullpage:
                shot = os.path.join(a.out, f"{vp}_99_fullpage.png")
                page.screenshot(path=shot, full_page=True)
                rec["shots"].append(shot)
            errs = [c for c in rec["console"] if c["type"] == "error"]
            if rec["pageerrors"] or errs:
                report["problems"].append(f"{vp}: {len(rec['pageerrors'])} page errors, {len(errs)} console errors")
            if rec["external"]:
                report["problems"].append(f"{vp}: {len(rec['external'])} requests left 127.0.0.1: {rec['external'][:5]}")
            if rec["failed"]:
                report["problems"].append(f"{vp}: failed requests {rec['failed'][:5]}")
            if rec["overflow_x"] > 1:
                report["problems"].append(f"{vp}: horizontal overflow {rec['overflow_x']} px")
            report["viewports"][vp] = rec
            ctx.close()
        browser.close()
    httpd.shutdown()
    report["ok"] = not report["problems"]
    with open(os.path.join(a.out, "report.json"), "w") as f:
        json.dump(report, f, indent=1, default=str)
    print(json.dumps({"ok": report["ok"], "problems": report["problems"],
                      "report": os.path.join(a.out, "report.json")}, indent=1))
    sys.exit(0 if report["ok"] else 1)


if __name__ == "__main__":
    main()
