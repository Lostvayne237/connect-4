"""Connect 4 rules: board, gravity, and win / draw detection.

No pygame, no window, and no finite-state machine. The driver reads an
``Outcome`` and chooses the input symbol for M on its own.
"""

from __future__ import annotations

from enum import Enum, IntEnum

# Standard Connect 4 geometry.
ROWS: int = 6
COLS: int = 7
CONNECT: int = 4

# Empty cell. Players are ``Player`` values 1 and 2, so 0 stays free.
EMPTY: int = 0

# Row 0 is the top of the board, the same direction pygame draws.
# A piece falls to the largest row index whose cell is still empty.


class Player(IntEnum):
    """The two players. Player one (red) moves first."""

    ONE = 1
    TWO = 2


class Outcome(Enum):
    """What the rules say about a position after a drop attempt."""

    INVALID = "INVALID"
    NO_RESULT = "NO_RESULT"
    WIN = "WIN"
    DRAW = "DRAW"


# One step along each of the four lines. The opposite direction is the same
# line, so it is not listed again; each 4-cell window is visited once.
DIRECTIONS: tuple[tuple[int, int], ...] = (
    (0, 1),   # horizontal
    (1, 0),   # vertical
    (1, 1),   # diagonal, down and right
    (1, -1),  # diagonal, down and left
)


class Board:
    """A 7 by 6 Connect 4 grid."""

    def __init__(self, grid: list[list[int]] | None = None) -> None:
        if grid is None:
            self.grid: list[list[int]] = [
                [EMPTY for _ in range(COLS)] for _ in range(ROWS)
            ]
        else:
            if len(grid) != ROWS or any(len(row) != COLS for row in grid):
                raise ValueError(f"grid must be {ROWS} rows by {COLS} columns")
            self.grid = [row[:] for row in grid]

    def clone(self) -> Board:
        """Copy the position. Used by the search so it can try moves."""
        other = object.__new__(Board)
        other.grid = [row[:] for row in self.grid]
        return other

    def cell(self, row: int, col: int) -> int:
        """The piece at ``(row, col)``, or ``EMPTY``."""
        return self.grid[row][col]

    def in_bounds(self, row: int, col: int) -> bool:
        """True when ``(row, col)`` is a real cell."""
        return 0 <= row < ROWS and 0 <= col < COLS

    def can_drop(self, col: int) -> bool:
        """True when ``col`` is on the board and its top cell is empty."""
        return 0 <= col < COLS and self.grid[0][col] == EMPTY

    def valid_columns(self) -> list[int]:
        """Columns that can still accept a piece, left to right."""
        return [col for col in range(COLS) if self.can_drop(col)]

    def is_full(self) -> bool:
        """True when every column is full."""
        return all(self.grid[0][col] != EMPTY for col in range(COLS))

    def landing_row(self, col: int) -> int | None:
        """The row a piece would fall to, or None if the drop is illegal.

        Does not change the board. The UI uses this to animate the fall
        before the piece is committed.
        """
        if not self.can_drop(col):
            return None
        for row in range(ROWS - 1, -1, -1):
            if self.grid[row][col] == EMPTY:
                return row
        return None

    def drop(self, col: int, player: Player | int) -> int | None:
        """Place ``player`` in ``col``. Return the landing row, or None if illegal."""
        row = self.landing_row(col)
        if row is None:
            return None
        self.grid[row][col] = int(player)
        return row

    def winning_cells(self) -> list[tuple[int, int]] | None:
        """Return four cells that form a connect, or None if nobody has one.

        Horizontal, vertical, and both diagonals are checked. If several
        lines exist, the first one in row-major order is returned. Four
        cells are enough for the UI highlight.
        """
        for row in range(ROWS):
            for col in range(COLS):
                player = self.grid[row][col]
                if player == EMPTY:
                    continue
                for dr, dc in DIRECTIONS:
                    line = self._window(row, col, dr, dc, player)
                    if line is not None:
                        return line
        return None

    def _window(
        self,
        row: int,
        col: int,
        dr: int,
        dc: int,
        player: int,
    ) -> list[tuple[int, int]] | None:
        """The next ``CONNECT`` cells in one direction, if they all match."""
        cells: list[tuple[int, int]] = []
        for step in range(CONNECT):
            r = row + dr * step
            c = col + dc * step
            if not self.in_bounds(r, c) or self.grid[r][c] != player:
                return None
            cells.append((r, c))
        return cells

    def connects_at(self, row: int, col: int) -> bool:
        """True when the piece already at ``(row, col)`` completes four in a row.

        Counts outward in all four directions. The search uses this instead of
        scanning the whole board after every tried move.
        """
        player = self.grid[row][col]
        if player == EMPTY:
            return False
        for dr, dc in DIRECTIONS:
            count = 1
            for sign in (1, -1):
                r = row
                c = col
                for _step in range(CONNECT - 1):
                    r += dr * sign
                    c += dc * sign
                    if not self.in_bounds(r, c) or self.grid[r][c] != player:
                        break
                    count += 1
            if count >= CONNECT:
                return True
        return False

    def winner(self) -> int | None:
        """The player id who has four in a row, or None."""
        cells = self.winning_cells()
        if cells is None:
            return None
        row, col = cells[0]
        return self.grid[row][col]

    def classify(self) -> Outcome:
        """Classify the current position.

        A connect is a win even when the board is also full. Draw is only
        a full board with no connect. ``INVALID`` is not produced here; it
        describes a rejected drop, which never changes the position.
        """
        if self.winning_cells() is not None:
            return Outcome.WIN
        if self.is_full():
            return Outcome.DRAW
        return Outcome.NO_RESULT

    def __str__(self) -> str:
        """A compact picture of the grid, top row first. ``.`` is empty."""
        lines: list[str] = []
        for row in self.grid:
            lines.append(
                " ".join("." if cell == EMPTY else str(cell) for cell in row)
            )
        return "\n".join(lines)


def apply_move(
    board: Board,
    col: int,
    player: Player | int,
) -> tuple[Outcome, int | None]:
    """Drop ``player`` into ``col`` if that column can take a piece.

    Returns ``(INVALID, None)`` when the column is full or off the board.
    Otherwise returns the classification of the position after the drop
    and the row the piece landed in.
    """
    row = board.drop(col, player)
    if row is None:
        return Outcome.INVALID, None
    return board.classify(), row


def other_player(player: Player | int) -> int:
    """The opponent of ``player``."""
    if int(player) == int(Player.ONE):
        return int(Player.TWO)
    if int(player) == int(Player.TWO):
        return int(Player.ONE)
    raise ValueError(f"player must be 1 or 2, got {player}")
