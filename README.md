# enterprises/agentic-robots

**Agentic Robots**: a fleet for Physical AI, distributed compute, VLMs on real robots, and agentic infrastructure.

Live site: https://agentic-robots.ai (powered by this repo via GitHub Pages)

## What's here (all the features)
- `index.html` + `CNAME` — clean professional landing page (dark theme, fleet roster with short `ar-*` aliases, research, links)
- `docs/`: HOWTO for Squarespace domain linking
- `landing/` — source of the homepage
- `README.md`, scripts, etc.

## Demos
Interactive robot-fleet simulations. Each page is one self-contained HTML file (inline CSS and JS, no network requests). Floor plans, people, events and numbers are synthetic and produced by the simulation.
- `demos/index.html`: gallery, https://agentic-robots.ai/demos/
- `demos/hospital/index.html`: "Demo Hospital, Level 2", scenarios `med-pass` (default), `stat-lab`, `room-turnover`, `night-shift`, for example https://agentic-robots.ai/demos/hospital/?scenario=stat-lab
- `demos/senior-living/index.html`: "Demo Senior Living & Community Centre", scenarios `morning-routine` (default), `fall-response`, `ar-family-visit`, `evening-night`, for example https://agentic-robots.ai/demos/senior-living/?scenario=fall-response
- `demos/hospital/preview.png`, `demos/senior-living/preview.png`: 1200x630 previews used by the gallery (it shows a drawn floor-plan fallback if one is missing)
- Query parameters on the sims: `scenario`, `seed` (default 7), `autoplay` (0 or 1, default 1), for example `?scenario=night-shift&seed=7&autoplay=0`
- The homepage section "Live simulations" (`index.html#live`) links into both sims.

Verify a page in headless Chrome (fails on page or console errors, requests leaving 127.0.0.1, or horizontal scroll; writes screenshots and `report.json`):
```bash
/home/kulbir/agentic-robots-site-demos-20261214/.venv-verify/bin/python /home/kulbir/agentic-robots-site-demos-20261214/tools/verify_demo_page_headless_chrome_20261214.py --root /home/kulbir/agentic-robots-site-demos-20261214/agentic-robots --path /demos/hospital/ --out /home/kulbir/agentic-robots-site-demos-20261214/verify-out-20261214/hospital --checkpoints 0,120,900,3600,10800 --scenario all --commands '["Deliver insulin to room 204","Disinfect room 207"]'
/home/kulbir/agentic-robots-site-demos-20261214/.venv-verify/bin/python /home/kulbir/agentic-robots-site-demos-20261214/tools/verify_demo_page_headless_chrome_20261214.py --root /home/kulbir/agentic-robots-site-demos-20261214/agentic-robots --path /demos/ --out /home/kulbir/agentic-robots-site-demos-20261214/verify-out-20261214/gallery-build --fullpage
```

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
- kulbir-singh-ahluwalia.com : already points correctly to GitHub Pages — leave it

Full HOWTO for domains is in `docs/HOWTO_squarespace_agentic_robots_domains.md`

This repo + Tailscale + the fleet key = the control plane for the agentic robots enterprise.

