import { Difficulty, chooseMove, difficultyCopy } from "./ai.js";
import { COLS, PLAYER2, ROWS, canDrop, cloneBoard } from "./board.js";
import { State, formatStep } from "./fsm.js";
import {
  accepting,
  backToMenu,
  beginAiDrop,
  createMatch,
  getAcceptedHistory,
  getState,
  humanCanPlay,
  land,
  leaveCheck,
  modeLabel,
  moveCount,
  requestDrop,
  restart,
  startAi,
  startPvp,
  statusText,
} from "./match.js";

// Presentation timings — same as ui_pygame.py (not FSM states).
const FALL_MS = 340;
const CHECK_HOLD_MS = 240;
const THINK_MIN_MS = 350;

const match = createMatch({ trace: true, strict: true });
let difficulty = Difficulty.HARD;
let showContext = false;
let phase = "idle"; // idle | falling | checking | thinking
let hoverCol = null;
let aiToken = 0;
let scores = [0, 0];
let scoredForState = null;
let timers = [];

const els = {
  layout: document.getElementById("layout"),
  statusText: document.getElementById("status-text"),
  statusDot: document.getElementById("status-dot"),
  moveCount: document.getElementById("move-count"),
  modeChip: document.getElementById("mode-chip"),
  menuPanel: document.getElementById("menu-panel"),
  boardWrap: document.getElementById("board-wrap"),
  board: document.getElementById("board"),
  playActions: document.getElementById("play-actions"),
  contextToggle: document.getElementById("context-toggle"),
  contextPanel: document.getElementById("context-panel"),
  statePill: document.getElementById("state-pill"),
  acceptingLine: document.getElementById("accepting-line"),
  driverLine: document.getElementById("driver-line"),
  phaseNote: document.getElementById("phase-note"),
  traceCaption: document.getElementById("trace-caption"),
  traceList: document.getElementById("trace-list"),
  diffCopy: document.getElementById("diff-copy"),
  scoreP1: document.getElementById("score-p1"),
  scoreP2: document.getElementById("score-p2"),
  scoreP1Name: document.getElementById("score-p1-name"),
  scoreP2Name: document.getElementById("score-p2-name"),
  footNote: document.getElementById("foot-note"),
};

function clearTimers() {
  for (const id of timers) clearTimeout(id);
  timers = [];
}

function later(fn, ms) {
  const id = setTimeout(() => {
    timers = timers.filter((t) => t !== id);
    fn();
  }, ms);
  timers.push(id);
}

function cancelMotion() {
  aiToken += 1;
  clearTimers();
  phase = "idle";
  hoverCol = null;
}

function setHidden(el, hidden) {
  el.hidden = hidden;
  el.classList.toggle("is-hidden", hidden);
}

function buildBoard() {
  els.board.innerHTML = "";
  for (let col = 0; col < COLS; col += 1) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "col-btn";
    button.dataset.col = String(col);
    button.setAttribute("aria-label", `Drop disc in column ${col + 1}`);
    button.addEventListener("click", () => playColumn(col));
    button.addEventListener("mouseenter", () => {
      hoverCol = col;
      renderBoard();
    });
    button.addEventListener("mouseleave", () => {
      if (hoverCol === col) hoverCol = null;
      renderBoard();
    });

    const num = document.createElement("span");
    num.className = "col-num";
    num.textContent = String(col + 1);
    button.appendChild(num);

    for (let row = 0; row < ROWS; row += 1) {
      const cell = document.createElement("span");
      cell.className = "cell";
      cell.dataset.row = String(row);
      cell.dataset.col = String(col);
      button.appendChild(cell);
    }
    els.board.appendChild(button);
  }
}

function winningSet() {
  return new Set((match.winningCells || []).map(([r, c]) => `${r},${c}`));
}

function renderBoard({ animCol = null, animRow = null, animPlayer = null } = {}) {
  const wins = winningSet();
  const canPlay = phase === "idle" && humanCanPlay(match);

  for (const button of els.board.querySelectorAll(".col-btn")) {
    const col = Number(button.dataset.col);
    const full = !canDrop(match.board, col);
    button.disabled = !canPlay || full;
    button.classList.toggle("is-hot", canPlay && hoverCol === col);

    for (const cell of button.querySelectorAll(".cell")) {
      const row = Number(cell.dataset.row);
      cell.innerHTML = "";
      const piece = match.board.grid[row][col];
      const isAnimTarget = animCol === col && animRow === row;
      if (piece && !isAnimTarget) {
        const disc = document.createElement("span");
        disc.className = `disc p${piece}${wins.has(`${row},${col}`) ? " win" : ""}`;
        disc.style.animation = "none";
        cell.appendChild(disc);
      } else if (isAnimTarget) {
        const disc = document.createElement("span");
        disc.className = `disc p${animPlayer}`;
        disc.style.setProperty("--drop-from", `${(-animRow - 1) * 110}%`);
        disc.style.setProperty("--fall", `${FALL_MS}ms`);
        cell.appendChild(disc);
      }
    }

  }
}

function updateScores() {
  const state = getState(match);
  if (state === State.PLAYER1_WINS && scoredForState !== state) {
    scores[0] += 1;
    scoredForState = state;
  } else if (state === State.PLAYER2_WINS && scoredForState !== state) {
    scores[1] += 1;
    scoredForState = state;
  } else if (![State.PLAYER1_WINS, State.PLAYER2_WINS].includes(state)) {
    scoredForState = null;
  }
  els.scoreP1.textContent = String(scores[0]);
  els.scoreP2.textContent = String(scores[1]);
  els.scoreP1Name.textContent = "Red";
  els.scoreP2Name.textContent = match.versusAi ? "Computer" : "Yellow";
}

function renderContext() {
  const state = getState(match);
  els.statePill.textContent = state;
  els.statePill.dataset.state = state;
  els.acceptingLine.textContent = `in F? ${accepting(match) ? "yes" : "no"}`;
  els.driverLine.textContent = modeLabel(match);

  let note = "";
  if (phase === "falling") note = "Falling. MOVE_VALID fires when the piece lands.";
  else if (phase === "checking") note = "Holding CHECK_RESULT.";
  else if (match.note) note = match.note;
  els.phaseNote.textContent = note;

  const history = getAcceptedHistory(match);
  const shown = history.slice(-8);
  els.traceCaption.textContent =
    history.length > 8
      ? `LAST 8 TRANSITIONS · ${history.length} total`
      : "TRANSITIONS";
  els.traceList.innerHTML = "";
  if (!shown.length) {
    const empty = document.createElement("li");
    empty.textContent = "None yet. Start a game.";
    els.traceList.appendChild(empty);
  } else {
    for (const step of shown) {
      const li = document.createElement("li");
      li.textContent = formatStep(step);
      els.traceList.appendChild(li);
    }
  }
}

function renderChrome() {
  const state = getState(match);
  const inMenu = state === State.MENU;
  setHidden(els.menuPanel, !inMenu);
  setHidden(els.boardWrap, inMenu);
  setHidden(els.playActions, inMenu);
  setHidden(els.contextPanel, !showContext);
  els.layout.classList.toggle("context-open", showContext);
  els.contextToggle.classList.toggle("is-on", showContext);
  els.contextToggle.setAttribute("aria-pressed", showContext ? "true" : "false");
  els.contextToggle.textContent = showContext ? "Hide" : "Context";

  let text = statusText(match);
  if (state === State.AI_THINKING) {
    const dots = ".".repeat(1 + (Math.floor(Date.now() / 280) % 3));
    text = `Computer is thinking${dots}`;
  }
  if (match.note && phase === "idle") text = match.note;
  els.statusText.textContent = text;

  els.statusDot.className = "status-dot";
  if (state === State.DRAW) els.statusDot.classList.add("draw");
  else if (
    state === State.PLAYER2_TURN ||
    state === State.PLAYER2_WINS ||
    state === State.AI_THINKING
  ) {
    els.statusDot.classList.add("p2");
  } else {
    els.statusDot.classList.add("p1");
  }

  els.moveCount.textContent = `${moveCount(match)} / 42 moves`;
  els.modeChip.textContent = match.versusAi
    ? `VS COMPUTER · ${String(match.difficulty || difficulty).toUpperCase()}`
    : inMenu
      ? "LOCAL MULTIPLAYER"
      : "LOCAL MULTIPLAYER";
  els.footNote.textContent = match.versusAi
    ? "Human vs computer · FSM-driven"
    : "Two players · One device · FSM-driven";

  els.diffCopy.textContent = difficultyCopy(difficulty);
  for (const btn of document.querySelectorAll(".seg-btn")) {
    btn.classList.toggle("is-on", btn.dataset.diff === difficulty);
  }

  updateScores();
  renderContext();
}

function render(opts) {
  renderChrome();
  if (getState(match) !== State.MENU) renderBoard(opts);
}

function playColumn(col) {
  if (phase !== "idle" || !humanCanPlay(match)) return;
  const row = requestDrop(match, col);
  if (row === null) {
    render();
    return;
  }
  startFall(col, row, match.pendingPlayer);
}

function startFall(col, row, player) {
  phase = "falling";
  render({ animCol: col, animRow: row, animPlayer: player });
  later(() => {
    land(match);
    if (getState(match) === State.CHECK_RESULT) {
      phase = "checking";
      render();
      later(() => {
        leaveCheck(match);
        if (getState(match) === State.AI_THINKING) {
          phase = "thinking";
          render();
          startSearch();
        } else {
          phase = "idle";
          render();
        }
      }, CHECK_HOLD_MS);
    } else {
      phase = "idle";
      render();
    }
  }, FALL_MS);
}

function startSearch() {
  const token = ++aiToken;
  const board = cloneBoard(match.board);
  const diff = match.difficulty || Difficulty.HARD;
  const started = Date.now();

  const finish = (col) => {
    if (token !== aiToken) return;
    const wait = Math.max(0, THINK_MIN_MS - (Date.now() - started));
    later(() => {
      if (token !== aiToken) return;
      const row = beginAiDrop(match, col);
      if (row === null) {
        phase = "idle";
        render();
        return;
      }
      startFall(col, row, PLAYER2);
    }, wait);
  };

  // Yield so the thinking state paints before a deep search blocks the main thread.
  later(() => {
    if (token !== aiToken) return;
    try {
      finish(chooseMove(board, PLAYER2, diff));
    } catch (err) {
      console.error(err);
      const legal = board.grid[0]
        .map((v, col) => (v === 0 ? col : null))
        .filter((v) => v !== null);
      finish(legal[0] ?? 0);
    }
  }, 16);
}

function onStartPvp() {
  cancelMotion();
  startPvp(match);
  render();
}

function onStartAi() {
  cancelMotion();
  startAi(match, difficulty);
  render();
}

function onRestart() {
  if (getState(match) === State.MENU) return;
  cancelMotion();
  restart(match);
  scoredForState = null;
  render();
}

function onMenu() {
  if (getState(match) === State.MENU) return;
  cancelMotion();
  backToMenu(match);
  scores = [0, 0];
  scoredForState = null;
  render();
}

function toggleContext() {
  showContext = !showContext;
  render();
}

function onKey(event) {
  if (event.key === "c" || event.key === "C") toggleContext();
  else if (event.key === "r" || event.key === "R") onRestart();
  else if (event.key === "m" || event.key === "M") onMenu();
  else if (event.key >= "1" && event.key <= "7") playColumn(Number(event.key) - 1);
}

document.getElementById("start-pvp").addEventListener("click", onStartPvp);
document.getElementById("start-ai").addEventListener("click", onStartAi);
document.getElementById("restart").addEventListener("click", onRestart);
document.getElementById("menu").addEventListener("click", onMenu);
els.contextToggle.addEventListener("click", toggleContext);
document.addEventListener("keydown", onKey);

for (const btn of document.querySelectorAll(".seg-btn")) {
  btn.addEventListener("click", () => {
    difficulty = btn.dataset.diff;
    render();
  });
}

buildBoard();
render();

// Keep thinking dots alive while AI searches.
setInterval(() => {
  if (getState(match) === State.AI_THINKING) renderChrome();
}, 280);
