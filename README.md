# zap ⚡

**Press it. Land somewhere new.** → https://pan-data.github.io/zap/

A new StumbleUpon: one button, and you land on a random page of the web — with the zap bar always on top,
so you never have to go back. Like it or not, share it, pick topics, keep going.

## How it stays good

- **Fresh every day** — `fresh.py` reads 200+ news, science, culture and design feeds from around the world,
  100 video channels and what the world is reading on Wikipedia today, then keeps only pages that allow being
  shown inside zap.
- **Tested in a real browser** — `qa.py` opens every page inside a frame identical to zap's (Chromium via
  Playwright) and drops anything that would show up blank, blocked, behind a robot check, as a 404 or as an
  unavailable video. Results go to the `qa` branch.
- **End-to-end check of the live site** — after each deploy, `e2e.py` presses the button dozens of times on a
  computer and a phone and checks that the bar stays, no new tabs open and every page shows. Results go to the
  `e2e` branch.
- **The big list** — `check.py` re-checks ~45,000 small-web sites every week.

Everything runs on GitHub Actions and GitHub Pages. No accounts, no tracking. Topics and likes stay on your
device; "Save my link" carries them to another one.
