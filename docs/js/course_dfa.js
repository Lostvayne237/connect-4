/**
 * Course DFA reference (CSCI 312 slides) projected onto the live machine.
 *
 * FSM = { Q, q0, Σ, F, δ }
 *   Q  = { P1, P2, P1Wins, P2Wins, Draw, Dead }
 *   q0 = P1
 *   F  = { P1Wins, P2Wins, Draw }
 *   Σ  = { m, i, t, w }
 *     m = valid move, i = illegal move, t = board full, w = 4 in a row
 */

import { Event, State } from "./fsm.js";

export const COURSE_Q = ["P1", "P2", "P1Wins", "P2Wins", "Draw", "Dead"];
export const COURSE_Q0 = "P1";
export const COURSE_F = ["P1Wins", "P2Wins", "Draw"];
export const COURSE_SIGMA = [
  { symbol: "m", meaning: "valid move" },
  { symbol: "i", meaning: "illegal move" },
  { symbol: "t", meaning: "board full" },
  { symbol: "w", meaning: "4 in a row" },
];

/** Compact δ table from the slides (rows = current, cols = m i w t). */
export const COURSE_DELTA_TABLE = {
  P1: { m: "P2", i: "Dead", w: "P1Wins", t: "Draw" },
  P2: { m: "P1", i: "Dead", w: "P2Wins", t: "Draw" },
  P1Wins: { m: "Dead", i: "Dead", w: "Dead", t: "Dead" },
  P2Wins: { m: "Dead", i: "Dead", w: "Dead", t: "Dead" },
  Draw: { m: "Dead", i: "Dead", w: "Dead", t: "Dead" },
  Dead: { m: "Dead", i: "Dead", w: "Dead", t: "Dead" },
};

/** Map a live implementation state onto the course Q labels. */
export function toCourseState(state, versusAi = false) {
  switch (state) {
    case State.MENU:
      return "—"; // game has not entered q0 = P1 yet
    case State.PLAYER1_TURN:
      return "P1";
    case State.PLAYER2_TURN:
      return "P2";
    case State.AI_THINKING:
      return "P2"; // computer occupies the P2 seat
    case State.CHECK_RESULT:
      return "…"; // mid-resolution; course DFA folds this into m/w/t
    case State.PLAYER1_WINS:
      return "P1Wins";
    case State.PLAYER2_WINS:
      return "P2Wins";
    case State.DRAW:
      return "Draw";
    default:
      return state;
  }
}

/**
 * Project one live δ step onto a course-alphabet step when possible.
 * Returns null for internal glue events (DROP_PIECE, START_*, RESTART, QUIT, …).
 */
export function toCourseStep(step) {
  const { source, event, target, accepted } = step;
  if (!accepted) return null;

  if (event === Event.MOVE_INVALID) {
    const from = toCourseState(source);
    if (from === "P1" || from === "P2") {
      return {
        source: from,
        symbol: "i",
        target: "Dead",
        note: "course δ; playable build stays on the turn instead",
      };
    }
  }

  if (event === Event.WIN_FOUND_P1) {
    return { source: "P1", symbol: "w", target: "P1Wins" };
  }
  if (event === Event.WIN_FOUND_P2) {
    return { source: "P2", symbol: "w", target: "P2Wins" };
  }
  if (event === Event.BOARD_FULL) {
    const from =
      source === State.CHECK_RESULT
        ? "P1|P2"
        : toCourseState(source);
    return { source: from === "…" ? "P1|P2" : from, symbol: "t", target: "Draw" };
  }
  if (event === Event.NO_RESULT_P2 || event === Event.NO_RESULT_AI) {
    return { source: "P1", symbol: "m", target: "P2" };
  }
  if (event === Event.NO_RESULT_P1) {
    return { source: "P2", symbol: "m", target: "P1" };
  }

  return null;
}

export function formatCourseStep(step) {
  const base = `δ(${step.source}, ${step.symbol}) = ${step.target}`;
  return step.note ? `${base}  ·  ${step.note}` : base;
}
