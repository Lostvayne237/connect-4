"""Computer opponent: random play, or minimax with alpha-beta pruning.

Hard searches to depth 4. Medium searches to depth 3. Easy picks a legal
column uniformly at random and does not look ahead.

The evaluation counts every window of four cells and adds a bonus for
pieces in the center columns, so equal-looking positions prefer the center.
Terminal wins and losses are scored far outside the heuristic range, and a
sooner win (or a later loss) scores better than a slower one.
"""

from __future__ import annotations

import random
from enum import Enum

from connect4.game_logic import COLS, CONNECT, ROWS, Board, Player, other_player

# Larger than any heuristic total, smaller than the terminal win magnitude.
_WIN_SCORE: int = 1_000_000
_INF: int = 10**9

# Tried first inside the search so alpha-beta cuts sooner, and so a tied
# position keeps the center column.
_COLUMN_PRIORITY: tuple[int, ...] = (3, 2, 4, 1, 5, 0, 6)

# Added once per piece. Index 3 is the center column.
_CENTER_WEIGHT: tuple[int, ...] = (2, 3, 5, 8, 5, 3, 2)


class Difficulty(Enum):
    """How the computer chooses a column."""

    EASY = "easy"
    MEDIUM = "medium"
    HARD = "hard"

    @property
    def search_depth(self) -> int | None:
        """Plies to search, or None when the mode does not search."""
        if self is Difficulty.EASY:
            return None
        if self is Difficulty.MEDIUM:
            return 3
        return 4

    @property
    def menu_label(self) -> str:
        """Text for the difficulty control on the menu."""
        if self is Difficulty.EASY:
            return "Easy — random"
        if self is Difficulty.MEDIUM:
            return "Medium — depth 3"
        return "Hard — depth 4"


def choose_move(
    board: Board,
    player: Player | int,
    difficulty: Difficulty,
    rng: random.Random | None = None,
) -> int:
    """Return a legal column for ``player``.

    ``rng`` is used only by easy mode, so tests can force a choice.
    The search always plays as ``player`` (the maximizer) against
    ``other_player``.
    """
    moves = ordered_columns(board)
    if not moves:
        raise ValueError("choose_move called on a board with no legal column")
    if difficulty is Difficulty.EASY:
        picker = rng if rng is not None else random
        return int(picker.choice(moves))
    depth = difficulty.search_depth
    if depth is None:
        raise ValueError(f"{difficulty} has no search depth")
    column, _score = _minimax(
        board,
        depth,
        -_INF,
        _INF,
        True,
        int(player),
        None,
        None,
    )
    if column is None:
        return moves[0]
    return column


def ordered_columns(board: Board) -> list[int]:
    """Legal columns, center first."""
    valid = set(board.valid_columns())
    return [col for col in _COLUMN_PRIORITY if col in valid]


def evaluate_position(board: Board, player: Player | int) -> int:
    """Heuristic for non-terminal positions, from ``player``'s point of view.

    Positive means the position looks better for ``player``. Every line of
    four cells is scored, and pieces closer to the center add a bonus.
    """
    ai = int(player)
    opponent = other_player(ai)
    grid = board.grid
    score = 0

    for row in range(ROWS):
        for col in range(COLS):
            piece = grid[row][col]
            if piece == ai:
                score += _CENTER_WEIGHT[col]
            elif piece == opponent:
                score -= _CENTER_WEIGHT[col]

    for row in range(ROWS):
        for col in range(COLS - CONNECT + 1):
            window = [grid[row][col + step] for step in range(CONNECT)]
            score += _score_window(window, ai, opponent)

    for col in range(COLS):
        for row in range(ROWS - CONNECT + 1):
            window = [grid[row + step][col] for step in range(CONNECT)]
            score += _score_window(window, ai, opponent)

    for row in range(ROWS - CONNECT + 1):
        for col in range(COLS - CONNECT + 1):
            window = [grid[row + step][col + step] for step in range(CONNECT)]
            score += _score_window(window, ai, opponent)

    for row in range(ROWS - CONNECT + 1):
        for col in range(CONNECT - 1, COLS):
            window = [grid[row + step][col - step] for step in range(CONNECT)]
            score += _score_window(window, ai, opponent)

    return score


def _score_window(window: list[int], player: int, opponent: int) -> int:
    """Score one four-cell window. A blocked window (both colors) is 0."""
    mine = window.count(player)
    theirs = window.count(opponent)
    if mine and theirs:
        return 0
    if mine == 4:
        return 100
    if mine == 3:
        return 50
    if mine == 2:
        return 10
    if theirs == 3:
        return -50
    if theirs == 2:
        return -10
    return 0


def _minimax(
    board: Board,
    depth: int,
    alpha: int,
    beta: int,
    maximizing: bool,
    ai_player: int,
    last_row: int | None,
    last_col: int | None,
) -> tuple[int | None, int]:
    """Minimax with alpha-beta pruning.

    Returns ``(column, score)`` from the root's point of view. ``column`` is
    the move chosen in *this* position; callers above keep their own column.
    ``last_row`` / ``last_col`` are the piece just played, used to detect a
    terminal connect without scanning the whole grid.

    Alpha-beta drops branches that cannot change the value already found.
    On every line that is fully searched, the value matches plain minimax.
    """
    if last_row is not None and last_col is not None and board.connects_at(last_row, last_col):
        winner = board.grid[last_row][last_col]
        # ``depth`` still to go: a larger value means the connect happened sooner.
        if winner == ai_player:
            return None, _WIN_SCORE + depth
        return None, -(_WIN_SCORE + depth)

    if board.is_full():
        return None, 0
    if depth == 0:
        return None, evaluate_position(board, ai_player)

    moves = ordered_columns(board)
    if not moves:
        return None, 0

    if maximizing:
        best_score = -_INF
        best_col = moves[0]
        for col in moves:
            child = board.clone()
            row = child.drop(col, ai_player)
            _ignored, score = _minimax(
                child, depth - 1, alpha, beta, False, ai_player, row, col
            )
            if score > best_score:
                best_score = score
                best_col = col
            alpha = max(alpha, best_score)
            if alpha >= beta:
                break
        return best_col, best_score

    human = other_player(ai_player)
    best_score = _INF
    best_col = moves[0]
    for col in moves:
        child = board.clone()
        row = child.drop(col, human)
        _ignored, score = _minimax(
            child, depth - 1, alpha, beta, True, ai_player, row, col
        )
        if score < best_score:
            best_score = score
            best_col = col
        beta = min(beta, best_score)
        if alpha >= beta:
            break
    return best_col, best_score
