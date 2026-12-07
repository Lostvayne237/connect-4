/** Computer opponent — parity with connect4/ai.py */

import {
  COLS,
  CONNECT,
  ROWS,
  cloneBoard,
  connectsAt,
  drop,
  isFull,
  otherPlayer,
  validColumns,
} from "./board.js";

export const Difficulty = Object.freeze({
  EASY: "easy",
  MEDIUM: "medium",
  HARD: "hard",
});

const WIN_SCORE = 1_000_000;
const INF = 1e9;
const COLUMN_PRIORITY = [3, 2, 4, 1, 5, 0, 6];
const CENTER_WEIGHT = [2, 3, 5, 8, 5, 3, 2];

export function searchDepth(difficulty) {
  if (difficulty === Difficulty.EASY) return null;
  if (difficulty === Difficulty.MEDIUM) return 3;
  return 4;
}

export function menuLabel(difficulty) {
  if (difficulty === Difficulty.EASY) return "Easy — random";
  if (difficulty === Difficulty.MEDIUM) return "Medium — depth 3";
  return "Hard — depth 4";
}

export function difficultyCopy(difficulty) {
  if (difficulty === Difficulty.EASY) return "Picks any legal column.";
  if (difficulty === Difficulty.MEDIUM) return "Looks three moves ahead.";
  return "Looks four moves ahead.";
}

export function orderedColumns(board) {
  const valid = new Set(validColumns(board));
  return COLUMN_PRIORITY.filter((col) => valid.has(col));
}

function scoreWindow(window, player, opponent) {
  const mine = window.filter((v) => v === player).length;
  const theirs = window.filter((v) => v === opponent).length;
  if (mine && theirs) return 0;
  if (mine === 4) return 100;
  if (mine === 3) return 50;
  if (mine === 2) return 10;
  if (theirs === 3) return -50;
  if (theirs === 2) return -10;
  return 0;
}

export function evaluatePosition(board, player) {
  const ai = player;
  const opponent = otherPlayer(ai);
  const { grid } = board;
  let score = 0;

  for (let row = 0; row < ROWS; row += 1) {
    for (let col = 0; col < COLS; col += 1) {
      const piece = grid[row][col];
      if (piece === ai) score += CENTER_WEIGHT[col];
      else if (piece === opponent) score -= CENTER_WEIGHT[col];
    }
  }

  for (let row = 0; row < ROWS; row += 1) {
    for (let col = 0; col <= COLS - CONNECT; col += 1) {
      const window = Array.from({ length: CONNECT }, (_, step) => grid[row][col + step]);
      score += scoreWindow(window, ai, opponent);
    }
  }
  for (let col = 0; col < COLS; col += 1) {
    for (let row = 0; row <= ROWS - CONNECT; row += 1) {
      const window = Array.from({ length: CONNECT }, (_, step) => grid[row + step][col]);
      score += scoreWindow(window, ai, opponent);
    }
  }
  for (let row = 0; row <= ROWS - CONNECT; row += 1) {
    for (let col = 0; col <= COLS - CONNECT; col += 1) {
      const window = Array.from({ length: CONNECT }, (_, step) => grid[row + step][col + step]);
      score += scoreWindow(window, ai, opponent);
    }
  }
  for (let row = 0; row <= ROWS - CONNECT; row += 1) {
    for (let col = CONNECT - 1; col < COLS; col += 1) {
      const window = Array.from({ length: CONNECT }, (_, step) => grid[row + step][col - step]);
      score += scoreWindow(window, ai, opponent);
    }
  }
  return score;
}

function minimax(board, depth, alpha, beta, maximizing, aiPlayer, lastRow, lastCol) {
  if (lastRow !== null && lastCol !== null && connectsAt(board, lastRow, lastCol)) {
    const winner = board.grid[lastRow][lastCol];
    if (winner === aiPlayer) return [null, WIN_SCORE + depth];
    return [null, -(WIN_SCORE + depth)];
  }
  if (isFull(board)) return [null, 0];
  if (depth === 0) return [null, evaluatePosition(board, aiPlayer)];

  const moves = orderedColumns(board);
  if (!moves.length) return [null, 0];

  if (maximizing) {
    let bestScore = -INF;
    let bestCol = moves[0];
    for (const col of moves) {
      const child = cloneBoard(board);
      const row = drop(child, col, aiPlayer);
      const [, score] = minimax(child, depth - 1, alpha, beta, false, aiPlayer, row, col);
      if (score > bestScore) {
        bestScore = score;
        bestCol = col;
      }
      alpha = Math.max(alpha, bestScore);
      if (alpha >= beta) break;
    }
    return [bestCol, bestScore];
  }

  const human = otherPlayer(aiPlayer);
  let bestScore = INF;
  let bestCol = moves[0];
  for (const col of moves) {
    const child = cloneBoard(board);
    const row = drop(child, col, human);
    const [, score] = minimax(child, depth - 1, alpha, beta, true, aiPlayer, row, col);
    if (score < bestScore) {
      bestScore = score;
      bestCol = col;
    }
    beta = Math.min(beta, bestScore);
    if (alpha >= beta) break;
  }
  return [bestCol, bestScore];
}

export function chooseMove(board, player, difficulty) {
  const moves = orderedColumns(board);
  if (!moves.length) throw new Error("chooseMove called with no legal column");
  if (difficulty === Difficulty.EASY) {
    return moves[Math.floor(Math.random() * moves.length)];
  }
  const depth = searchDepth(difficulty);
  const [column] = minimax(board, depth, -INF, INF, true, player, null, null);
  return column ?? moves[0];
}
