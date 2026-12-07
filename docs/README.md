# Connect 4 (web)

Grid Club–styled browser build of the Python Connect 4 FSM game.

## Run locally

Any static server works. From the repo root:

```bash
python3 -m http.server 8080 --directory docs
```

Open [http://localhost:8080](http://localhost:8080).

## Features (parity with the Python app)

- Finite-state machine driver (`MENU` → turns → `CHECK_RESULT` → wins / draw)
- Human vs human, or human (red) vs computer (yellow)
- Easy / Medium (depth 3) / Hard (depth 4, alpha-beta)
- Optional **Context** panel with current state and δ trace
- Drop animation, check hold, and minimum AI think time

## Host on GitHub Pages

1. Push this repository to GitHub.
2. Open **Settings → Pages**.
3. Source: **Deploy from a branch**.
4. Branch: `main`, folder: **/docs**.
5. Save. After a minute the game is at:

   `https://<user>.github.io/<repo>/`
