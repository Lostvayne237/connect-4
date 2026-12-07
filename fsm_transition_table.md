# Connect 4 control machine

M = (Q, Σ, δ, q₀, F)

## Q

`MENU`, `PLAYER1_TURN`, `PLAYER2_TURN`, `AI_THINKING`, `CHECK_RESULT`, `PLAYER1_WINS`, `PLAYER2_WINS`, `DRAW`

## Σ

`START_GAME`, `START_AI_GAME`, `DROP_PIECE`, `MOVE_VALID`, `MOVE_INVALID`, `WIN_FOUND_P1`, `WIN_FOUND_P2`, `BOARD_FULL`, `NO_RESULT_P1`, `NO_RESULT_P2`, `NO_RESULT_AI`, `RESTART`, `QUIT`

Two names from the project brief are several symbols here, because δ has to be a function. From `CHECK_RESULT` a single `WIN_FOUND` cannot lead to both win states, and a single `NO_RESULT` cannot lead to player 1, player 2, and the computer.

| Brief name | Symbols in Σ |
| --- | --- |
| `START_GAME` | `START_GAME`, `START_AI_GAME` |
| `WIN_FOUND` | `WIN_FOUND_P1`, `WIN_FOUND_P2` |
| `NO_RESULT` | `NO_RESULT_P1`, `NO_RESULT_P2`, `NO_RESULT_AI` |

`START_GAME` and `START_AI_GAME` both enter `PLAYER1_TURN`. The driver, not Q, remembers which one it sent, and later emits `NO_RESULT_AI` instead of `NO_RESULT_P2`.

## q₀

`MENU`

## F

`PLAYER1_WINS`, `PLAYER2_WINS`, `DRAW`

## δ

| Current state | Input symbol | Next state |
| --- | --- | --- |
| `MENU` | `START_GAME` | `PLAYER1_TURN` |
| `MENU` | `START_AI_GAME` | `PLAYER1_TURN` |
| `PLAYER1_TURN` | `DROP_PIECE` | `PLAYER1_TURN` |
| `PLAYER1_TURN` | `MOVE_VALID` | `CHECK_RESULT` |
| `PLAYER1_TURN` | `MOVE_INVALID` | `PLAYER1_TURN` |
| `PLAYER1_TURN` | `RESTART` | `PLAYER1_TURN` |
| `PLAYER1_TURN` | `QUIT` | `MENU` |
| `PLAYER2_TURN` | `DROP_PIECE` | `PLAYER2_TURN` |
| `PLAYER2_TURN` | `MOVE_VALID` | `CHECK_RESULT` |
| `PLAYER2_TURN` | `MOVE_INVALID` | `PLAYER2_TURN` |
| `PLAYER2_TURN` | `RESTART` | `PLAYER1_TURN` |
| `PLAYER2_TURN` | `QUIT` | `MENU` |
| `AI_THINKING` | `DROP_PIECE` | `AI_THINKING` |
| `AI_THINKING` | `MOVE_VALID` | `CHECK_RESULT` |
| `AI_THINKING` | `MOVE_INVALID` | `AI_THINKING` |
| `AI_THINKING` | `RESTART` | `PLAYER1_TURN` |
| `AI_THINKING` | `QUIT` | `MENU` |
| `CHECK_RESULT` | `WIN_FOUND_P1` | `PLAYER1_WINS` |
| `CHECK_RESULT` | `WIN_FOUND_P2` | `PLAYER2_WINS` |
| `CHECK_RESULT` | `BOARD_FULL` | `DRAW` |
| `CHECK_RESULT` | `NO_RESULT_P1` | `PLAYER1_TURN` |
| `CHECK_RESULT` | `NO_RESULT_P2` | `PLAYER2_TURN` |
| `CHECK_RESULT` | `NO_RESULT_AI` | `AI_THINKING` |
| `CHECK_RESULT` | `RESTART` | `PLAYER1_TURN` |
| `CHECK_RESULT` | `QUIT` | `MENU` |
| `PLAYER1_WINS` | `RESTART` | `PLAYER1_TURN` |
| `PLAYER1_WINS` | `QUIT` | `MENU` |
| `PLAYER2_WINS` | `RESTART` | `PLAYER1_TURN` |
| `PLAYER2_WINS` | `QUIT` | `MENU` |
| `DRAW` | `RESTART` | `PLAYER1_TURN` |
| `DRAW` | `QUIT` | `MENU` |

Pairs that do not appear in this table are not in δ.
