"""Print δ and write the state diagram.

The table and the diagram are generated from ``DELTA``. They cannot drift
from the machine the game actually runs.

    python -m connect4.export_fsm

Writes, next to the project root:

    fsm_transition_table.md
    fsm_diagram.dot
    fsm_diagram.png   (only when Graphviz ``dot`` is on PATH)
"""

from __future__ import annotations

import shutil
import subprocess
from collections import defaultdict
from pathlib import Path

from connect4.fsm import (
    ACCEPTING,
    EVENT_ORDER,
    Q0,
    SIGMA,
    STATE_ORDER,
    State,
    ordered_transitions,
)

ROOT = Path(__file__).resolve().parents[1]
TABLE_PATH = ROOT / "fsm_transition_table.md"
DOT_PATH = ROOT / "fsm_diagram.dot"
PNG_PATH = ROOT / "fsm_diagram.png"

# Presentational only. The edges still come from δ.
_FILL = {
    State.MENU: "#eef0f4",
    State.PLAYER1_TURN: "#fde8eb",
    State.PLAYER2_TURN: "#fff6d8",
    State.AI_THINKING: "#f3e8ff",
    State.CHECK_RESULT: "#e5f6fb",
    State.PLAYER1_WINS: "#e5f8ea",
    State.PLAYER2_WINS: "#e5f8ea",
    State.DRAW: "#eeeeee",
}


def format_text_table() -> str:
    """δ as a fixed-width text table, prefixed with the five components of M."""
    rows = [
        (source.value, event.value, target.value)
        for (source, event), target in ordered_transitions()
    ]
    headers = ("Current state", "Input symbol", "Next state")
    widths = [
        max(len(headers[index]), *(len(row[index]) for row in rows))
        for index in range(3)
    ]
    line = "  ".join(headers[i].ljust(widths[i]) for i in range(3))
    rule = "  ".join("-" * widths[i] for i in range(3))
    body = [
        "  ".join(row[i].ljust(widths[i]) for i in range(3))
        for row in rows
    ]
    components = [
        "M = (Q, Σ, δ, q0, F)",
        "",
        "Q  = {" + ", ".join(state.value for state in STATE_ORDER) + "}",
        "Σ  = {" + ", ".join(event.value for event in EVENT_ORDER) + "}",
        f"q0 = {Q0.value}",
        "F  = {" + ", ".join(state.value for state in STATE_ORDER if state in ACCEPTING) + "}",
        "",
        "δ",
        line,
        rule,
        *body,
        "",
        f"{len(rows)} defined transitions. Pairs that are not listed are not in δ.",
    ]
    return "\n".join(components)


def format_markdown() -> str:
    """The same table as Markdown, for the project report."""
    lines = [
        "# Connect 4 control machine",
        "",
        "M = (Q, Σ, δ, q₀, F)",
        "",
        "## Q",
        "",
        ", ".join(f"`{state.value}`" for state in STATE_ORDER),
        "",
        "## Σ",
        "",
        ", ".join(f"`{event.value}`" for event in EVENT_ORDER),
        "",
        "Two names from the project brief are several symbols here, because δ has to be a function. From `CHECK_RESULT` a single `WIN_FOUND` cannot lead to both win states, and a single `NO_RESULT` cannot lead to player 1, player 2, and the computer.",
        "",
        "| Brief name | Symbols in Σ |",
        "| --- | --- |",
        "| `START_GAME` | `START_GAME`, `START_AI_GAME` |",
        "| `WIN_FOUND` | `WIN_FOUND_P1`, `WIN_FOUND_P2` |",
        "| `NO_RESULT` | `NO_RESULT_P1`, `NO_RESULT_P2`, `NO_RESULT_AI` |",
        "",
        "`START_GAME` and `START_AI_GAME` both enter `PLAYER1_TURN`. The driver, not Q, remembers which one it sent, and later emits `NO_RESULT_AI` instead of `NO_RESULT_P2`.",
        "",
        "## q₀",
        "",
        f"`{Q0.value}`",
        "",
        "## F",
        "",
        ", ".join(f"`{state.value}`" for state in STATE_ORDER if state in ACCEPTING),
        "",
        "## δ",
        "",
        "| Current state | Input symbol | Next state |",
        "| --- | --- | --- |",
    ]
    for (source, event), target in ordered_transitions():
        lines.append(f"| `{source.value}` | `{event.value}` | `{target.value}` |")
    lines.append("")
    lines.append("Pairs that do not appear in this table are not in δ.")
    lines.append("")
    return "\n".join(lines)


def dot_source() -> str:
    """Graphviz source whose edges are exactly the pairs in δ."""
    grouped: dict[tuple[State, State], list[str]] = defaultdict(list)
    for (source, event), target in ordered_transitions():
        grouped[(source, target)].append(event.value)

    lines = [
        "// Generated from connect4.fsm.DELTA. Do not edit by hand.",
        "// Colors and double outlines are presentational. The edges are exactly δ.",
        "digraph Connect4FSM {",
        "  rankdir=TB;",
        "  labelloc=\"t\";",
        "  label=\"Connect 4 control machine\\nM = (Q, Σ, δ, q0, F)\\nDashed edges are QUIT. Slate edges are RESTART.\";",
        "  fontname=\"Helvetica\";",
        "  nodesep=0.55;",
        "  ranksep=0.75;",
        "  node [fontname=\"Helvetica\", shape=ellipse, style=filled];",
        "  edge [fontname=\"Helvetica\", fontsize=10];",
        "  q0 [shape=none, label=\"q0\", style=\"\"];",
        "  q0 -> MENU;",
    ]
    for state in STATE_ORDER:
        extras: list[str] = []
        if state in ACCEPTING:
            # Double outline: the picture of a state in F.
            extras.append("peripheries=2")
        fill = _FILL[state]
        extras.append(f'fillcolor="{fill}"')
        lines.append(f"  {state.value} [{', '.join(extras)}];")
    lines.append("  { rank=same; PLAYER1_TURN; PLAYER2_TURN; AI_THINKING; }")
    lines.append("  { rank=same; PLAYER1_WINS; PLAYER2_WINS; DRAW; }")
    for (source, target), events in grouped.items():
        label = "\\n".join(events)
        # QUIT and RESTART are in δ, but they are not what ranks the nodes.
        # The play cycle stays turn -> CHECK_RESULT -> next turn, win, or draw.
        extra = ""
        names = set(events)
        if source is not target and names == {"QUIT"}:
            extra = ', constraint=false, style=dashed, color="#8a90a0", fontcolor="#8a90a0"'
        elif source is not target and names == {"RESTART"}:
            extra = ', constraint=false, color="#3d4d6a", fontcolor="#3d4d6a"'
        lines.append(
            f'  {source.value} -> {target.value} [label="{label}"{extra}];'
        )
    lines.append("}")
    return "\n".join(lines) + "\n"


def write_dot(path: Path | None = None) -> Path:
    """Write the diagram source and return the path."""
    destination = path if path is not None else DOT_PATH
    destination.write_text(dot_source(), encoding="utf-8")
    return destination


def render_png(dot_path: Path, png_path: Path) -> bool:
    """Render ``dot_path`` to ``png_path``. Return False if Graphviz is missing."""
    dot = shutil.which("dot")
    if dot is None:
        return False
    subprocess.run(
        [dot, "-Tpng", str(dot_path), "-o", str(png_path)],
        check=True,
    )
    return True


def main() -> None:
    """Print the text table and the Markdown table, then write the files."""
    text = format_text_table()
    markdown = format_markdown()
    print(text)
    print()
    print(markdown)
    TABLE_PATH.write_text(markdown, encoding="utf-8")
    dot_path = write_dot(DOT_PATH)
    print(f"Wrote {TABLE_PATH}")
    print(f"Wrote {dot_path}")
    if render_png(dot_path, PNG_PATH):
        print(f"Wrote {PNG_PATH}")
    else:
        print(
            "Graphviz 'dot' is not installed, so fsm_diagram.png was not rendered. "
            "Install Graphviz and run this command again."
        )


if __name__ == "__main__":
    main()
