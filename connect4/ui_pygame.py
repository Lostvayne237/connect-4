"""Pygame view.

The fall, the short pause on CHECK_RESULT, and the wait while the
computer searches are presentation timing. They are not extra states of
M. The only state changes are the ``Match`` methods, and each of those
calls ``FSM.transition``.

The sidebar that shows Q, δ, and the trace is optional. Play does not
need it, so the window opens on the board alone. C, or the Context
button, opens and closes that sidebar.
"""

from __future__ import annotations

import logging
import math
import os
import threading
from typing import Callable

logger = logging.getLogger(__name__)

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import pygame

from connect4.ai import Difficulty, choose_move
from connect4.fsm import State
from connect4.game_logic import COLS, ROWS, Player

CELL = 78
PIECE_R = 26
RADIUS = 30
FRAME_PAD = 16
OUTER = 28
PLAY_W = 704
PANEL_W = 404
PANEL_GAP = 18
HEIGHT = 824
BOARD_W = CELL * COLS
BOARD_H = CELL * ROWS
BOARD_Y = 188
BUTTON_H = 44

BG_TOP = (18, 36, 52)
BG_BOTTOM = (8, 12, 20)
BOARD = (24, 108, 204)
BOARD_SLAB = (10, 54, 118)
HOLE = (8, 16, 28)
HOLE_SHADOW = (4, 8, 16)
RED = (226, 64, 74)
RED_DARK = (164, 34, 46)
RED_LIGHT = (255, 176, 168)
YELLOW = (246, 198, 62)
YELLOW_DARK = (184, 132, 24)
YELLOW_LIGHT = (255, 232, 168)
INK = (248, 246, 240)
MUTED = (164, 176, 196)
LINE = (52, 72, 98)
CARD = (16, 32, 48)
PANEL = (12, 24, 38)
PANEL_EDGE = (42, 64, 90)
BUTTON = (26, 44, 66)
BUTTON_HOVER = (40, 68, 100)
BUTTON_ON = (22, 112, 170)
BUTTON_OFF = (22, 32, 48)
AMBER = (240, 178, 96)
WIN_RING = (255, 236, 176)

# How long CHECK_RESULT stays on screen, and the minimum time AI_THINKING
# stays up even when the search returns immediately. Not part of δ.
CHECK_HOLD_SECONDS = 0.24
THINK_MIN_SECONDS = 0.35
FALL_SECONDS = 0.34

DIFFICULTY_COPY = {
    Difficulty.EASY: "Picks any legal column.",
    Difficulty.MEDIUM: "Looks three moves ahead.",
    Difficulty.HARD: "Looks four moves ahead.",
}

STATE_ACCENT = {
    State.MENU: (150, 162, 182),
    State.PLAYER1_TURN: RED,
    State.PLAYER2_TURN: YELLOW,
    State.AI_THINKING: (186, 156, 240),
    State.CHECK_RESULT: (96, 210, 224),
    State.PLAYER1_WINS: (120, 214, 150),
    State.PLAYER2_WINS: (120, 214, 150),
    State.DRAW: (186, 190, 204),
}


def _sans(size: int, *, bold: bool = False) -> pygame.font.Font:
    return pygame.font.SysFont("avenirnext,helveticaneue,helvetica,arial", size, bold=bold)


def _mono(size: int, *, bold: bool = False) -> pygame.font.Font:
    return pygame.font.SysFont("menlo,consolas,dejavusansmono,couriernew", size, bold=bold)


class Button:
    """A labeled rectangle. ``selected`` marks the current difficulty or an open toggle."""

    def __init__(
        self,
        rect: tuple[int, int, int, int],
        label: str,
        action: Callable[[], None],
        *,
        subtitle: str = "",
        accent: tuple[int, int, int] | None = None,
        selected_border: tuple[int, int, int] | None = None,
    ) -> None:
        self.rect = pygame.Rect(rect)
        self.label = label
        self.subtitle = subtitle
        self.accent = accent
        self.selected_border = selected_border or WIN_RING
        self.action = action
        self.selected = False
        self.enabled = True

    def draw(
        self,
        surface: pygame.Surface,
        font: pygame.font.Font,
        subfont: pygame.font.Font,
        mouse: tuple[int, int],
    ) -> None:
        hovered = self.enabled and self.rect.collidepoint(mouse)
        if not self.enabled:
            fill = BUTTON_OFF
        elif self.selected:
            fill = BUTTON_ON
        elif hovered:
            fill = BUTTON_HOVER
        else:
            fill = BUTTON
        radius = 16 if self.rect.h >= 60 else 12
        pygame.draw.rect(surface, fill, self.rect, border_radius=radius)
        border = self.selected_border if self.selected else LINE
        pygame.draw.rect(surface, border, self.rect, width=2, border_radius=radius)
        title_color = INK if self.enabled else MUTED
        if self.subtitle:
            title = font.render(self.label, True, title_color)
            sub_color = (214, 224, 236) if self.enabled else MUTED
            sub = subfont.render(self.subtitle, True, sub_color)
            text_x = self.rect.x + (58 if self.accent else 22)
            block_h = title.get_height() + 4 + sub.get_height()
            text_y = self.rect.centery - block_h // 2
            surface.blit(title, (text_x, text_y))
            surface.blit(sub, (text_x, text_y + title.get_height() + 4))
            if self.accent is not None:
                pygame.draw.circle(surface, self.accent, (self.rect.x + 30, self.rect.centery), 9)
                pygame.draw.circle(
                    surface,
                    (255, 255, 255),
                    (self.rect.x + 27, self.rect.centery - 3),
                    3,
                )
            return
        text = font.render(self.label, True, title_color)
        surface.blit(text, text.get_rect(center=self.rect.center))

    def click(self, pos: tuple[int, int]) -> bool:
        if self.enabled and self.rect.collidepoint(pos):
            self.action()
            return True
        return False


class DropAnim:
    """A piece falling from the preview slot to its landing cell."""

    def __init__(self, col: int, row: int, player: int, start_y: float, end_y: float) -> None:
        self.col = col
        self.row = row
        self.player = player
        self.start_y = start_y
        self.end_y = end_y
        self.elapsed = 0.0
        self.duration = FALL_SECONDS

    def y(self) -> float:
        """Ease-in so the piece accelerates like a drop."""
        t = min(1.0, self.elapsed / self.duration)
        t = t * t
        return self.start_y + (self.end_y - self.start_y) * t

    @property
    def done(self) -> bool:
        return self.elapsed >= self.duration


class App:
    """Window, input, and the timers that reveal each state of M."""

    def __init__(self, match_cls: type) -> None:
        pygame.font.init()
        self.match = match_cls(trace=True, strict=True)
        self.clock = pygame.time.Clock()
        self.running = True
        self.difficulty = Difficulty.HARD
        self.show_context = False
        self.phase = "idle"  # idle | falling | checking | thinking
        self.phase_left = 0.0
        self.anim: DropAnim | None = None
        self.hover_col: int | None = None
        self._ai_lock = threading.Lock()
        self._ai_token = 0
        self._ai_col: int | None = None
        self._ai_ready = False
        self._cursor: int | None = None
        self._bg: pygame.Surface | None = None
        self._wash: pygame.Surface | None = None
        self._wash_key: tuple[object, ...] | None = None

        self.font_title = _sans(32, bold=True)
        self.font_status = _sans(22, bold=True)
        self.font_ui = _sans(16)
        self.font_small = _sans(14)
        self.font_button = _sans(18, bold=True)
        self.font_num = _sans(15, bold=True)
        self.font_state = _mono(18, bold=True)
        self.font_mono = _mono(12)

        self.screen: pygame.Surface
        self.board_x = 0
        self.board_y = BOARD_Y
        self.preview_y = 0
        self.controls_y = 0
        self.panel_x = 0
        self._menu_x = 0
        self._menu_top_y = 0
        self._diff_label_y = 0
        self._blurb_y = 0

        self._build_buttons()
        self._layout()

    def run(self) -> None:
        while self.running:
            dt = min(0.05, self.clock.tick(60) / 1000.0)
            self._events()
            if not self.running:
                break
            self._tick(dt)
            self._draw()
        pygame.quit()

    def _build_buttons(self) -> None:
        self.context_button = Button(
            (0, 0, 10, 10),
            "Context",
            self._toggle_context,
            selected_border=(170, 220, 232),
        )
        self.pvp_button = Button(
            (0, 0, 10, 10),
            "Two players",
            self._start_pvp,
            subtitle="Red against yellow",
            accent=RED,
        )
        self.ai_button = Button(
            (0, 0, 10, 10),
            "vs Computer",
            self._start_ai,
            subtitle="You play red",
            accent=YELLOW,
        )
        self.diff_buttons: list[tuple[Difficulty, Button]] = []
        labels = {
            Difficulty.EASY: "Easy",
            Difficulty.MEDIUM: "Medium",
            Difficulty.HARD: "Hard",
        }
        for difficulty in Difficulty:
            button = Button(
                (0, 0, 10, 10),
                labels[difficulty],
                lambda d=difficulty: self._select_difficulty(d),
            )
            self.diff_buttons.append((difficulty, button))
        self.restart_button = Button((0, 0, 10, 10), "Restart", self._restart)
        self.menu_button = Button((0, 0, 10, 10), "Menu", self._go_menu)
        self.quit_button = Button((0, 0, 10, 10), "Quit", self._quit)

    def _layout(self) -> None:
        """Place the board, and grow the window only while the sidebar is open."""
        play_right = OUTER + PLAY_W
        width = play_right + OUTER
        if self.show_context:
            self.panel_x = play_right + PANEL_GAP
            width = self.panel_x + PANEL_W + OUTER
        else:
            self.panel_x = -1
        self.board_x = OUTER + (PLAY_W - BOARD_W) // 2
        self.board_y = BOARD_Y
        self.preview_y = self.board_y - FRAME_PAD - PIECE_R - 12
        self.controls_y = HEIGHT - 88
        self.screen = pygame.display.set_mode((width, HEIGHT))
        self._bg = None
        self._wash = None
        self._wash_key = None
        self.context_button.rect = pygame.Rect(OUTER + PLAY_W - 116, 16, 116, 36)
        self._place_controls()

    def _toggle_context(self) -> None:
        self.show_context = not self.show_context
        self._layout()

    def _place_controls(self) -> None:
        by = self.controls_y
        bw, gap = 150, 12
        if self.match.state is State.MENU:
            self.restart_button.enabled = False
            self.menu_button.enabled = False
            self.restart_button.rect.topleft = (-1000, -1000)
            self.menu_button.rect.topleft = (-1000, -1000)
            self.quit_button.rect = pygame.Rect(OUTER + (PLAY_W - bw) // 2, by, bw, BUTTON_H)
        else:
            self.restart_button.enabled = True
            self.menu_button.enabled = True
            group = 3 * bw + 2 * gap
            x = self.board_x + (BOARD_W - group) // 2
            self.restart_button.rect = pygame.Rect(x, by, bw, BUTTON_H)
            self.menu_button.rect = pygame.Rect(x + bw + gap, by, bw, BUTTON_H)
            self.quit_button.rect = pygame.Rect(x + 2 * (bw + gap), by, bw, BUTTON_H)

        card_w = 456
        self._menu_x = OUTER + (PLAY_W - card_w) // 2
        self._menu_top_y = self._menu_top()
        top = self._menu_top_y
        self.pvp_button.rect = pygame.Rect(self._menu_x, top + 40, card_w, 72)
        self.ai_button.rect = pygame.Rect(self._menu_x, top + 124, card_w, 72)
        self._diff_label_y = top + 220
        diff_y = top + 246
        gap_d = 10
        dw = (card_w - 2 * gap_d) // 3
        for index, (_difficulty, button) in enumerate(self.diff_buttons):
            button.rect = pygame.Rect(self._menu_x + index * (dw + gap_d), diff_y, dw, 44)
        self._blurb_y = diff_y + 58

    def _menu_top(self) -> int:
        block = 340
        area_top = 118
        area_bottom = self.controls_y - 12
        return area_top + max(0, (area_bottom - area_top - block) // 2)

    def _select_difficulty(self, difficulty: Difficulty) -> None:
        # Difficulty is an argument to the search, not a state in Q.
        self.difficulty = difficulty

    def _start_pvp(self) -> None:
        if self.match.state is not State.MENU:
            return
        self._cancel_motion()
        self.match.start_pvp()

    def _start_ai(self) -> None:
        if self.match.state is not State.MENU:
            return
        self._cancel_motion()
        self.match.start_ai(self.difficulty)

    def _restart(self) -> None:
        if self.match.state is State.MENU:
            return
        self._cancel_motion()
        self.match.restart()

    def _go_menu(self) -> None:
        if self.match.state is State.MENU:
            return
        self._cancel_motion()
        self.match.back_to_menu()

    def _quit(self) -> None:
        self._cancel_motion()
        if self.match.state is not State.MENU:
            self.match.back_to_menu()
        self.running = False

    def _cancel_motion(self) -> None:
        """Drop a fall or a search result that has not been committed yet."""
        with self._ai_lock:
            self._ai_token += 1
            self._ai_ready = False
            self._ai_col = None
        self.anim = None
        self.phase = "idle"
        self.phase_left = 0.0

    def _events(self) -> None:
        self._place_controls()
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self._quit()
                return
            if event.type == pygame.KEYDOWN:
                self._key(event.key)
            elif event.type == pygame.MOUSEMOTION:
                self.hover_col = self._column_at(event.pos) if self._show_board() else None
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                self._click(event.pos)

    def _key(self, key: int) -> None:
        if key in (pygame.K_ESCAPE, pygame.K_q):
            self._quit()
        elif key == pygame.K_c:
            self._toggle_context()
        elif key == pygame.K_r:
            self._restart()
        elif key == pygame.K_m:
            self._go_menu()
        elif pygame.K_1 <= key <= pygame.K_7:
            self._play_column(key - pygame.K_1)
        elif pygame.K_KP1 <= key <= pygame.K_KP7:
            self._play_column(key - pygame.K_KP1)

    def _click(self, pos: tuple[int, int]) -> None:
        if self.context_button.click(pos):
            return
        if self.match.state is State.MENU:
            if self.quit_button.click(pos):
                return
            if self.pvp_button.click(pos) or self.ai_button.click(pos):
                return
            for _difficulty, button in self.diff_buttons:
                if button.click(pos):
                    return
            return
        if self.quit_button.click(pos) or self.restart_button.click(pos) or self.menu_button.click(pos):
            return
        col = self._column_at(pos)
        if col is not None:
            self._play_column(col)

    def _play_column(self, col: int) -> None:
        if self.phase != "idle" or not self.match.human_can_play():
            return
        # request_drop emits DROP_PIECE and, when the column is open, remembers
        # who is dropping. The piece is committed later, in land().
        row = self.match.request_drop(col)
        if row is None or self.match.pending_player is None:
            return
        self._start_fall(col, row, self.match.pending_player)

    def _start_fall(self, col: int, row: int, player: int) -> None:
        _cx, end_y = self._center(col, row)
        self.anim = DropAnim(col, row, player, float(self.preview_y), float(end_y))
        self.phase = "falling"

    def _tick(self, dt: float) -> None:
        if self.phase == "falling" and self.anim is not None:
            self.anim.elapsed += dt
            if self.anim.done:
                self.anim = None
                self.match.land()
                if self.match.state is State.CHECK_RESULT:
                    self.phase = "checking"
                    self.phase_left = CHECK_HOLD_SECONDS
                else:
                    self.phase = "idle"
        elif self.phase == "checking":
            self.phase_left -= dt
            if self.phase_left <= 0:
                self.match.leave_check()
                if self.match.state is State.AI_THINKING:
                    self.phase = "thinking"
                    self.phase_left = THINK_MIN_SECONDS
                    self._start_search()
                else:
                    self.phase = "idle"
        elif self.phase == "thinking":
            self.phase_left -= dt
            with self._ai_lock:
                ready = self._ai_ready
                col = self._ai_col
            if ready and self.phase_left <= 0 and col is not None:
                with self._ai_lock:
                    self._ai_ready = False
                row = self.match.begin_ai_drop(col)
                if row is None:
                    self.phase = "idle"
                else:
                    self._start_fall(col, row, int(Player.TWO))

    def _start_search(self) -> None:
        """Search on a copy of the board so the window can keep drawing AI_THINKING."""
        with self._ai_lock:
            self._ai_token += 1
            token = self._ai_token
            self._ai_ready = False
            self._ai_col = None
        board = self.match.board.clone()
        difficulty = self.match.difficulty or Difficulty.HARD

        def work() -> None:
            try:
                chosen = choose_move(board, Player.TWO, difficulty)
            except Exception:
                logger.exception("computer search failed; playing the first open column")
                legal = board.valid_columns()
                chosen = legal[0] if legal else 0
            with self._ai_lock:
                if token == self._ai_token:
                    self._ai_col = chosen
                    self._ai_ready = True

        threading.Thread(target=work, name="connect4-ai", daemon=True).start()

    def _show_board(self) -> bool:
        return self.match.state is not State.MENU

    def _column_at(self, pos: tuple[int, int]) -> int | None:
        x, y = pos
        top = self.board_y - FRAME_PAD - 70
        hit = pygame.Rect(self.board_x, top, BOARD_W, self.board_y + BOARD_H - top)
        if not hit.collidepoint(x, y):
            return None
        col = (x - self.board_x) // CELL
        if 0 <= col < COLS:
            return int(col)
        return None

    def _center(self, col: int, row: int) -> tuple[int, int]:
        x = self.board_x + col * CELL + CELL // 2
        y = self.board_y + row * CELL + CELL // 2
        return x, y

    def _frame_rect(self) -> pygame.Rect:
        return pygame.Rect(
            self.board_x - FRAME_PAD,
            self.board_y - FRAME_PAD,
            BOARD_W + 2 * FRAME_PAD,
            BOARD_H + 2 * FRAME_PAD,
        )

    def _turn_color(self) -> tuple[int, int, int]:
        state = self.match.state
        if state in (State.PLAYER1_TURN, State.PLAYER1_WINS):
            return RED
        if state in (State.PLAYER2_TURN, State.PLAYER2_WINS):
            return YELLOW
        return STATE_ACCENT.get(state, INK)

    def _mode_text(self) -> str:
        if self.match.state is State.MENU:
            return ""
        if self.match.versus_ai:
            name = self.match.difficulty.name.title() if self.match.difficulty is not None else "Computer"
            return f"vs Computer  ·  {name}"
        return "Two players"

    def _draw(self) -> None:
        self._place_controls()
        self.screen.blit(self._background(), (0, 0))
        if self._show_board():
            self.screen.blit(self._color_wash(self._turn_color()), (0, 0))
        self._draw_header()
        if self._show_board():
            self._draw_board()
        else:
            self._draw_menu()
        self._draw_footer()
        if self.show_context:
            self._draw_panel()
        self._update_cursor()
        pygame.display.flip()

    def _background(self) -> pygame.Surface:
        size = self.screen.get_size()
        if self._bg is not None and self._bg.get_size() == size:
            return self._bg
        surf = pygame.Surface(size)
        height = max(1, size[1] - 1)
        for y in range(size[1]):
            t = y / height
            color = tuple(int(a + (b - a) * t) for a, b in zip(BG_TOP, BG_BOTTOM))
            pygame.draw.line(surf, color, (0, y), (size[0], y))
        self._bg = surf
        return surf

    def _color_wash(self, color: tuple[int, int, int]) -> pygame.Surface:
        """A soft tint of the side to move, so the table follows the turn."""
        key = (color, self.screen.get_width())
        if self._wash is not None and self._wash_key == key:
            return self._wash
        width = self.screen.get_width()
        band = 220
        surf = pygame.Surface((width, band), pygame.SRCALPHA)
        red, green, blue = color
        for y in range(band):
            fade = (1 - y / band) ** 2
            alpha = int(42 * fade)
            if alpha:
                pygame.draw.line(surf, (red, green, blue, alpha), (0, y), (width, y))
        self._wash = surf
        self._wash_key = key
        return surf

    def _draw_header(self) -> None:
        mark_y = 34
        self._draw_disc(OUTER + 12, mark_y, 1, 11)
        self._draw_disc(OUTER + 28, mark_y, 2, 11)
        title = self.font_title.render("Connect 4", True, INK)
        title_y = mark_y - title.get_height() // 2
        self.screen.blit(title, (OUTER + 50, title_y))

        self.context_button.label = "Hide" if self.show_context else "Context"
        self.context_button.selected = self.show_context
        self.context_button.draw(self.screen, self.font_ui, self.font_small, pygame.mouse.get_pos())

        status_y = 70
        if not self._show_board():
            sub = self.font_ui.render("Four in a row. Red goes first.", True, MUTED)
            self.screen.blit(sub, (OUTER, status_y))
            return

        color = self._turn_color()
        pygame.draw.circle(self.screen, color, (OUTER + 7, status_y + 11), 6)
        label = self.font_status.render(self._status_text(), True, color)
        self.screen.blit(label, (OUTER + 22, status_y))
        aside = self.match.note or self._mode_text()
        aside_color = AMBER if self.match.note else MUTED
        aside_img = self.font_small.render(aside, True, aside_color)
        self.screen.blit(
            aside_img,
            aside_img.get_rect(right=OUTER + PLAY_W, centery=status_y + 12),
        )

    def _status_text(self) -> str:
        status = self.match.status()
        if self.match.state is State.AI_THINKING:
            dots = "." * (1 + (pygame.time.get_ticks() // 280) % 3)
            return f"Computer is thinking{dots}"
        return status

    def _phase_note(self) -> str:
        if self.phase == "falling":
            return "Falling. MOVE_VALID fires when the piece lands."
        if self.phase == "checking":
            return "Holding CHECK_RESULT."
        if self.match.note:
            return self.match.note
        return ""

    def _draw_menu(self) -> None:
        card = pygame.Rect(self._menu_x - 28, self._menu_top_y - 8, 512, self._blurb_y - self._menu_top_y + 44)
        shadow = card.move(0, 10)
        shade = pygame.Surface((shadow.w, shadow.h), pygame.SRCALPHA)
        pygame.draw.rect(shade, (0, 0, 0, 70), shade.get_rect(), border_radius=22)
        self.screen.blit(shade, shadow.topleft)
        pygame.draw.rect(self.screen, CARD, card, border_radius=22)
        pygame.draw.rect(self.screen, LINE, card, width=1, border_radius=22)

        heading = self.font_status.render("Play", True, INK)
        self.screen.blit(heading, (self._menu_x, self._menu_top_y))

        mouse = pygame.mouse.get_pos()
        self.pvp_button.draw(self.screen, self.font_button, self.font_small, mouse)
        self.ai_button.draw(self.screen, self.font_button, self.font_small, mouse)

        label = self.font_small.render("DIFFICULTY", True, MUTED)
        self.screen.blit(label, (self._menu_x, self._diff_label_y))
        for difficulty, button in self.diff_buttons:
            button.selected = difficulty is self.difficulty
            button.draw(self.screen, self.font_button, self.font_small, mouse)
        blurb = self.font_small.render(DIFFICULTY_COPY[self.difficulty], True, INK)
        self.screen.blit(blurb, (self._menu_x, self._blurb_y))

    def _draw_board(self) -> None:
        frame = self._frame_rect()
        slab = frame.move(0, 8)
        pygame.draw.rect(self.screen, BOARD_SLAB, slab, border_radius=28)
        pygame.draw.rect(self.screen, BOARD, frame, border_radius=28)

        if (
            self.phase == "idle"
            and self.match.human_can_play()
            and self.hover_col is not None
        ):
            shade = pygame.Surface((CELL - 10, BOARD_H - 12), pygame.SRCALPHA)
            tint = RED if self.match.state is State.PLAYER1_TURN else YELLOW
            shade.fill((*tint, 38))
            self.screen.blit(shade, (self.board_x + self.hover_col * CELL + 5, self.board_y + 6))

        winning = set(self.match.winning_cells or [])
        for row in range(ROWS):
            for col in range(COLS):
                self._draw_cell(row, col, winning)

        if self.anim is not None:
            cx, _cy = self._center(self.anim.col, self.anim.row)
            self._draw_disc(cx, int(self.anim.y()), self.anim.player, PIECE_R)

        if (
            self.phase == "idle"
            and self.match.human_can_play()
            and self.hover_col is not None
            and self.match.board.can_drop(self.hover_col)
        ):
            player = 1 if self.match.state is State.PLAYER1_TURN else 2
            cx, _cy = self._center(self.hover_col, 0)
            self._draw_disc(cx, self.preview_y, player, PIECE_R, ghost=True)

        self._draw_column_numbers()

    def _draw_column_numbers(self) -> None:
        y = self._frame_rect().bottom + 14
        can_play = self.phase == "idle" and self.match.human_can_play()
        for col in range(COLS):
            hovered = can_play and col == self.hover_col
            if hovered:
                color = RED if self.match.state is State.PLAYER1_TURN else YELLOW
            else:
                color = MUTED
            label = self.font_num.render(str(col + 1), True, color)
            cx = self.board_x + col * CELL + CELL // 2
            self.screen.blit(label, label.get_rect(center=(cx, y + 8)))

    def _draw_cell(self, row: int, col: int, winning: set[tuple[int, int]]) -> None:
        cx, cy = self._center(col, row)
        pygame.draw.circle(self.screen, HOLE_SHADOW, (cx, cy + 2), RADIUS)
        pygame.draw.circle(self.screen, HOLE, (cx, cy), RADIUS)
        piece = self.match.board.cell(row, col)
        if piece == 0:
            return
        self._draw_disc(cx, cy, piece, PIECE_R)
        if (row, col) in winning:
            pulse = 4 + int(1.5 * (1 + math.sin(pygame.time.get_ticks() / 160)))
            pygame.draw.circle(self.screen, WIN_RING, (cx, cy), PIECE_R + pulse, width=3)

    def _draw_disc(self, cx: int, cy: int, player: int, radius: int, *, ghost: bool = False) -> None:
        color = RED if player == 1 else YELLOW
        dark = RED_DARK if player == 1 else YELLOW_DARK
        light = RED_LIGHT if player == 1 else YELLOW_LIGHT
        if ghost:
            pad = 4
            size = radius * 2 + pad * 2
            blob = pygame.Surface((size, size), pygame.SRCALPHA)
            pygame.draw.circle(blob, (*color, 150), (radius + pad, radius + pad), radius)
            pygame.draw.circle(
                blob,
                (*light, 120),
                (radius + pad - radius // 3, radius + pad - radius // 3),
                max(3, radius // 5),
            )
            self.screen.blit(blob, (cx - radius - pad, cy - radius - pad))
            return
        pygame.draw.circle(self.screen, dark, (cx, cy + 2), radius)
        pygame.draw.circle(self.screen, color, (cx, cy), radius)
        pygame.draw.circle(
            self.screen,
            light,
            (cx - radius // 3, cy - radius // 3),
            max(3, radius // 5),
        )

    def _draw_footer(self) -> None:
        mouse = pygame.mouse.get_pos()
        if self.match.state is not State.MENU:
            self.restart_button.draw(self.screen, self.font_button, self.font_small, mouse)
            self.menu_button.draw(self.screen, self.font_button, self.font_small, mouse)
        self.quit_button.draw(self.screen, self.font_button, self.font_small, mouse)
        if self._show_board():
            hint = "1–7 drop    ·    R restart    ·    M menu    ·    C context    ·    Esc quit"
        else:
            hint = "C  context     ·     Esc  quit"
        image = self.font_small.render(hint, True, MUTED)
        self.screen.blit(image, image.get_rect(midtop=(OUTER + PLAY_W // 2, self.controls_y + BUTTON_H + 10)))

    def _draw_panel(self) -> None:
        rect = pygame.Rect(self.panel_x, OUTER, PANEL_W, HEIGHT - 2 * OUTER)
        pygame.draw.rect(self.screen, PANEL, rect, border_radius=18)
        pygame.draw.rect(self.screen, PANEL_EDGE, rect, width=1, border_radius=18)

        x = self.panel_x + 22
        y = OUTER + 20
        inner = PANEL_W - 44
        y = self._blit(self.font_small, "CONTEXT", MUTED, x, y)
        y = self._blit(self.font_ui, "State machine", INK, x, y + 2)
        y += 14
        y = self._blit(self.font_small, "M = (Q, Σ, δ, q0, F)", INK, x, y)
        y = self._blit(self.font_small, "q0 = MENU", MUTED, x, y + 6)
        y = self._blit(self.font_small, "F = PLAYER1_WINS, PLAYER2_WINS, DRAW", MUTED, x, y + 2)
        y += 18
        y = self._blit(self.font_small, "CURRENT STATE", MUTED, x, y)

        state = self.match.state
        pill = pygame.Rect(x, y + 8, inner, 48)
        pygame.draw.rect(self.screen, (8, 14, 24), pill, border_radius=12)
        accent = STATE_ACCENT[state]
        if state is State.AI_THINKING:
            pulse = 0.55 + 0.45 * math.sin(pygame.time.get_ticks() / 160)
            accent = tuple(min(255, int(channel * (0.7 + 0.3 * pulse))) for channel in accent)
        pygame.draw.rect(self.screen, accent, (pill.x, pill.y + 8, 6, pill.h - 16), border_radius=3)
        label = self.font_state.render(state.value, True, INK)
        self.screen.blit(label, (pill.x + 20, pill.centery - label.get_height() // 2))
        y = pill.bottom + 10

        accepting = "yes" if self.match.fsm.is_accepting() else "no"
        accept_color = STATE_ACCENT[State.PLAYER1_WINS] if self.match.fsm.is_accepting() else MUTED
        y = self._blit(self.font_small, f"in F?   {accepting}", accept_color, x, y)
        y += 16
        y = self._blit(self.font_small, "DRIVER", MUTED, x, y)
        y = self._blit(self.font_ui, self.match.mode_label(), INK, x, y + 2)
        note = self._phase_note()
        if note:
            y += 12
            y = self._blit(self.font_small, note, AMBER, x, y)
        y += 18
        history = self.match.accepted_history()
        shown = history[-8:]
        if len(history) > 8:
            caption = f"LAST 8 TRANSITIONS   ·   {len(history)} total"
        else:
            caption = "TRANSITIONS"
        y = self._blit(self.font_small, caption, MUTED, x, y)
        y += 8
        if not shown:
            self._blit(self.font_small, "None yet. Start a game.", MUTED, x, y + 4)
            return
        for index, step in enumerate(shown):
            row = pygame.Rect(x, y, inner, 26)
            if index % 2 == 0:
                pygame.draw.rect(self.screen, (20, 34, 50), row, border_radius=6)
            image = self._fit(self.font_mono, step.format(), INK, inner - 16)
            self.screen.blit(image, (x + 8, row.centery - image.get_height() // 2))
            y = row.bottom + 4

    def _blit(self, font: pygame.font.Font, text: str, color: tuple[int, int, int], x: int, y: int) -> int:
        image = font.render(text, True, color)
        self.screen.blit(image, (x, y))
        return y + image.get_height()

    def _fit(self, font: pygame.font.Font, text: str, color: tuple[int, int, int], max_width: int) -> pygame.Surface:
        if font.size(text)[0] <= max_width:
            return font.render(text, True, color)
        trimmed = text
        while trimmed and font.size(trimmed + "…")[0] > max_width:
            trimmed = trimmed[:-1]
        return font.render(trimmed + "…", True, color)

    def _update_cursor(self) -> None:
        pos = pygame.mouse.get_pos()
        pointer = self._points_at_control(pos)
        cursor = pygame.SYSTEM_CURSOR_HAND if pointer else pygame.SYSTEM_CURSOR_ARROW
        if cursor != self._cursor:
            pygame.mouse.set_cursor(cursor)
            self._cursor = cursor

    def _points_at_control(self, pos: tuple[int, int]) -> bool:
        if self.context_button.rect.collidepoint(pos):
            return True
        if self.quit_button.enabled and self.quit_button.rect.collidepoint(pos):
            return True
        if self.match.state is State.MENU:
            buttons = [self.pvp_button, self.ai_button]
            buttons.extend(button for _difficulty, button in self.diff_buttons)
            return any(button.rect.collidepoint(pos) for button in buttons)
        if self.restart_button.rect.collidepoint(pos) or self.menu_button.rect.collidepoint(pos):
            return True
        return (
            self.phase == "idle"
            and self.match.human_can_play()
            and self._column_at(pos) is not None
        )


def run_game(match_cls: type) -> None:
    """Create the window and run until Quit."""
    pygame.init()
    pygame.display.set_caption("Connect 4")
    App(match_cls).run()
