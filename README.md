# Connect 4

A Connect 4 game whose **flow** is an explicit finite-state machine, for a Theory of Computation project. The rules (board, gravity, wins, draws) do not know about pygame, and the transition function does not look at the board. The driver turns what the rules observed into an input symbol and calls one function, `FSM.transition`.

## Setup

From this directory:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Web version

A browser build (same FSM, AI, and optional Context panel) lives in `docs/` and uses the Grid Club UI look:

```bash
python3 -m http.server 8080 --directory docs
```

Then open [http://localhost:8080](http://localhost:8080). To publish it, push to GitHub and set **Settings → Pages** to deploy the `/docs` folder from `main`. Details: [docs/README.md](docs/README.md).

## Run the pygame game

```bash
python -m connect4.main
```

`python -m connect4` does the same thing.

The terminal prints every accepted step as `δ(state, symbol) = next`. The state-machine panel is optional and starts closed. Press `C`, or the Context button, to open it. It shows the current state and the last 8 transitions. `CHECK_RESULT` stays on screen for a moment after each piece lands, and `AI_THINKING` stays up while the computer searches.

| Action | How |
| --- | --- |
| Drop a piece | Click a column, or press `1`–`7` |
| Restart | Restart button, or `R` |
| Back to the menu | Menu button, or `M` |
| State machine | Context button, or `C` |
| Quit | Quit button, `Q`, or `Esc` |

Human vs human, or human (red) vs the computer (yellow). Easy plays a random legal column. Medium searches to depth 3. Hard searches to depth 4, with alpha-beta pruning. The heuristic scores every window of four cells and prefers the center columns.

## Tests

```bash
pytest
```

Covers horizontal, vertical, and both diagonal wins, draws, a full column, valid and undefined transitions, the computer's immediate win and block, and the driver that feeds symbols to the machine.

## Transition table and state diagram

```bash
python -m connect4.export_fsm
```

This prints δ as a text table and as Markdown, and writes:

- `fsm_transition_table.md`
- `fsm_diagram.dot`

If Graphviz is installed it also writes `fsm_diagram.png`. On macOS:

```bash
brew install graphviz
python -m connect4.export_fsm
```

The diagram is generated from the same dictionary the game uses. Accepting states are drawn with a double outline.

## Formal model

The definition lives in the docstring at the top of `connect4/fsm.py`. In short:

```text
M = (Q, Σ, δ, q0, F)

Q  = {MENU, PLAYER1_TURN, PLAYER2_TURN, AI_THINKING, CHECK_RESULT,
      PLAYER1_WINS, PLAYER2_WINS, DRAW}
q0 = MENU
F  = {PLAYER1_WINS, PLAYER2_WINS, DRAW}
```

δ is the dictionary `DELTA`. After the machine is built, the current state changes only inside `FSM.transition`.

Σ uses the events from the assignment. Two of those names are more than one symbol, because a transition function maps each pair `(state, symbol)` to only one next state:

- `WIN_FOUND` is `WIN_FOUND_P1` and `WIN_FOUND_P2`, so `CHECK_RESULT` can reach the right accepting state.
- `NO_RESULT` is `NO_RESULT_P1`, `NO_RESULT_P2`, and `NO_RESULT_AI`, so the same state can hand the turn to player 1, player 2, or the computer.
- `START_AI_GAME` is the computer-mode counterpart of `START_GAME`. Both enter `PLAYER1_TURN`. The driver remembers which symbol it sent (that memory is not part of Q) and later emits `NO_RESULT_AI` instead of `NO_RESULT_P2`.

A pair with no row in δ is not a transition. The game is built in strict mode, so an undefined symbol raises `InvalidTransitionError`. A non-strict machine logs it, records it as rejected, and stays put. Rejected pairs are not self-loops of δ. `MOVE_INVALID` is a real self-loop: it is in the table.

The fall animation and the short pauses on `CHECK_RESULT` and `AI_THINKING` are only there so those states can be seen. They are not extra states.

## Layout

| File | Role |
| --- | --- |
| `connect4/fsm.py` | The machine: Q, Σ, δ, q0, F, and `transition` |
| `connect4/game_logic.py` | Board, gravity, wins, draws |
| `connect4/ai.py` | Random play, and minimax with alpha-beta |
| `connect4/main.py` | Driver (which symbol to feed) and entry point |
| `connect4/ui_pygame.py` | Window, board, and the live trace |
| `connect4/export_fsm.py` | Table and Graphviz diagram |
| `tests/test_game.py` | Pytest |
