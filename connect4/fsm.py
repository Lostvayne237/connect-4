"""Generic finite-state machine, and the Connect 4 control machine.

Formal definition
-----------------
The game flow is the deterministic machine

    M = (Q, Σ, δ, q0, F)

with components defined by the constants ``Q``, ``SIGMA``, ``DELTA``,
``Q0``, and ``ACCEPTING`` below.

Q, the set of states
    MENU, PLAYER1_TURN, PLAYER2_TURN, AI_THINKING, CHECK_RESULT,
    PLAYER1_WINS, PLAYER2_WINS, DRAW.

    ``AI_THINKING`` is included because there is a computer opponent.
    ``CHECK_RESULT`` is the state in which the rules engine has just
    committed a piece and is about to report what it saw.

Σ, the input alphabet
    The driver (the rules engine plus the UI) feeds M one symbol at a
    time. δ never inspects the board. The brief's event names are the
    alphabet actually used, except where a single name would make δ
    multi-valued. A transition function must satisfy

        δ : Q × Σ → Q

    so each pair (q, σ) has at most one image. These brief names are
    therefore refined into distinct symbols:

    WIN_FOUND  →  WIN_FOUND_P1, WIN_FOUND_P2
        One symbol cannot lead from CHECK_RESULT to both accepting
        win states.

    NO_RESULT  →  NO_RESULT_P1, NO_RESULT_P2, NO_RESULT_AI
        One symbol cannot lead from CHECK_RESULT to player 1, player 2,
        and the computer.

    START_GAME is joined by START_AI_GAME. Both enter PLAYER1_TURN.
    The machine does not store the mode inside Q (Q is fixed by the
    assignment). The driver stores "versus the computer" and later
    emits NO_RESULT_AI instead of NO_RESULT_P2. That choice is an input
    symbol, which is exactly what a finite-state machine is allowed to
    branch on.

δ, the transition function
    The dictionary ``DELTA``. Key (q, σ), value q'. There is no other
    copy of the transition relation. ``FSM.transition`` is the only
    place the current state is updated after the machine is built.

q0, the start state
    MENU.

F, the accepting (final) states
    PLAYER1_WINS, PLAYER2_WINS, DRAW.

    Reaching a state in F means the game is over. RESTART and QUIT are
    still defined there so a demo can leave a finished game; they are
    ordinary transitions, not a second transition function.

δ is partial. A pair with no entry is not a transition. In strict mode
``transition`` raises ``InvalidTransitionError``. Otherwise it logs the
pair, records it as rejected, and stays in the current state. A rejected
pair is not a self-loop of δ; real self-loops (for example MOVE_INVALID)
are entries in ``DELTA`` and are recorded as accepted.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from enum import Enum
from typing import Generic, TypeVar

logger = logging.getLogger(__name__)

S = TypeVar("S")
E = TypeVar("E")


class State(Enum):
    """Q for the Connect 4 machine. The value is the name used in the report."""

    MENU = "MENU"
    PLAYER1_TURN = "PLAYER1_TURN"
    PLAYER2_TURN = "PLAYER2_TURN"
    AI_THINKING = "AI_THINKING"
    CHECK_RESULT = "CHECK_RESULT"
    PLAYER1_WINS = "PLAYER1_WINS"
    PLAYER2_WINS = "PLAYER2_WINS"
    DRAW = "DRAW"


class Event(Enum):
    """Σ for the Connect 4 machine. See the module docstring for the refinements."""

    START_GAME = "START_GAME"
    START_AI_GAME = "START_AI_GAME"
    DROP_PIECE = "DROP_PIECE"
    MOVE_VALID = "MOVE_VALID"
    MOVE_INVALID = "MOVE_INVALID"
    WIN_FOUND_P1 = "WIN_FOUND_P1"
    WIN_FOUND_P2 = "WIN_FOUND_P2"
    BOARD_FULL = "BOARD_FULL"
    NO_RESULT_P1 = "NO_RESULT_P1"
    NO_RESULT_P2 = "NO_RESULT_P2"
    NO_RESULT_AI = "NO_RESULT_AI"
    RESTART = "RESTART"
    QUIT = "QUIT"


# Q — finite set of states.
Q: frozenset[State] = frozenset(State)

# Σ — input alphabet.
SIGMA: frozenset[Event] = frozenset(Event)

# q0 — start state.
Q0: State = State.MENU

# F — accepting states.
ACCEPTING: frozenset[State] = frozenset(
    {State.PLAYER1_WINS, State.PLAYER2_WINS, State.DRAW}
)

# δ — transition function, as a total listing of the pairs that are defined.
# Reading a row: from ``current``, on ``event``, go to ``next``.
DELTA: dict[tuple[State, Event], State] = {
    # MENU. The driver emits START_GAME or START_AI_GAME. Both land in
    # PLAYER1_TURN; the driver remembers which one it sent.
    (State.MENU, Event.START_GAME): State.PLAYER1_TURN,
    (State.MENU, Event.START_AI_GAME): State.PLAYER1_TURN,
    # PLAYER1_TURN. DROP_PIECE acknowledges the request (self-loop).
    # MOVE_INVALID is the self-loop for a full or illegal column.
    # MOVE_VALID commits the piece and hands the position to CHECK_RESULT.
    (State.PLAYER1_TURN, Event.DROP_PIECE): State.PLAYER1_TURN,
    (State.PLAYER1_TURN, Event.MOVE_INVALID): State.PLAYER1_TURN,
    (State.PLAYER1_TURN, Event.MOVE_VALID): State.CHECK_RESULT,
    (State.PLAYER1_TURN, Event.RESTART): State.PLAYER1_TURN,
    (State.PLAYER1_TURN, Event.QUIT): State.MENU,
    # PLAYER2_TURN. Same shape as player 1's turn.
    (State.PLAYER2_TURN, Event.DROP_PIECE): State.PLAYER2_TURN,
    (State.PLAYER2_TURN, Event.MOVE_INVALID): State.PLAYER2_TURN,
    (State.PLAYER2_TURN, Event.MOVE_VALID): State.CHECK_RESULT,
    (State.PLAYER2_TURN, Event.RESTART): State.PLAYER1_TURN,
    (State.PLAYER2_TURN, Event.QUIT): State.MENU,
    # AI_THINKING. The computer's chosen column is still a drop: the
    # request self-loops, then MOVE_VALID enters CHECK_RESULT. MOVE_INVALID
    # is defined so a bug in the search cannot leave δ.
    (State.AI_THINKING, Event.DROP_PIECE): State.AI_THINKING,
    (State.AI_THINKING, Event.MOVE_INVALID): State.AI_THINKING,
    (State.AI_THINKING, Event.MOVE_VALID): State.CHECK_RESULT,
    (State.AI_THINKING, Event.RESTART): State.PLAYER1_TURN,
    (State.AI_THINKING, Event.QUIT): State.MENU,
    # CHECK_RESULT. The next symbol is the rules engine's observation.
    # Win is split by who moved. "No result" is split by who moves next.
    (State.CHECK_RESULT, Event.WIN_FOUND_P1): State.PLAYER1_WINS,
    (State.CHECK_RESULT, Event.WIN_FOUND_P2): State.PLAYER2_WINS,
    (State.CHECK_RESULT, Event.BOARD_FULL): State.DRAW,
    (State.CHECK_RESULT, Event.NO_RESULT_P1): State.PLAYER1_TURN,
    (State.CHECK_RESULT, Event.NO_RESULT_P2): State.PLAYER2_TURN,
    (State.CHECK_RESULT, Event.NO_RESULT_AI): State.AI_THINKING,
    (State.CHECK_RESULT, Event.RESTART): State.PLAYER1_TURN,
    (State.CHECK_RESULT, Event.QUIT): State.MENU,
    # F. The game is over. RESTART deals again; QUIT returns to q0.
    (State.PLAYER1_WINS, Event.RESTART): State.PLAYER1_TURN,
    (State.PLAYER1_WINS, Event.QUIT): State.MENU,
    (State.PLAYER2_WINS, Event.RESTART): State.PLAYER1_TURN,
    (State.PLAYER2_WINS, Event.QUIT): State.MENU,
    (State.DRAW, Event.RESTART): State.PLAYER1_TURN,
    (State.DRAW, Event.QUIT): State.MENU,
}

# Stable orders for the printed table and the state diagram. Not part of M;
# δ is the dictionary above, which has no order.
STATE_ORDER: tuple[State, ...] = (
    State.MENU,
    State.PLAYER1_TURN,
    State.PLAYER2_TURN,
    State.AI_THINKING,
    State.CHECK_RESULT,
    State.PLAYER1_WINS,
    State.PLAYER2_WINS,
    State.DRAW,
)

EVENT_ORDER: tuple[Event, ...] = (
    Event.START_GAME,
    Event.START_AI_GAME,
    Event.DROP_PIECE,
    Event.MOVE_VALID,
    Event.MOVE_INVALID,
    Event.WIN_FOUND_P1,
    Event.WIN_FOUND_P2,
    Event.BOARD_FULL,
    Event.NO_RESULT_P1,
    Event.NO_RESULT_P2,
    Event.NO_RESULT_AI,
    Event.RESTART,
    Event.QUIT,
)


class InvalidTransitionError(Exception):
    """δ(q, σ) is not defined, and the machine was built in strict mode."""


@dataclass(frozen=True)
class TransitionRecord:
    """One step of a run: the triple (q, σ, q') plus whether it is in δ.

    Rejected steps keep ``target == source`` so the trace has a row, but
    ``accepted`` is False. Those rows are not elements of δ.
    """

    source: State
    event: Event
    target: State
    accepted: bool

    def format(self) -> str:
        """Render the step the way it is printed during a demo."""
        if not self.accepted:
            return (
                f"δ({self.source.value}, {self.event.value}) is undefined; "
                f"staying in {self.source.value}"
            )
        return (
            f"δ({self.source.value}, {self.event.value}) = {self.target.value}"
        )

    def as_tuple(self) -> tuple[State, Event, State]:
        """The (state, event, next_state) triple asked for by the project."""
        return (self.source, self.event, self.target)


def _label(value: object) -> str:
    """Prefer an enum's report name (``MENU``) over ``State.MENU``."""
    return str(getattr(value, "value", value))


class FSM(Generic[S, E]):
    """A deterministic machine with a partial transition function.

    The Connect 4 machine is ``build_connect4_fsm``. This class is generic
    so the engine (history, the single ``transition`` update, rejection)
    is separate from Q and Σ.

    After ``__init__`` sets the current state to q0, the only method that
    writes the current state is ``transition``.
    """

    def __init__(
        self,
        states: frozenset[S] | set[S],
        alphabet: frozenset[E] | set[E],
        transitions: dict[tuple[S, E], S],
        start: S,
        accepting: frozenset[S] | set[S],
        *,
        strict: bool = False,
        trace: bool = False,
    ) -> None:
        self.states: frozenset[S] = frozenset(states)
        self.alphabet: frozenset[E] = frozenset(alphabet)
        # δ, stored once. Callers should treat this as read-only.
        self.transitions: dict[tuple[S, E], S] = dict(transitions)
        self.start: S = start
        self.accepting: frozenset[S] = frozenset(accepting)
        self.strict: bool = strict
        self.trace: bool = trace
        self.history: list[TransitionRecord] = []

        if start not in self.states:
            raise ValueError(f"q0 = {_label(start)} is not in Q")
        if not self.accepting <= self.states:
            raise ValueError("F is not a subset of Q")
        for (source, event), target in self.transitions.items():
            if source not in self.states or target not in self.states:
                raise ValueError(
                    f"δ mentions a state outside Q: {_label(source)} -> {_label(target)}"
                )
            if event not in self.alphabet:
                raise ValueError(f"δ mentions a symbol outside Σ: {_label(event)}")

        # q0. This is initialization, not a transition.
        self._state: S = start

    @property
    def state(self) -> S:
        """The state the machine is in right now."""
        return self._state

    def is_accepting(self) -> bool:
        """True when the current state is in F."""
        return self._state in self.accepting

    def transition(self, event: E) -> S:
        """Apply δ(current, event) and append the step to the history.

        This is the only state update in the machine. An undefined pair
        raises ``InvalidTransitionError`` when ``strict`` is set. Otherwise
        the event is logged, recorded as rejected, and the state is unchanged.
        """
        # The annotation on history uses TransitionRecord, which is bound to
        # the Connect 4 enums. The generic engine still stores those records
        # because this project has one alphabet. The cast keeps the generic
        # signature honest for callers that pass State and Event.
        source = self._state
        target = self.transitions.get((source, event))
        if target is None:
            message = (
                f"undefined transition: δ({_label(source)}, {_label(event)}) "
                "is not in the transition function"
            )
            rejected = TransitionRecord(
                source=source,  # type: ignore[arg-type]
                event=event,  # type: ignore[arg-type]
                target=source,  # type: ignore[arg-type]
                accepted=False,
            )
            self.history.append(rejected)
            logger.warning(message)
            if self.trace:
                print(rejected.format())
            if self.strict:
                raise InvalidTransitionError(message)
            return source

        accepted = TransitionRecord(
            source=source,  # type: ignore[arg-type]
            event=event,  # type: ignore[arg-type]
            target=target,  # type: ignore[arg-type]
            accepted=True,
        )
        self.history.append(accepted)
        # The single assignment that implements δ.
        self._state = target
        if self.trace:
            print(accepted.format())
        return target


def build_connect4_fsm(*, strict: bool = False, trace: bool = False) -> FSM[State, Event]:
    """Construct M at q0, using the δ table in this module."""
    return FSM(
        states=Q,
        alphabet=SIGMA,
        transitions=DELTA,
        start=Q0,
        accepting=ACCEPTING,
        strict=strict,
        trace=trace,
    )


def resolution_event(*, win: bool, draw: bool, mover: int, versus_ai: bool) -> Event:
    """Choose the symbol that leaves CHECK_RESULT.

    This is the driver encoding an observation as an element of Σ. It is
    not part of δ. Win takes priority over a full board, matching the rules
    engine: a connect on the last empty cell is a win.

    ``mover`` is 1 or 2, the player who just committed a piece.
    ``versus_ai`` is the driver's memory of START_AI_GAME (see the module
    docstring): it selects NO_RESULT_AI instead of NO_RESULT_P2.
    """
    if win:
        if mover == 1:
            return Event.WIN_FOUND_P1
        if mover == 2:
            return Event.WIN_FOUND_P2
        raise ValueError(f"mover must be 1 or 2, got {mover}")
    if draw:
        return Event.BOARD_FULL
    if mover == 1 and versus_ai:
        return Event.NO_RESULT_AI
    if mover == 1:
        return Event.NO_RESULT_P2
    if mover == 2:
        return Event.NO_RESULT_P1
    raise ValueError(f"mover must be 1 or 2, got {mover}")


def ordered_transitions() -> list[tuple[tuple[State, Event], State]]:
    """δ listed by ``STATE_ORDER`` then ``EVENT_ORDER``, for tables and diagrams."""
    rank_state = {state: index for index, state in enumerate(STATE_ORDER)}
    rank_event = {event: index for index, event in enumerate(EVENT_ORDER)}
    items = list(DELTA.items())
    items.sort(key=lambda item: (rank_state[item[0][0]], rank_event[item[0][1]]))
    return items
