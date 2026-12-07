"""Driver and entry point.

The driver owns the board and remembers whether the computer is playing.
It does not decide the next state itself. It turns a click or a search
result into a symbol and calls ``FSM.transition``, which is δ.

Run from the project root:

    python -m connect4.main
"""

from __future__ import annotations

from connect4.ai import Difficulty
from connect4.fsm import (
    Event,
    State,
    TransitionRecord,
    build_connect4_fsm,
    resolution_event,
)
from connect4.game_logic import Board, Outcome, apply_move


class Match:
    """One game: a board plus the control machine that is reading its events.

    ``versus_ai`` is driver memory. It is not a state in Q. After player 1
    moves and nothing has won, the driver emits ``NO_RESULT_AI`` when this
    flag is set and ``NO_RESULT_P2`` otherwise. See the formal definition
    in ``fsm.py``.
    """

    def __init__(self, *, trace: bool = False, strict: bool = True) -> None:
        self.board: Board = Board()
        self.fsm = build_connect4_fsm(strict=strict, trace=trace)
        self.versus_ai: bool = False
        self.difficulty: Difficulty | None = None
        self.winning_cells: list[tuple[int, int]] | None = None
        self.pending_col: int | None = None
        self.pending_player: int | None = None
        self.pending_outcome: Outcome | None = None
        self.note: str = ""

    @property
    def state(self) -> State:
        """Current state of M. Convenience for the UI."""
        return self.fsm.state

    def accepted_history(self) -> list[TransitionRecord]:
        """Steps that are really in δ. Rejected symbols are left out."""
        return [step for step in self.fsm.history if step.accepted]

    def human_can_play(self) -> bool:
        """True when a human is allowed to choose a column."""
        if self.pending_col is not None:
            return False
        if self.state is State.PLAYER1_TURN:
            return True
        return self.state is State.PLAYER2_TURN and not self.versus_ai

    def start_pvp(self) -> None:
        """Emit START_GAME. Defined only from MENU (q0)."""
        if self.state is not State.MENU:
            raise RuntimeError("START_GAME is only defined from MENU")
        self._reset_position()
        self.versus_ai = False
        self.difficulty = None
        self.fsm.transition(Event.START_GAME)

    def start_ai(self, difficulty: Difficulty) -> None:
        """Emit START_AI_GAME and remember the difficulty outside Q."""
        if self.state is not State.MENU:
            raise RuntimeError("START_AI_GAME is only defined from MENU")
        self._reset_position()
        self.versus_ai = True
        self.difficulty = difficulty
        self.fsm.transition(Event.START_AI_GAME)

    def request_drop(self, col: int) -> int | None:
        """A human chose ``col``.

        Emits DROP_PIECE, then MOVE_INVALID if the column cannot take a
        piece. A legal column is not placed yet: the UI animates the fall
        and calls ``land``, which emits MOVE_VALID.

        Returns the row the piece will land on, or None if the drop was
        rejected or it is not a human's turn.
        """
        if self.pending_col is not None:
            return None
        if self.state is State.PLAYER1_TURN:
            player = 1
        elif self.state is State.PLAYER2_TURN and not self.versus_ai:
            player = 2
        else:
            return None

        # δ(turn, DROP_PIECE) = turn. The request itself does not commit.
        self.fsm.transition(Event.DROP_PIECE)
        row = self.board.landing_row(col)
        if row is None:
            self.fsm.transition(Event.MOVE_INVALID)
            self.note = "That column is full" if 0 <= col < 7 else "Illegal column"
            return None
        self.note = ""
        self.pending_col = col
        self.pending_player = player
        return row

    def begin_ai_drop(self, col: int) -> int | None:
        """The search chose ``col`` while the machine is in AI_THINKING."""
        if self.state is not State.AI_THINKING or self.pending_col is not None:
            return None
        self.fsm.transition(Event.DROP_PIECE)
        row = self.board.landing_row(col)
        if row is None:
            self.fsm.transition(Event.MOVE_INVALID)
            self.note = "Computer chose a full column"
            return None
        self.note = ""
        self.pending_col = col
        self.pending_player = 2
        return row

    def land(self) -> None:
        """Commit the pending piece and emit MOVE_VALID, entering CHECK_RESULT."""
        if self.pending_col is None or self.pending_player is None:
            raise RuntimeError("land() called with no pending drop")
        col = self.pending_col
        player = self.pending_player
        self.pending_col = None
        outcome, _row = apply_move(self.board, col, player)
        self.pending_outcome = outcome
        if outcome is Outcome.INVALID:
            self.pending_player = None
            self.pending_outcome = None
            self.fsm.transition(Event.MOVE_INVALID)
            self.note = "That column is full"
            return
        if outcome is Outcome.WIN:
            self.winning_cells = self.board.winning_cells()
        else:
            self.winning_cells = None
        self.note = ""
        # δ(turn or AI_THINKING, MOVE_VALID) = CHECK_RESULT.
        self.fsm.transition(Event.MOVE_VALID)

    def leave_check(self) -> None:
        """Emit the observation symbol that leaves CHECK_RESULT.

        Which symbol is used (a refinement of WIN_FOUND, BOARD_FULL, or
        NO_RESULT) is decided by ``resolution_event``. Applying it is still
        a single call to δ.
        """
        if self.state is not State.CHECK_RESULT:
            raise RuntimeError("leave_check() is only defined in CHECK_RESULT")
        if self.pending_outcome is None or self.pending_player is None:
            raise RuntimeError("leave_check() with nothing to resolve")
        event = resolution_event(
            win=self.pending_outcome is Outcome.WIN,
            draw=self.pending_outcome is Outcome.DRAW,
            mover=self.pending_player,
            versus_ai=self.versus_ai,
        )
        self.pending_outcome = None
        self.pending_player = None
        self.fsm.transition(event)

    def restart(self) -> None:
        """Emit RESTART. The mode remembered by the driver is kept."""
        if self.state is State.MENU:
            return
        self._reset_position()
        self.fsm.transition(Event.RESTART)

    def back_to_menu(self) -> None:
        """Emit QUIT, which returns the machine to q0."""
        if self.state is State.MENU:
            return
        self._reset_position()
        self.versus_ai = False
        self.difficulty = None
        self.fsm.transition(Event.QUIT)

    def status(self) -> str:
        """Short line for the board, derived from the current state."""
        if self.state is State.MENU:
            return "Choose a mode"
        if self.state is State.PLAYER1_TURN:
            return "Red to move"
        if self.state is State.PLAYER2_TURN:
            return "Yellow to move"
        if self.state is State.AI_THINKING:
            return "Computer is thinking"
        if self.state is State.CHECK_RESULT:
            return "Checking the board"
        if self.state is State.PLAYER1_WINS:
            return "Red wins"
        if self.state is State.PLAYER2_WINS:
            return "Computer wins" if self.versus_ai else "Yellow wins"
        if self.state is State.DRAW:
            return "Draw — the board is full"
        return self.state.value

    def mode_label(self) -> str:
        """What the driver remembers. This is outside Q; say so in the UI."""
        if self.state is State.MENU:
            return "no game in progress"
        if self.versus_ai:
            label = self.difficulty.menu_label if self.difficulty is not None else "computer"
            return f"versus computer · {label}"
        return "human vs human"

    def _reset_position(self) -> None:
        """Clear the board and any piece that was mid-fall. Does not touch M."""
        self.board = Board()
        self.winning_cells = None
        self.pending_col = None
        self.pending_player = None
        self.pending_outcome = None
        self.note = ""


def main() -> None:
    """Open the pygame UI. Imported lazily so tests can import ``Match``."""
    import logging

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    print("Connect 4")
    print("q0 = MENU    F = {PLAYER1_WINS, PLAYER2_WINS, DRAW}")
    print("Each line below is one application of δ.")
    from connect4.ui_pygame import run_game

    run_game(Match)


if __name__ == "__main__":
    main()
