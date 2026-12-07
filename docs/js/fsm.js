/** Connect 4 control machine — parity with connect4/fsm.py */

export const State = Object.freeze({
  MENU: "MENU",
  PLAYER1_TURN: "PLAYER1_TURN",
  PLAYER2_TURN: "PLAYER2_TURN",
  AI_THINKING: "AI_THINKING",
  CHECK_RESULT: "CHECK_RESULT",
  PLAYER1_WINS: "PLAYER1_WINS",
  PLAYER2_WINS: "PLAYER2_WINS",
  DRAW: "DRAW",
});

export const Event = Object.freeze({
  START_GAME: "START_GAME",
  START_AI_GAME: "START_AI_GAME",
  DROP_PIECE: "DROP_PIECE",
  MOVE_VALID: "MOVE_VALID",
  MOVE_INVALID: "MOVE_INVALID",
  WIN_FOUND_P1: "WIN_FOUND_P1",
  WIN_FOUND_P2: "WIN_FOUND_P2",
  BOARD_FULL: "BOARD_FULL",
  NO_RESULT_P1: "NO_RESULT_P1",
  NO_RESULT_P2: "NO_RESULT_P2",
  NO_RESULT_AI: "NO_RESULT_AI",
  RESTART: "RESTART",
  QUIT: "QUIT",
});

export const Q0 = State.MENU;

export const ACCEPTING = new Set([State.PLAYER1_WINS, State.PLAYER2_WINS, State.DRAW]);

export const DELTA = Object.freeze({
  [`${State.MENU}|${Event.START_GAME}`]: State.PLAYER1_TURN,
  [`${State.MENU}|${Event.START_AI_GAME}`]: State.PLAYER1_TURN,
  [`${State.PLAYER1_TURN}|${Event.DROP_PIECE}`]: State.PLAYER1_TURN,
  [`${State.PLAYER1_TURN}|${Event.MOVE_INVALID}`]: State.PLAYER1_TURN,
  [`${State.PLAYER1_TURN}|${Event.MOVE_VALID}`]: State.CHECK_RESULT,
  [`${State.PLAYER1_TURN}|${Event.RESTART}`]: State.PLAYER1_TURN,
  [`${State.PLAYER1_TURN}|${Event.QUIT}`]: State.MENU,
  [`${State.PLAYER2_TURN}|${Event.DROP_PIECE}`]: State.PLAYER2_TURN,
  [`${State.PLAYER2_TURN}|${Event.MOVE_INVALID}`]: State.PLAYER2_TURN,
  [`${State.PLAYER2_TURN}|${Event.MOVE_VALID}`]: State.CHECK_RESULT,
  [`${State.PLAYER2_TURN}|${Event.RESTART}`]: State.PLAYER1_TURN,
  [`${State.PLAYER2_TURN}|${Event.QUIT}`]: State.MENU,
  [`${State.AI_THINKING}|${Event.DROP_PIECE}`]: State.AI_THINKING,
  [`${State.AI_THINKING}|${Event.MOVE_INVALID}`]: State.AI_THINKING,
  [`${State.AI_THINKING}|${Event.MOVE_VALID}`]: State.CHECK_RESULT,
  [`${State.AI_THINKING}|${Event.RESTART}`]: State.PLAYER1_TURN,
  [`${State.AI_THINKING}|${Event.QUIT}`]: State.MENU,
  [`${State.CHECK_RESULT}|${Event.WIN_FOUND_P1}`]: State.PLAYER1_WINS,
  [`${State.CHECK_RESULT}|${Event.WIN_FOUND_P2}`]: State.PLAYER2_WINS,
  [`${State.CHECK_RESULT}|${Event.BOARD_FULL}`]: State.DRAW,
  [`${State.CHECK_RESULT}|${Event.NO_RESULT_P1}`]: State.PLAYER1_TURN,
  [`${State.CHECK_RESULT}|${Event.NO_RESULT_P2}`]: State.PLAYER2_TURN,
  [`${State.CHECK_RESULT}|${Event.NO_RESULT_AI}`]: State.AI_THINKING,
  [`${State.CHECK_RESULT}|${Event.RESTART}`]: State.PLAYER1_TURN,
  [`${State.CHECK_RESULT}|${Event.QUIT}`]: State.MENU,
  [`${State.PLAYER1_WINS}|${Event.RESTART}`]: State.PLAYER1_TURN,
  [`${State.PLAYER1_WINS}|${Event.QUIT}`]: State.MENU,
  [`${State.PLAYER2_WINS}|${Event.RESTART}`]: State.PLAYER1_TURN,
  [`${State.PLAYER2_WINS}|${Event.QUIT}`]: State.MENU,
  [`${State.DRAW}|${Event.RESTART}`]: State.PLAYER1_TURN,
  [`${State.DRAW}|${Event.QUIT}`]: State.MENU,
});

export function resolutionEvent({ win, draw, mover, versusAi }) {
  if (win) return mover === 1 ? Event.WIN_FOUND_P1 : Event.WIN_FOUND_P2;
  if (draw) return Event.BOARD_FULL;
  if (mover === 1) return versusAi ? Event.NO_RESULT_AI : Event.NO_RESULT_P2;
  return Event.NO_RESULT_P1;
}

export function createFsm({ strict = true, trace = false } = {}) {
  return {
    state: Q0,
    strict,
    trace,
    history: [],
  };
}

export function isAccepting(fsm) {
  return ACCEPTING.has(fsm.state);
}

export function formatStep(step) {
  if (!step.accepted) {
    return `δ(${step.source}, ${step.event}) is undefined; staying in ${step.source}`;
  }
  return `δ(${step.source}, ${step.event}) = ${step.target}`;
}

export function transition(fsm, event) {
  const source = fsm.state;
  const target = DELTA[`${source}|${event}`];
  if (!target) {
    const rejected = { source, event, target: source, accepted: false };
    fsm.history.push(rejected);
    if (fsm.trace) console.info(formatStep(rejected));
    if (fsm.strict) throw new Error(`Invalid transition: δ(${source}, ${event})`);
    return rejected;
  }
  fsm.state = target;
  const accepted = { source, event, target, accepted: true };
  fsm.history.push(accepted);
  if (fsm.trace) console.info(formatStep(accepted));
  return accepted;
}

export function acceptedHistory(fsm) {
  return fsm.history.filter((step) => step.accepted);
}
