# zap ⚡

**Press it. Land somewhere new.** → https://pan-data.github.io/zap/

A new StumbleUpon: one button, and you land on a random page of the web — with the zap bar always on top,
so you never have to go back. Like it or not, share it, translate it, pick topics, keep going.

- **74 topics in 11 groups** (Discover, Science & tech, Nature, World & travel, Art & design, Entertainment,
  Books & ideas, Mystery & esoteric, Life, Sports, Money) turn slowly around the button in rings, like a
  roulette: the inner ring clockwise, the next one counter-clockwise, and so on. No topic ever touches another.
- **Translate** — Wikipedia opens the same article in your language right inside zap, videos turn on
  subtitles, and any other site opens translated by Google Translate in a new tab. "Always translate" does it
  on every zap.

## How it stays good

- **Fresh every day** — `fresh.py` reads 240+ news, science, culture and design feeds from around the world,
  140 video channels and what the world is reading on Wikipedia today, then keeps only pages that allow being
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
