"""Boxed renderer: banner, then one or two columns of result blocks.

Maps Status to colour; the schema has no layout. Two columns at TWO_COLUMN_MIN
columns wide or more, one below. A row is abbreviated only if it won't fit.
Colours are the terminal's own ANSI colours unless the config's `[colors]`
table gives a `#rrggbb` for a part (COLOR_KEYS).
"""

from __future__ import annotations

import importlib
import re
from collections.abc import Mapping, Sequence
from typing import NamedTuple

from server_motd.model import Result

TWO_COLUMN_MIN = 70

# SGR codes per part when `[colors]` sets nothing for it. "" is uncoloured.
_DEFAULT_SGR = {
    "border": "",
    "title": "1",  # the banner
    "heading": "1",  # each module's title
    "label": "",
    "info": "",
    "ok": "32",
    "warn": "33",
    "crit": "31",
    "unavailable": "31",
}
COLOR_KEYS = tuple(_DEFAULT_SGR)
_BOLD_KEYS = {"title", "heading"}
HEX_COLOR = re.compile(r"^#[0-9A-Fa-f]{6}$")


def _sgr(colors: Mapping[str, str]) -> dict[str, str]:
    """SGR code per part: the default, or 24-bit for a `#rrggbb` override."""
    codes = dict(_DEFAULT_SGR)
    for key, value in colors.items():
        r, g, b = (int(value[i : i + 2], 16) for i in (1, 3, 5))
        bold = "1;" if key in _BOLD_KEYS else ""
        codes[key] = f"{bold}38;2;{r};{g};{b}"
    return codes


class BoxStyle(NamedTuple):
    tl: str
    tr: str
    bl: str
    br: str
    h: str
    v: str
    lt: str  # left tee
    rt: str  # right tee
    tt: str  # tee pointing down
    bt: str  # tee pointing up


BOX_STYLES: dict[str, BoxStyle] = {
    "single": BoxStyle("┌", "┐", "└", "┘", "─", "│", "├", "┤", "┬", "┴"),
    "rounded": BoxStyle("╭", "╮", "╰", "╯", "─", "│", "├", "┤", "┬", "┴"),
    "double": BoxStyle("╔", "╗", "╚", "╝", "═", "║", "╠", "╣", "╦", "╩"),
    "heavy": BoxStyle("┏", "┓", "┗", "┛", "━", "┃", "┣", "┫", "┳", "┻"),
    "ascii": BoxStyle("+", "+", "+", "+", "-", "|", "+", "+", "+", "+"),
}


class _Line(NamedTuple):
    text: str  # may contain escape codes
    width: int  # printable width


_BLANK = _Line("", 0)


class _Paint:
    """Wraps text in a part's SGR code; does nothing when colour is off."""

    def __init__(self, color: bool, colors: Mapping[str, str]) -> None:
        self.codes = _sgr(colors) if color else {}

    def __call__(self, part: str, text: str) -> str:
        code = self.codes.get(part, "")
        return f"\x1b[{code}m{text}\x1b[0m" if code and text else text


def _fit(text: str, width: int) -> str:
    return text if len(text) <= width else text[: max(width - 1, 0)] + "…"


def _block(result: Result, width: int, paint: _Paint) -> list[_Line]:
    title = _fit(result.title, width)
    lines = [_Line(paint("heading", title), len(title))]
    label_w = max((len(r.label) for r in result.rows), default=0)
    for row in result.rows:
        prefix = f"{row.label:<{label_w}}  "
        if len(prefix) >= width:
            prefix = _fit(prefix.rstrip(), width - 1) + " "
        value = _fit(row.value, width - len(prefix))
        label = prefix.rstrip()
        text = (
            paint("label", label)
            + prefix[len(label) :]
            + paint(row.status.value, value)
        )
        lines.append(_Line(text, len(prefix + value)))
    return lines


def _stack(blocks: list[list[_Line]]) -> list[_Line]:
    out: list[_Line] = []
    for block in blocks:
        if out:
            out.append(_BLANK)
        out.extend(block)
    return out


def _split(blocks: list[list[_Line]]) -> list[list[_Line]]:
    """Fill the left column in order until it holds about half the lines."""
    total = sum(len(b) + 1 for b in blocks)
    cut = len(blocks)
    used = 0
    for i, block in enumerate(blocks):
        if used * 2 >= total:
            cut = i
            break
        used += len(block) + 1
    return [_stack(blocks[:cut]), _stack(blocks[cut:])]


def _figlet(title: str, inner: int) -> list[str]:
    """Figlet art for the title, or [] if pyfiglet is absent or art is too wide."""
    try:
        pyfiglet = importlib.import_module("pyfiglet")
        art = str(pyfiglet.figlet_format(title, width=inner))
    except Exception:
        return []
    lines = [s.rstrip() for s in art.splitlines()]
    while lines and not lines[-1]:
        lines.pop()
    while lines and not lines[0]:
        lines.pop(0)
    if not lines or max(len(s) for s in lines) > inner:
        return []
    return lines


def _banner(title: str, inner: int, paint: _Paint) -> list[_Line]:
    art = _figlet(title, inner)
    if not art:
        art = [_fit(title, inner)]
    return [_Line(paint("title", s), len(s)) for s in art]


def _row(
    style: BoxStyle, cells: Sequence[_Line], widths: Sequence[int], paint: _Paint
) -> str:
    v = paint("border", style.v)
    out = v
    for cell, w in zip(cells, widths, strict=True):
        out += f" {cell.text}{' ' * (w - cell.width)} {v}"
    return out


def render(
    results: Sequence[Result],
    width: int,
    color: bool,
    title: str = "",
    box: str = "single",
    colors: Mapping[str, str] | None = None,
) -> str:
    """`colors` maps COLOR_KEYS to `#rrggbb`, already validated."""
    style = BOX_STYLES[box]
    paint = _Paint(color, colors or {})
    width = max(width, 20)
    inner = width - 4
    if width >= TWO_COLUMN_MIN:
        left = (width - 7) // 2
        widths = [left, width - 7 - left]
    else:
        widths = [inner]

    def border(lc: str, mid: str, rc: str, tee: str) -> str:
        if len(widths) == 1:
            return paint("border", lc + mid * (width - 2) + rc)
        line = lc + mid * (widths[0] + 2) + tee + mid * (widths[1] + 2) + rc
        return paint("border", line)

    lines = [paint("border", style.tl + style.h * (width - 2) + style.tr)]
    lines += [_row(style, [b], [inner], paint) for b in _banner(title, inner, paint)]
    lines.append(border(style.lt, style.h, style.rt, style.tt))

    blocks = [_block(r, min(widths), paint) for r in results]
    cols = _split(blocks) if len(widths) == 2 else [_stack(blocks)]
    for i in range(max(len(c) for c in cols)):
        cells = [c[i] if i < len(c) else _BLANK for c in cols]
        lines.append(_row(style, cells, widths, paint))
    lines.append(border(style.bl, style.h, style.br, style.bt))
    return "\n".join(lines) + "\n"
