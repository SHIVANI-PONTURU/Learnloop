"""One plotting style for every figure in the results, and the helpers it needs.

The palette is colour, not greyscale, and is chosen so that it survives the two
things a dissertation figure has to survive: being printed in black and white,
and being read by someone with a colour vision deficiency. Every series colour
is separated from its neighbours in lightness as well as in hue, so the bars
remain orderable when the colour is thrown away, and the hues are taken from a
deuteranopia-safe set (blue, amber, teal, plum, slate) rather than the
red/green pair that is the usual failure.
"""
from __future__ import annotations

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

INK = "#1F2933"          # near-black, for axes, edges and text
MUTED = "#6B7684"        # annotations, reference lines
GRID = "#E3E7EB"

# The series palette. Ordered light to dark within each pair so that a stacked
# bar still reads as an ordered sequence in a monochrome print.
BLUE = "#3B7DD8"
AMBER = "#E8A33D"
TEAL = "#2FA39B"
PLUM = "#8E5FA8"
SLATE = "#5C6B7A"
ROSE = "#D2685A"
MIST = "#BFD3EA"

FILLS = (BLUE, AMBER, TEAL, PLUM, SLATE, ROSE)
# Text drawn on top of series i wants this colour to stay legible.
ON_FILL = ("white", "#3D2A05", "white", "white", "white", "white")
HATCHES = ("", "", "", "", "", "")
FILL_ALT = MIST
HATCH_ALT = "///"

# Semantic colours, used where a figure means something by the colour.
TIER_COLOURS = {"easy": TEAL, "medium": AMBER, "hard": ROSE}
GROUNDED = BLUE
UNGROUNDED = AMBER
ACCENT = PLUM

BASE = {
    "figure.dpi": 110,
    "savefig.dpi": 300,
    "savefig.bbox": "tight",
    "savefig.pad_inches": 0.02,
    "font.family": "serif",
    "font.serif": ["DejaVu Serif", "Times New Roman", "Nimbus Roman"],
    "font.size": 9,
    "axes.titlesize": 10,
    "axes.labelsize": 10,
    "xtick.labelsize": 9,
    "ytick.labelsize": 9,
    "legend.fontsize": 9,
    "axes.edgecolor": INK,
    "axes.linewidth": 0.8,
    "axes.labelcolor": INK,
    "axes.facecolor": "white",
    "figure.facecolor": "white",
    "text.color": INK,
    "axes.grid": True,
    "axes.grid.axis": "y",
    "grid.color": GRID,
    "grid.linewidth": 0.7,
    "grid.linestyle": "-",
    "axes.axisbelow": True,
    "xtick.color": INK,
    "ytick.color": INK,
    "xtick.direction": "out",
    "ytick.direction": "out",
    "xtick.major.size": 3,
    "ytick.major.size": 3,
    "legend.frameon": False,
    "lines.linewidth": 1.4,
    "patch.linewidth": 0.7,
    "hatch.linewidth": 0.6,
    "errorbar.capsize": 2.5,
}


def use() -> None:
    plt.rcParams.update(BASE)


def new(width: float = 6.3, height: float = 3.2, **kw):
    """A figure sized for a 17cm text block (A4 with 2cm margins)."""
    use()
    fig, ax = plt.subplots(figsize=(width, height), **kw)
    _despine(ax)
    return fig, ax


def grid(rows: int, cols: int, width: float = 6.3, height: float = 3.2, **kw):
    use()
    fig, axes = plt.subplots(rows, cols, figsize=(width, height), **kw)
    flat = axes.ravel() if hasattr(axes, "ravel") else [axes]
    for ax in flat:
        _despine(ax)
    return fig, axes


def _despine(ax) -> None:
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)


def bar_style(i: int) -> dict:
    """Fill, edge and hatch for series ``i``, cycling past the palette."""
    if i < len(FILLS):
        return {"facecolor": FILLS[i], "edgecolor": INK, "hatch": HATCHES[i]}
    return {"facecolor": FILL_ALT, "edgecolor": INK, "hatch": HATCH_ALT}


def on(i: int) -> str:
    """A text colour that stays legible drawn on top of series ``i``."""
    return ON_FILL[i] if i < len(ON_FILL) else INK


def tier_style(tier: str) -> dict:
    """Fill and edge for a difficulty tier, so tier always means one colour."""
    return {"facecolor": TIER_COLOURS.get(tier, SLATE), "edgecolor": INK}


def legend(ax, labels, *, loc="upper right", ncol=1, **kw):
    """Legend for series drawn in order, series ``i`` taking ``bar_style(i)``."""
    handles = [Patch(**bar_style(i), label=l) for i, l in enumerate(labels)]
    ax.legend(handles=handles, loc=loc, ncol=ncol, **kw)


def legend_for(ax, pairs, *, loc="upper right", ncol=1, **kw):
    """Legend for series drawn out of order: ``pairs`` is [(style_index, label)]."""
    handles = [Patch(**bar_style(i), label=l) for i, l in pairs]
    ax.legend(handles=handles, loc=loc, ncol=ncol, **kw)


def legend_swatches(ax, pairs, *, loc="upper right", ncol=1, **kw):
    """Legend from explicit colours: ``pairs`` is [(colour, label)]."""
    handles = [Patch(facecolor=col, edgecolor=INK, label=l) for col, l in pairs]
    ax.legend(handles=handles, loc=loc, ncol=ncol, **kw)


def value_labels(ax, bars, fmt="{:.0f}", dy=0.01, fontsize=8) -> None:
    """Print each bar's value above it."""
    span = ax.get_ylim()[1] - ax.get_ylim()[0]
    for b in bars:
        h = b.get_height()
        ax.text(b.get_x() + b.get_width() / 2, h + dy * span, fmt.format(h),
                ha="center", va="bottom", fontsize=fontsize, color=INK)


def note(ax, text: str) -> None:
    """A single line under the axis, for an n or an exclusion. Not a caption."""
    ax.annotate(text, xy=(0, -0.30), xycoords="axes fraction", fontsize=8,
                color=MUTED, ha="left", va="top")


def save(fig, out_dir, name: str) -> Path:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    pdf = out / f"{name}.pdf"
    fig.savefig(pdf)
    fig.savefig(out / f"{name}.png")
    plt.close(fig)
    return pdf
