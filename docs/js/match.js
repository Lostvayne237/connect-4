/** Match driver — parity with connect4/main.py Match */

import { Difficulty, menuLabel } from "./ai.js";
import {
  Outcome,
  PLAYER1,
  PLAYER2,
  applyMove,
  createBoard,
  landingRow,
  winningCells,
} from "./board.js";
import {
  Event,
  State,
  acceptedHistory,
  createFsm,
  isAccepting,
  resolutionEvent,
  transition,
} from "./fsm.js";

export function createMatch({ trace = true, strict = true } = {}) {
  return {
    board: createBoard(),
    fsm: createFsm({ trace, strict }),
    versusAi: false,
    difficulty: null,
    winningCells: null,
    pendingCol: null,
    pendingPlayer: null,
    pendingOutcome: null,
    note: "",
  };
}

export function getState(match) {
  return match.fsm.state;
}

export function getAcceptedHistory(match) {
  return acceptedHistory(match.fsm);
}

export function accepting(match) {
  return isAccepting(match.fsm);
}

export function humanCanPlay(match) {
  if (match.pendingCol !== null) return false;
  const state = getState(match);
  if (state === State.PLAYER1_TURN) return true;
  return state === State.PLAYER2_TURN && !match.versusAi;
}

function resetPosition(match) {
  match.board = createBoard();
  match.winningCells = null;
  match.pendingCol = null;
  match.pendingPlayer = null;
  match.pendingOutcome = null;
  match.note = "";
}

function resetTransitions(match) {
  match.fsm.history = [];
}

export function startPvp(match) {
  if (getState(match) !== State.MENU) throw new Error("START_GAME only from MENU");
  resetPosition(match);
  resetTransitions(match);
  match.versusAi = false;
  match.difficulty = null;
  transition(match.fsm, Event.START_GAME);
}

export function startAi(match, difficulty) {
  if (getState(match) !== State.MENU) throw new Error("START_AI_GAME only from MENU");
  resetPosition(match);
  resetTransitions(match);
  match.versusAi = true;
  match.difficulty = difficulty ?? Difficulty.HARD;
  transition(match.fsm, Event.START_AI_GAME);
}

export function requestDrop(match, col) {
  if (match.pendingCol !== null) return null;
  const state = getState(match);
  let player = null;
  if (state === State.PLAYER1_TURN) player = PLAYER1;
  else if (state === State.PLAYER2_TURN && !match.versusAi) player = PLAYER2;
  else return null;

  transition(match.fsm, Event.DROP_PIECE);
  const row = landingRow(match.board, col);
  if (row === null) {
    transition(match.fsm, Event.MOVE_INVALID);
    match.note = "Invalid";
    return null;
  }
  match.note = "";
  match.pendingCol = col;
  match.pendingPlayer = player;
  return row;
}

export function beginAiDrop(match, col) {
  if (getState(match) !== State.AI_THINKING || match.pendingCol !== null) return null;
  transition(match.fsm, Event.DROP_PIECE);
  const row = landingRow(match.board, col);
  if (row === null) {
    transition(match.fsm, Event.MOVE_INVALID);
    match.note = "Invalid";
    return null;
  }
  match.note = "";
  match.pendingCol = col;
  match.pendingPlayer = PLAYER2;
  return row;
}

export function land(match) {
  if (match.pendingCol === null || match.pendingPlayer === null) {
    throw new Error("land() with no pending drop");
  }
  const col = match.pendingCol;
  const player = match.pendingPlayer;
  match.pendingCol = null;
  const { outcome } = applyMove(match.board, col, player);
  match.pendingOutcome = outcome;
  if (outcome === Outcome.INVALID) {
    match.pendingPlayer = null;
    match.pendingOutcome = null;
    transition(match.fsm, Event.MOVE_INVALID);
    match.note = "Invalid";
    return;
  }
  match.winningCells = outcome === Outcome.WIN ? winningCells(match.board) : null;
  match.note = "";
  transition(match.fsm, Event.MOVE_VALID);
}

export function leaveCheck(match) {
  if (getState(match) !== State.CHECK_RESULT) {
    throw new Error("leave_check only in CHECK_RESULT");
  }
  if (match.pendingOutcome === null || match.pendingPlayer === null) {
    throw new Error("leave_check with nothing to resolve");
  }
  const event = resolutionEvent({
    win: match.pendingOutcome === Outcome.WIN,
    draw: match.pendingOutcome === Outcome.DRAW,
    mover: match.pendingPlayer,
    versusAi: match.versusAi,
  });
  match.pendingOutcome = null;
  match.pendingPlayer = null;
  transition(match.fsm, event);
}

export function restart(match) {
  if (getState(match) === State.MENU) return;
  resetPosition(match);
  resetTransitions(match);
  transition(match.fsm, Event.RESTART);
}

export function backToMenu(match) {
  if (getState(match) === State.MENU) return;
  resetPosition(match);
  resetTransitions(match);
  match.versusAi = false;
  match.difficulty = null;
  transition(match.fsm, Event.QUIT);
}

export function statusText(match) {
  switch (getState(match)) {
    case State.MENU:
      return "Choose a mode";
    case State.PLAYER1_TURN:
      return "Red to move";
    case State.PLAYER2_TURN:
      return "Yellow to move";
    case State.AI_THINKING:
      return "Computer is thinking";
    case State.CHECK_RESULT:
      return "Checking the board";
    case State.PLAYER1_WINS:
      return "Red wins";
    case State.PLAYER2_WINS:
      return match.versusAi ? "Computer wins" : "Yellow wins";
    case State.DRAW:
      return "Draw — the board is full";
    default:
      return getState(match);
  }
}

export function modeLabel(match) {
  if (getState(match) === State.MENU) return "no game in progress";
  if (match.versusAi) {
    return `versus computer · ${menuLabel(match.difficulty ?? Difficulty.HARD)}`;
  }
  return "human vs human";
}

export function moveCount(match) {
  let count = 0;
  for (const row of match.board.grid) {
    for (const cell of row) if (cell !== 0) count += 1;
  }
  return count;
}
