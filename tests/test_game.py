"""Tests for the rules engine and the control finite-state machine.

Win tests play through ``apply_move`` so gravity is part of the check,
and they assert the position is not already won before the last move.
"""

from __future__ import annotations

import pytest

import random

from connect4.ai import Difficulty, choose_move, evaluate_position
from connect4.fsm import (
    ACCEPTING,
    DELTA,
    Q,
    Q0,
    SIGMA,
    Event,
    InvalidTransitionError,
    State,
    build_connect4_fsm,
    resolution_event,
)
from connect4.game_logic import (
    COLS,
    ROWS,
    Board,
    Outcome,
    Player,
    apply_move,
)


def play_moves(columns: list[int]) -> tuple[Board, Outcome]:
    """Play ``columns`` alternating from player 1. Fail if an earlier move wins."""
    board = Board()
    player = Player.ONE
    last = Outcome.NO_RESULT
    for index, col in enumerate(columns):
        last, _row = apply_move(board, col, player)
        if index < len(columns) - 1:
            assert last is Outcome.NO_RESULT, (
                f"game ended on move {index + 1} ({last}) before the script finished\n{board}"
            )
        player = Player.TWO if player is Player.ONE else Player.ONE
    return board, last


def test_piece_falls_to_the_lowest_empty_row() -> None:
    board = Board()
    assert board.drop(3, Player.ONE) == ROWS - 1
    assert board.drop(3, Player.TWO) == ROWS - 2
    assert board.cell(ROWS - 1, 3) == int(Player.ONE)
    assert board.cell(ROWS - 2, 3) == int(Player.TWO)
    assert board.cell(0, 3) == 0


def test_horizontal_win() -> None:
    # Player 1 takes the whole bottom row: 0,1,2,3. Player 2 stacks above.
    board, outcome = play_moves([0, 0, 1, 1, 2, 2, 3])
    assert outcome is Outcome.WIN
    assert board.winner() == int(Player.ONE)
    cells = board.winning_cells()
    assert cells is not None
    assert set(cells) == {(ROWS - 1, 0), (ROWS - 1, 1), (ROWS - 1, 2), (ROWS - 1, 3)}


def test_vertical_win() -> None:
    # Four player-1 pieces in column 0, with player 2 answering in column 1.
    board, outcome = play_moves([0, 1, 0, 1, 0, 1, 0])
    assert outcome is Outcome.WIN
    assert board.winner() == int(Player.ONE)
    cells = board.winning_cells()
    assert cells is not None
    assert set(cells) == {(5, 0), (4, 0), (3, 0), (2, 0)}


def test_diagonal_down_left_win() -> None:
    # (5,0), (4,1), (3,2), (2,3): direction (1, -1) read from the top of the line.
    board, outcome = play_moves([0, 1, 1, 2, 2, 3, 2, 3, 3, 0, 3])
    assert outcome is Outcome.WIN
    assert board.winner() == int(Player.ONE)
    cells = board.winning_cells()
    assert cells is not None
    assert set(cells) == {(5, 0), (4, 1), (3, 2), (2, 3)}


def test_diagonal_down_right_win() -> None:
    # Mirror of the previous line: (5,6), (4,5), (3,4), (2,3).
    board, outcome = play_moves([6, 5, 5, 4, 4, 3, 4, 3, 3, 6, 3])
    assert outcome is Outcome.WIN
    assert board.winner() == int(Player.ONE)
    cells = board.winning_cells()
    assert cells is not None
    assert set(cells) == {(5, 6), (4, 5), (3, 4), (2, 3)}


def test_full_column_is_rejected() -> None:
    board = Board()
    for turn in range(ROWS):
        player = Player.ONE if turn % 2 == 0 else Player.TWO
        outcome, row = apply_move(board, 0, player)
        assert outcome is not Outcome.INVALID
        assert row == ROWS - 1 - turn
    outcome, row = apply_move(board, 0, Player.ONE)
    assert outcome is Outcome.INVALID
    assert row is None
    # The rejected drop did not change the column, and other columns still work.
    assert board.cell(0, 0) != 0
    assert board.can_drop(1)
    assert apply_move(board, -1, Player.ONE)[0] is Outcome.INVALID
    assert apply_move(board, COLS, Player.ONE)[0] is Outcome.INVALID


def test_draw_when_the_board_is_full_with_no_connect() -> None:
    # Top row first. The top four rows are paired stripes; the bottom two
    # rows are shifted so no horizontal, vertical, or diagonal run hits four.
    grid = [
        [1, 2, 1, 2, 1, 2, 1],
        [1, 2, 1, 2, 1, 2, 1],
        [2, 1, 2, 1, 2, 1, 2],
        [2, 1, 2, 1, 2, 1, 2],
        [1, 1, 2, 2, 1, 1, 2],
        [2, 2, 1, 1, 2, 2, 1],
    ]
    board = Board(grid)
    assert board.is_full()
    assert board.winning_cells() is None
    assert board.classify() is Outcome.DRAW


def test_connect_on_a_full_board_is_a_win_not_a_draw() -> None:
    grid = [
        [1, 2, 1, 2, 1, 2, 1],
        [1, 2, 1, 2, 1, 2, 1],
        [2, 1, 2, 1, 2, 1, 2],
        [2, 1, 2, 1, 2, 1, 2],
        [1, 1, 2, 2, 1, 1, 2],
        [1, 1, 1, 1, 2, 2, 2],
    ]
    board = Board(grid)
    assert board.is_full()
    assert board.classify() is Outcome.WIN
    assert board.winner() == int(Player.ONE)


def test_connects_at_matches_the_winning_line() -> None:
    scripts = (
        [0, 0, 1, 1, 2, 2, 3],
        [0, 1, 0, 1, 0, 1, 0],
        [0, 1, 1, 2, 2, 3, 2, 3, 3, 0, 3],
        [6, 5, 5, 4, 4, 3, 4, 3, 3, 6, 3],
    )
    for columns in scripts:
        board, outcome = play_moves(columns)
        assert outcome is Outcome.WIN
        cells = board.winning_cells()
        assert cells is not None
        for row, col in cells:
            assert board.connects_at(row, col)
        assert board.cell(0, 0) == 0
        assert board.connects_at(0, 0) is False


def test_formal_components_match_the_definition() -> None:
    assert Q0 is State.MENU
    assert ACCEPTING == {State.PLAYER1_WINS, State.PLAYER2_WINS, State.DRAW}
    assert State.CHECK_RESULT in Q
    assert State.AI_THINKING in Q
    # Every required brief name is a state.
    for name in (
        "MENU",
        "PLAYER1_TURN",
        "PLAYER2_TURN",
        "CHECK_RESULT",
        "PLAYER1_WINS",
        "PLAYER2_WINS",
        "DRAW",
        "AI_THINKING",
    ):
        assert State(name) in Q
    for (source, event), target in DELTA.items():
        assert source in Q
        assert event in SIGMA
        assert target in Q
    machine = build_connect4_fsm()
    assert machine.state is Q0
    assert machine.is_accepting() is False


def test_valid_transition_updates_state_and_history() -> None:
    machine = build_connect4_fsm(strict=True)
    assert machine.transition(Event.START_GAME) is State.PLAYER1_TURN
    assert machine.state is State.PLAYER1_TURN
    step = machine.history[-1]
    assert step.as_tuple() == (State.MENU, Event.START_GAME, State.PLAYER1_TURN)
    assert step.accepted is True

    machine.transition(Event.DROP_PIECE)
    machine.transition(Event.MOVE_INVALID)
    assert machine.state is State.PLAYER1_TURN
    assert machine.history[-1].as_tuple() == (
        State.PLAYER1_TURN,
        Event.MOVE_INVALID,
        State.PLAYER1_TURN,
    )

    machine.transition(Event.MOVE_VALID)
    assert machine.state is State.CHECK_RESULT
    machine.transition(Event.WIN_FOUND_P1)
    assert machine.state is State.PLAYER1_WINS
    assert machine.is_accepting() is True


def test_paths_into_each_accepting_state() -> None:
    player1 = build_connect4_fsm(strict=True)
    player1.transition(Event.START_GAME)
    player1.transition(Event.MOVE_VALID)
    player1.transition(Event.WIN_FOUND_P1)
    assert player1.state is State.PLAYER1_WINS

    player2 = build_connect4_fsm(strict=True)
    player2.transition(Event.START_GAME)
    player2.transition(Event.MOVE_VALID)
    player2.transition(Event.NO_RESULT_P2)
    player2.transition(Event.MOVE_VALID)
    player2.transition(Event.WIN_FOUND_P2)
    assert player2.state is State.PLAYER2_WINS

    draw = build_connect4_fsm(strict=True)
    draw.transition(Event.START_AI_GAME)
    draw.transition(Event.MOVE_VALID)
    draw.transition(Event.NO_RESULT_AI)
    assert draw.state is State.AI_THINKING
    draw.transition(Event.MOVE_VALID)
    draw.transition(Event.BOARD_FULL)
    assert draw.state is State.DRAW
    assert draw.is_accepting() is True


def test_restart_and_quit() -> None:
    machine = build_connect4_fsm(strict=True)
    machine.transition(Event.START_GAME)
    machine.transition(Event.QUIT)
    assert machine.state is State.MENU
    machine.transition(Event.START_AI_GAME)
    machine.transition(Event.MOVE_VALID)
    machine.transition(Event.WIN_FOUND_P1)
    machine.transition(Event.RESTART)
    assert machine.state is State.PLAYER1_TURN
    assert machine.is_accepting() is False


def test_undefined_transition_raises_in_strict_mode() -> None:
    machine = build_connect4_fsm(strict=True)
    with pytest.raises(InvalidTransitionError) as caught:
        machine.transition(Event.DROP_PIECE)
    message = str(caught.value)
    assert "MENU" in message
    assert "DROP_PIECE" in message
    assert machine.state is State.MENU
    assert machine.history[-1].accepted is False


def test_undefined_transition_is_ignored_and_logged_when_not_strict(
    caplog: pytest.LogCaptureFixture,
) -> None:
    machine = build_connect4_fsm(strict=False)
    with caplog.at_level("WARNING"):
        result = machine.transition(Event.BOARD_FULL)
    assert result is State.MENU
    assert machine.state is State.MENU
    assert machine.history[-1].accepted is False
    assert machine.history[-1].as_tuple() == (State.MENU, Event.BOARD_FULL, State.MENU)
    assert any("undefined transition" in rec.message for rec in caplog.records)


def test_resolution_event_encodes_the_observation() -> None:
    assert resolution_event(win=True, draw=True, mover=1, versus_ai=False) is Event.WIN_FOUND_P1
    assert resolution_event(win=True, draw=False, mover=2, versus_ai=True) is Event.WIN_FOUND_P2
    assert resolution_event(win=False, draw=True, mover=2, versus_ai=True) is Event.BOARD_FULL
    assert resolution_event(win=False, draw=False, mover=1, versus_ai=False) is Event.NO_RESULT_P2
    assert resolution_event(win=False, draw=False, mover=1, versus_ai=True) is Event.NO_RESULT_AI
    assert resolution_event(win=False, draw=False, mover=2, versus_ai=True) is Event.NO_RESULT_P1


def test_heuristic_prefers_the_center_column() -> None:
    center = Board()
    edge = Board()
    assert center.drop(3, Player.TWO) is not None
    assert edge.drop(0, Player.TWO) is not None
    assert evaluate_position(center, Player.TWO) > evaluate_position(edge, Player.TWO)


def test_easy_ai_can_be_forced_and_stays_legal() -> None:
    board = Board()
    board.drop(0, Player.ONE)

    class PickLast(random.Random):
        def choice(self, seq):  # type: ignore[no-untyped-def]
            return seq[-1]

    chosen = choose_move(board, Player.TWO, Difficulty.EASY, rng=PickLast())
    assert chosen == board.valid_columns()[-1]
    assert chosen in board.valid_columns()


def test_ai_takes_the_only_open_column() -> None:
    board = Board()
    for col in range(COLS):
        if col == 4:
            continue
        for row in range(ROWS):
            board.grid[row][col] = 1 if (row + col) % 2 == 0 else 2
    assert board.valid_columns() == [4]
    assert choose_move(board, Player.TWO, Difficulty.EASY) == 4
    assert choose_move(board, Player.TWO, Difficulty.HARD) == 4


def test_hard_ai_takes_an_immediate_win() -> None:
    board = Board()
    for col in range(3):
        assert board.drop(col, Player.TWO) == ROWS - 1
    assert choose_move(board, Player.TWO, Difficulty.HARD) == 3
    assert choose_move(board, Player.TWO, Difficulty.MEDIUM) == 3


def test_hard_ai_blocks_an_immediate_loss() -> None:
    board = Board()
    for col in range(3):
        assert board.drop(col, Player.ONE) == ROWS - 1
    assert choose_move(board, Player.TWO, Difficulty.HARD) == 3
    assert choose_move(board, Player.TWO, Difficulty.MEDIUM) == 3


def test_driver_plays_a_horizontal_win() -> None:
    from connect4.main import Match

    match = Match(trace=False, strict=True)
    match.start_pvp()
    for col in (0, 0, 1, 1, 2, 2, 3):
        assert match.request_drop(col) is not None
        match.land()
        assert match.state is State.CHECK_RESULT
        match.leave_check()
    assert match.state is State.PLAYER1_WINS
    assert match.winning_cells is not None
    assert len(match.winning_cells) == 4
    assert match.fsm.is_accepting() is True


def test_driver_rejects_a_full_column_with_move_invalid() -> None:
    from connect4.main import Match

    match = Match(trace=False, strict=True)
    match.start_pvp()
    for _turn in range(ROWS):
        assert match.request_drop(0) is not None
        match.land()
        match.leave_check()
    assert match.state is State.PLAYER1_TURN
    assert match.request_drop(0) is None
    assert match.state is State.PLAYER1_TURN
    rejected = match.fsm.history[-1]
    assert rejected.event is Event.MOVE_INVALID
    assert rejected.accepted is True
    assert rejected.target is State.PLAYER1_TURN


def test_driver_ai_turn_uses_no_result_ai() -> None:
    from connect4.main import Match

    match = Match(trace=False, strict=True)
    match.start_ai(Difficulty.EASY)
    assert match.fsm.history[-1].event is Event.START_AI_GAME
    assert match.request_drop(3) is not None
    match.land()
    match.leave_check()
    assert match.state is State.AI_THINKING
    assert match.fsm.history[-1].event is Event.NO_RESULT_AI
    assert match.begin_ai_drop(2) is not None
    match.land()
    match.leave_check()
    assert match.state is State.PLAYER1_TURN
    assert match.fsm.history[-1].event is Event.NO_RESULT_P1


def test_driver_restart_keeps_mode_and_quit_returns_to_menu() -> None:
    from connect4.main import Match

    match = Match(trace=False, strict=True)
    match.start_ai(Difficulty.HARD)
    assert match.request_drop(0) is not None
    match.land()
    match.leave_check()
    match.restart()
    assert match.state is State.PLAYER1_TURN
    assert match.versus_ai is True
    assert match.difficulty is Difficulty.HARD
    assert match.winning_cells is None
    assert all(match.board.cell(row, col) == 0 for row in range(ROWS) for col in range(COLS))
    match.back_to_menu()
    assert match.state is State.MENU
    assert match.versus_ai is False


def test_export_matches_the_transition_function(tmp_path) -> None:  # type: ignore[no-untyped-def]
    from connect4.export_fsm import dot_source, format_markdown, format_text_table, write_dot

    text = format_text_table()
    markdown = format_markdown()
    for (source, event), target in DELTA.items():
        assert source.value in text
        assert event.value in text
        assert target.value in text
        assert f"| `{source.value}` | `{event.value}` | `{target.value}` |" in markdown
    diagram = dot_source()
    for state in (State.PLAYER1_WINS, State.PLAYER2_WINS, State.DRAW):
        assert f"{state.value} [" in diagram
        assert "peripheries=2" in diagram
    # Both start symbols share one edge, and both names are on it.
    assert "MENU -> PLAYER1_TURN" in diagram
    assert "START_GAME" in diagram
    assert "START_AI_GAME" in diagram
    written = write_dot(tmp_path / "fsm_diagram.dot")
    assert written.read_text(encoding="utf-8") == diagram


def test_only_transition_changes_the_state() -> None:
    """Reading ``state`` and building the machine leave the history empty."""
    machine = build_connect4_fsm(strict=True)
    _ = machine.state
    assert machine.history == []
    machine.transition(Event.START_GAME)
    assert len(machine.history) == 1
