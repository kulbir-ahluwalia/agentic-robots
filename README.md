# enterprises/agentic-robots

**Agentic Robots**: a fleet for Physical AI, distributed compute, VLMs on real robots, and agentic infrastructure.

Live site: https://agentic-robots.ai (powered by this repo via GitHub Pages)

## What's here (all the features)
- `index.html` + `CNAME`: clean professional landing page (dark theme, fleet roster with short `ar-*` aliases, research, links)
- `docs/`: HOWTO for Squarespace domain linking
- `landing/`: source of the homepage
- `README.md`, scripts, etc.

## Demos
Interactive robot-fleet simulations. Each page is one self-contained HTML file (inline CSS and JS, no network requests). Floor plans, people, events and numbers are synthetic and produced by the simulation.
- `demos/index.html`: gallery and demo hub, https://agentic-robots.ai/demos/ . Each scenario has a poster tile, a "Watch (m:ss)" button that opens the recorded tour in an in-page video modal (one shared `<dialog>`, focus kept inside, Esc or backdrop closes, closing pauses), a title link to the live sim (`?scenario=<id>`) and a "Take the tour" link (`?scenario=<id>&tour=1`). `#watch-<id>` (for example https://agentic-robots.ai/demos/#watch-fall-response) opens that video directly. The modal also has a timed text version of each tour.
- `demos/hospital/index.html`: "Demo Hospital, Level 2", scenarios `med-pass` (default), `stat-lab`, `room-turnover`, `night-shift`, for example https://agentic-robots.ai/demos/hospital/?scenario=stat-lab
- `demos/senior-living/index.html`: "Demo Senior Living & Community Centre", scenarios `morning-routine` (default), `fall-response`, `ar-family-visit`, `evening-night`, for example https://agentic-robots.ai/demos/senior-living/?scenario=fall-response
- `demos/hospital/preview.png`, `demos/senior-living/preview.png`: 1200x630 map-focused previews (key moment of the `stat-lab` and `fall-response` tours), used by the gallery, the homepage cards and as og:image / twitter:image; the pages show a drawn floor-plan fallback if one is missing
- Tour videos (screen recordings of each scenario's guided tour, seed 7, H.264 1600x900, 30 fps, no audio, `preload="none"` so nothing downloads until played); each has a poster `<scenario>.jpg` (the recorder's `videos.json` with the ffprobe facts is kept out of the published tree, next to the verification output):
  - `demos/hospital/videos/`: `med-pass.mp4` (1:12), `stat-lab.mp4` (1:05), `room-turnover.mp4` (1:14), `night-shift.mp4` (1:09)
  - `demos/senior-living/videos/`: `morning-routine.mp4` (1:06), `fall-response.mp4` (1:09), `ar-family-visit.mp4` (1:07), `evening-night.mp4` (1:13)
  - recorded with `tools/record_tour_videos_20261214.py` (frame-stepped, deterministic: same scenario and seed give the same frames)
  - `<scenario>-thumb.jpg` (960x540) is the gallery tile image; the full poster is used by the video modal
- Regenerate a preview with `python tools/capture_map_preview_1200x630_20261214.py --path /demos/hospital/ --scenario stat-lab --out demos/hospital/preview.png` (and `--path /demos/senior-living/ --scenario fall-response --out demos/senior-living/preview.png`): the map at the tour's key moment, without the caption card or buttons
- Query parameters on the sims: `scenario`, `seed` (default 7), `autoplay` (0 or 1, default 1), for example `?scenario=night-shift&seed=7&autoplay=0`
- The homepage section "Live simulations" (`index.html#live`) shows both previews, links into both sims and has a "Watch the 1-minute tour" button per card (STAT lab sample, Fall response) that opens the same video modal.

Verify a page in headless Chrome (fails on page or console errors, requests leaving 127.0.0.1, or horizontal scroll; writes screenshots and `report.json`). From the repo root, with `pip install playwright` and Google Chrome installed:
```bash
python tools/verify_demo_page_headless_chrome_20261214.py --path /demos/hospital/ --out verify-out/hospital --viewports desktop,laptop,mobile --checkpoints 0,120,900,3600,10800 --scenario all --commands '["Deliver insulin to room 204","Disinfect room 207"]'
python tools/verify_demo_page_headless_chrome_20261214.py --path /demos/senior-living/ --out verify-out/senior-living --viewports desktop,laptop,mobile --checkpoints 0,120,900,3600,10800 --scenario all --commands '["Bring water to Rosa A.","Check on room 7"]'
python tools/verify_demo_page_headless_chrome_20261214.py --path /demos/ --out verify-out/gallery --viewports desktop,laptop,mobile --fullpage
python tools/verify_demo_page_headless_chrome_20261214.py --path / --out verify-out/home --viewports desktop,laptop,mobile --fullpage
```
`verify-out/` is git-ignored.

## Deploy / update the site
The site is static HTML served by GitHub Pages from the root of `main`.

After any change to `index.html`:
```bash
git add index.html
git commit -m "update: landing page"
git push
```

## Initial setup (one time)
1. Create the GitHub Organization named **enterprises** (if not done):
   - Go to https://github.com/account/organizations/new
   - Name: `enterprises`
   - Create (free plan ok for public repos)

2. Create the repo (or it was created):
   ```bash
   # This dir already has the remote set
   git push -u origin main
   ```

3. Enable GitHub Pages + custom domain:
   - In this repo on GitHub: Settings → Pages
   - Build and deployment: Source = "Deploy from a branch"
   - Branch: `main`, folder: `/ (root)`
   - Custom domain: `agentic-robots.ai`
   - Save. GitHub will check the DNS (see below).

4. Point the domain (critical to kill Squarespace "coming soon" crap):
   In Squarespace DNS Settings for `agentic-robots.ai`:
   - Delete the Squarespace Defaults A records (the 4x 198.49... and 198.185... for @)
   - Delete the `www` CNAME (ext-sq.squarespace.com)
   - Delete the HTTPS record
   - Keep Google Workspace (MX + TXT) if you want email
   - Add Custom records:
     - 4x A records:
       Name: `@`
       Data: 185.199.108.153
       (repeat for .109.153, .110.153, .111.153)
     - 1x CNAME:
       Name: `www`
       Data: `enterprises.github.io`

   Propagation: up to 4 hours (TTL), usually faster. Use `dig agentic-robots.ai` to check.

Once DNS is updated and Pages verifies the domain, https://agentic-robots.ai will serve this clean site (no more coming soon placeholder).

## Other domains
- agentic-robots.net / .org : repeat the A/CNAME or set URL redirects to .ai in Squarespace
- kulbir-singh-ahluwalia.com : already points correctly to GitHub Pages, leave it

Full HOWTO for domains is in `docs/HOWTO_squarespace_agentic_robots_domains.md`

This repo + Tailscale + the fleet key = the control plane for the agentic robots enterprise.

