#!/usr/bin/env python3
"""Record the guided-tour videos of one simulation page, frame-stepped and deterministic.

For each scenario: load <path>?scenario=<id>&autoplay=0&seed=<seed> in headless Google Chrome (Playwright,
channel=chrome) at WxH, DSF 1; call __sim.pauseRaf(true) and __sim.tour.start(id); then repeatedly call
__sim.frame(1/fps) and take a JPEG screenshot, piping the frames into ffmpeg (h264_nvenc),
until __sim.tour.done() (cap --max-seconds), then hold the end card for --hold seconds.

Writes, per scenario, into --outdir:  <id>.mp4 (H.264, yuv420p, faststart) and <id>.jpg (poster: the frame
~1.5 s after __sim.tour.key() first turns true, else the frame at 40% of the clip).
NOTE: the published demos/*/preview.png files are map-only captures; do not point --preview at them unless you mean
to replace them. With --preview <png> it also writes a 1200x630 map-focused preview from the --preview-scenario key moment
(screenshot of the map canvas element, scaled and center-cropped by ffmpeg).
Prints and writes <outdir>/videos.json with ffprobe facts per clip.

Usage (from the repo root; needs Playwright, Google Chrome, and an ffmpeg build with h264_nvenc):
  python tools/record_tour_videos_20261214.py --path /demos/hospital/ \
    --scenarios med-pass,stat-lab,room-turnover,night-shift --outdir verify-out/videos/hospital
Set NVENC_CUDA_DEVICE (a CUDA index or GPU UUID) to pick the encoding GPU; FFMPEG / FFPROBE override the binaries.
"""
import argparse, functools, http.server, json, os, socketserver, subprocess, sys, threading, time

from playwright.sync_api import sync_playwright

FFMPEG = os.environ.get("FFMPEG", "ffmpeg")
FFPROBE = os.environ.get("FFPROBE", "ffprobe")
NVENC_DEVICE = os.environ.get("NVENC_CUDA_DEVICE", "")


def serve(root):
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a, **k):
            pass
    httpd = socketserver.ThreadingTCPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=root))
    httpd.daemon_threads = True
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, httpd.server_address[1]


def ffprobe(path):
    out = subprocess.run([FFPROBE, "-v", "error", "-show_entries", "stream=codec_name,width,height,pix_fmt,r_frame_rate,nb_frames",
                          "-show_entries", "format=duration,size", "-of", "json", path], capture_output=True, text=True)
    try:
        d = json.loads(out.stdout)
        s = d["streams"][0]
        return {"codec": s.get("codec_name"), "w": s.get("width"), "h": s.get("height"), "pix_fmt": s.get("pix_fmt"),
                "fps": s.get("r_frame_rate"), "frames": s.get("nb_frames"),
                "duration_s": round(float(d["format"]["duration"]), 2), "bytes": int(d["format"]["size"])}
    except Exception as e:  # noqa
        return {"error": str(e), "stderr": out.stderr[-400:]}


def img_fit(src, dst, w, h):
    subprocess.run([FFMPEG, "-hide_banner", "-loglevel", "error", "-y", "-i", src, "-vf",
                    f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h}", "-frames:v", "1", dst], check=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                    help="site root (default: the repo this script lives in)")
    ap.add_argument("--path", required=True)
    ap.add_argument("--scenarios", required=True)
    ap.add_argument("--outdir", required=True)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--width", type=int, default=1600)
    ap.add_argument("--height", type=int, default=900)
    ap.add_argument("--max-seconds", type=float, default=100)
    ap.add_argument("--hold", type=float, default=3)
    ap.add_argument("--cq", type=int, default=31)
    ap.add_argument("--jpeg-quality", type=int, default=90)
    ap.add_argument("--preview", default="")
    ap.add_argument("--preview-scenario", default="")
    ap.add_argument("--map-selector", default="canvas", help="CSS selector of the map canvas for the preview crop")
    a = ap.parse_args()
    os.makedirs(a.outdir, exist_ok=True)
    httpd, port = serve(a.root)
    base = f"http://127.0.0.1:{port}"
    env = dict(os.environ, CUDA_VISIBLE_DEVICES=NVENC_DEVICE) if NVENC_DEVICE else dict(os.environ)
    results = {}
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        for sid in [s.strip() for s in a.scenarios.split(",") if s.strip()]:
            t0 = time.time()
            ctx = browser.new_context(viewport={"width": a.width, "height": a.height}, device_scale_factor=1)
            page = ctx.new_page()
            errors = []
            page.on("pageerror", lambda e, r=errors: r.append(str(e)[:400]))
            page.on("console", lambda m, r=errors: r.append(m.text[:400]) if m.type == "error" else None)
            page.goto(f"{base}{a.path}?scenario={sid}&autoplay=0&seed={a.seed}", wait_until="load")
            page.wait_for_timeout(800)
            page.evaluate("window.__sim.pauseRaf(true)")
            page.evaluate(f"window.__sim.tour.start({json.dumps(sid)})")
            mp4 = os.path.join(a.outdir, f"{sid}.mp4")
            ff = subprocess.Popen([FFMPEG, "-hide_banner", "-loglevel", "error", "-y", "-f", "image2pipe", "-framerate", str(a.fps),
                                   "-c:v", "mjpeg", "-i", "-", "-vf", "scale=in_range=full:out_range=limited,format=yuv420p",
                                   "-color_range", "tv", "-c:v", "h264_nvenc", "-pix_fmt", "yuv420p", "-preset", "p6",
                                   "-rc", "vbr", "-cq", str(a.cq), "-b:v", "0", "-movflags", "+faststart", mp4],
                                  stdin=subprocess.PIPE, env=env)
            dt = 1.0 / a.fps
            cap = int(a.max_seconds * a.fps)
            n = 0
            key_at = None
            poster = None
            preview_done = False
            done_at = None
            last = None
            while n < cap:
                st = page.evaluate(f"(()=>{{window.__sim.frame({dt}); const t=window.__sim.tour;"
                                   f" return {{done: !!t.done(), key: !!(t.key && t.key())}};}})()")
                last = page.screenshot(type="jpeg", quality=a.jpeg_quality)
                ff.stdin.write(last)
                if st["key"] and key_at is None:
                    key_at = n
                if key_at is not None and poster is None and n >= key_at + int(1.5 * a.fps):
                    poster = last
                    if a.preview and sid == a.preview_scenario and not preview_done:
                        tmp = os.path.join(a.outdir, f".{sid}_map_tmp.png")
                        page.locator(a.map_selector).first.screenshot(path=tmp)
                        img_fit(tmp, a.preview, 1200, 630)
                        os.remove(tmp)
                        preview_done = True
                n += 1
                if st["done"]:
                    done_at = n
                    break
            for _ in range(int(a.hold * a.fps)):
                ff.stdin.write(last)
            ff.stdin.close()
            ff.wait()
            if poster is None:
                poster = last  # fallback below re-renders from the mp4 at 40%
                tmpj = os.path.join(a.outdir, f"{sid}.jpg")
                dur = (n + a.hold * a.fps) / a.fps
                subprocess.run([FFMPEG, "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{0.4 * dur:.2f}", "-i", mp4,
                                "-frames:v", "1", "-q:v", "3", tmpj], check=True)
            else:
                with open(os.path.join(a.outdir, f"{sid}.jpg"), "wb") as f:
                    f.write(poster)
            info = ffprobe(mp4)
            info.update({"scenario": sid, "tour_frames": n, "tour_done": done_at is not None, "key_frame": key_at,
                         "page_errors": errors[:10], "wall_s": round(time.time() - t0, 1),
                         "poster": os.path.join(a.outdir, f"{sid}.jpg")})
            results[sid] = info
            print(json.dumps(info), flush=True)
            ctx.close()
        browser.close()
    httpd.shutdown()
    vj = os.path.join(a.outdir, "videos.json")
    merged = {}
    if os.path.exists(vj):  # re-recording one scenario keeps the others' entries
        try:
            merged = json.load(open(vj))
        except Exception:
            merged = {}
    merged.update(results)
    with open(vj, "w") as f:
        json.dump(merged, f, indent=1)
    bad = [k for k, v in results.items() if v.get("error") or not v.get("tour_done") or v.get("page_errors")]
    print(json.dumps({"ok": not bad, "bad": bad, "videos_json": os.path.join(a.outdir, "videos.json")}))
    sys.exit(0 if not bad else 1)


if __name__ == "__main__":
    main()
