/** Connect 4 board rules — parity with connect4/game_logic.py */

export const ROWS = 6;
export const COLS = 7;
export const CONNECT = 4;
export const EMPTY = 0;
export const PLAYER1 = 1;
export const PLAYER2 = 2;

export const Outcome = Object.freeze({
  INVALID: "INVALID",
  NO_RESULT: "NO_RESULT",
  WIN: "WIN",
  DRAW: "DRAW",
});

const DIRECTIONS = [
  [0, 1],
  [1, 0],
  [1, 1],
  [1, -1],
];

export function otherPlayer(player) {
  return player === PLAYER1 ? PLAYER2 : PLAYER1;
}

export function createBoard(grid = null) {
  if (grid) {
    return { grid: grid.map((row) => row.slice()) };
  }
  return {
    grid: Array.from({ length: ROWS }, () => Array(COLS).fill(EMPTY)),
  };
}

export function cloneBoard(board) {
  return createBoard(board.grid);
}

export function cell(board, row, col) {
  return board.grid[row][col];
}

export function inBounds(row, col) {
  return row >= 0 && row < ROWS && col >= 0 && col < COLS;
}

export function canDrop(board, col) {
  return col >= 0 && col < COLS && board.grid[0][col] === EMPTY;
}

export function validColumns(board) {
  return Array.from({ length: COLS }, (_, col) => col).filter((col) => canDrop(board, col));
}

export function isFull(board) {
  return board.grid[0].every((value) => value !== EMPTY);
}

export function landingRow(board, col) {
  if (!canDrop(board, col)) return null;
  for (let row = ROWS - 1; row >= 0; row -= 1) {
    if (board.grid[row][col] === EMPTY) return row;
  }
  return null;
}

export function drop(board, col, player) {
  const row = landingRow(board, col);
  if (row === null) return null;
  board.grid[row][col] = player;
  return row;
}

export function connectsAt(board, row, col) {
  const player = board.grid[row][col];
  if (player === EMPTY) return false;
  for (const [dr, dc] of DIRECTIONS) {
    let count = 1;
    for (const sign of [-1, 1]) {
      for (let step = 1; step < CONNECT; step += 1) {
        const r = row + dr * step * sign;
        const c = col + dc * step * sign;
        if (!inBounds(r, c) || board.grid[r][c] !== player) break;
        count += 1;
      }
    }
    if (count >= CONNECT) return true;
  }
  return false;
}

export function winningCells(board) {
  for (let row = 0; row < ROWS; row += 1) {
    for (let col = 0; col < COLS; col += 1) {
      const player = board.grid[row][col];
      if (player === EMPTY) continue;
      for (const [dr, dc] of DIRECTIONS) {
        const cells = [[row, col]];
        let ok = true;
        for (let step = 1; step < CONNECT; step += 1) {
          const r = row + dr * step;
          const c = col + dc * step;
          if (!inBounds(r, c) || board.grid[r][c] !== player) {
            ok = false;
            break;
          }
          cells.push([r, c]);
        }
        if (ok) return cells;
      }
    }
  }
  return null;
}

export function classify(board, lastRow, lastCol) {
  if (lastRow !== null && lastCol !== null && connectsAt(board, lastRow, lastCol)) {
    return Outcome.WIN;
  }
  if (isFull(board)) return Outcome.DRAW;
  return Outcome.NO_RESULT;
}

export function applyMove(board, col, player) {
  const row = drop(board, col, player);
  if (row === null) return { outcome: Outcome.INVALID, row: null };
  return { outcome: classify(board, row, col), row };
}
