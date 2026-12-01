r"""Draws the seven figures of the results chapter, one file per figure.

What it does
    Reads two existing result files and the numbers printed in the thesis
    tables, and writes every figure as a PDF (for Overleaf) and as a PNG (for a
    quick look) into the folder  thesis_figures/  next to this script.
    It trains nothing and changes no existing file.

Run (PowerShell, from the repository root)
    .\.venv\Scripts\python.exe make_thesis_figures.py             all seven
    .\.venv\Scripts\python.exe make_thesis_figures.py frontier    only one
    .\.venv\Scripts\python.exe make_thesis_figures.py 5 6         by number

Where the numbers come from
    1 character_ablation    typed in from the development-set table
    2 grapheme_crossings    typed in from the four-language grapheme table
    3 anatomy               superparity/results/anatomy/anatomy.csv
    4 superword_transition  typed in from the t1 table (8k and 80k)
    5 frontier              typed in from the 80k parity-sweep table
    6 parity_scales         typed in from the disparity-by-vocabulary table
    7 interaction           superparity/results/surface_8k/surface.csv

If a number changes in a thesis table, change it in the DATA section below and
run the script again.
"""

from __future__ import annotations

import argparse
import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # write files only, never open a window
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter, NullFormatter

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "thesis_figures"
ANATOMY_CSV = ROOT / "superparity" / "results" / "anatomy" / "anatomy.csv"
SURFACE_CSV = ROOT / "superparity" / "results" / "surface_8k" / "surface.csv"

# ---------------------------------------------------------------------------
# STYLE
# ---------------------------------------------------------------------------

INK = "#0b0b0b"        # labels
INK_SOFT = "#52514e"   # tick labels, small notes
AXIS = "#898781"       # axis lines, phase boundaries
GRID = "#e1e0d9"
BLUE = "#2a78d6"
ORANGE = "#eb6834"
# One hue from light to dark, for series that have an order (darker = larger).
BLUES_4 = ["#86b6ef", "#3987e5", "#1c5cab", "#0d366b"]
BLUES_5 = ["#86b6ef", "#5598e7", "#2a78d6", "#1c5cab", "#0d366b"]
MARKERS_4 = ["o", "s", "^", "D"]

WIDTH = 6.0  # inches; close to the text width of the thesis


def apply_style() -> None:
    plt.rcParams.update({
        "font.size": 9,
        "axes.labelsize": 9,
        "axes.titlesize": 9,
        "axes.titlelocation": "left",
        "xtick.labelsize": 8,
        "ytick.labelsize": 8,
        "legend.fontsize": 8,
        "legend.title_fontsize": 8,
        "legend.frameon": False,
        "text.color": INK,
        "axes.labelcolor": INK,
        "axes.titlecolor": INK,
        "axes.edgecolor": AXIS,
        "axes.linewidth": 0.8,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "xtick.color": AXIS,
        "ytick.color": AXIS,
        "xtick.labelcolor": INK_SOFT,
        "ytick.labelcolor": INK_SOFT,
        "axes.grid": True,
        "axes.axisbelow": True,
        "grid.color": GRID,
        "grid.linewidth": 0.6,
        "lines.linewidth": 1.6,
        "lines.markersize": 5,
        "figure.facecolor": "white",
        "axes.facecolor": "white",
        "savefig.facecolor": "white",
        "pdf.fonttype": 42,  # keep text as text in the PDF
    })


# ---------------------------------------------------------------------------
# DATA typed in from the thesis tables
# ---------------------------------------------------------------------------

# Figure 1. English-Thai development set, 30,000 merges.
# (strategy, Thai tokens, Thai tokens that begin inside a character,
#  then where the label sits: x shift, y shift in points, alignment)
THAI_CHARACTERS = 139_811
CHARACTER_ROWS = [
    ("none", 48_725, 22_011, -7, 0, "right", "center"),
    ("block4", 48_836, 17_808, -7, 0, "right", "center"),
    ("block5", 48_683, 2_703, 0, 7, "center", "bottom"),
    ("block45", 48_687, 785, 0, 7, "center", "bottom"),
    ("block3 = block34", 48_636, 144, 0, -8, "center", "top"),
    ("block35 = block345", 48_640, 48, -3, 7, "left", "bottom"),
]

# Figure 2. FLORES devtest, cross-grapheme tokens per 1,000 output tokens.
# (language, byte constraint only, with the relaxed grapheme check)
CROSSING_ROWS = [
    ("Thai", 10.8, 0.0),
    ("Punjabi", 11.6, 0.0),
    ("Arabic", 7.8, 0.0),
    ("Hindi", 16.3, 3.6),
]

# Figure 4. Bytes per token at selected superword transitions (t1, value).
T1_8K = [(0.05, 3.642), (0.10, 3.667), (0.26, 3.668), (0.52, 3.661), (0.77, 3.648)]
T1_80K = [(0.25, 5.870), (0.50, 5.860), (0.70, 5.850), (0.80, 5.824), (0.90, 5.833)]

# Figure 5. The 80k parity sweep.
# (t2, mean tokens per line, disparity, then where the label sits)
FRONTIER_ROWS = [
    (1.00, 33.77, 1.366, 8, 0, "left", "center"),
    (0.90, 33.66, 1.274, 6, 5, "left", "bottom"),
    (0.75, 33.79, 1.202, 6, 5, "left", "bottom"),
    (0.60, 34.14, 1.148, 6, 5, "left", "bottom"),
    (0.45, 34.47, 1.085, 0, -8, "center", "top"),
    (0.30, 34.69, 1.075, 6, 5, "left", "bottom"),
]

# Figure 6. Disparity at the parity transition points, per vocabulary (t2, value).
# The 8k sweep used a slightly different grid, so its points sit at their real
# positions: 0.50, 0.625 and 0.875 where the other sizes have 0.45, 0.60, 0.90.
DISPARITY_BY_VOCABULARY = [
    ("8k", [(0.50, 1.053), (0.625, 1.125), (0.75, 1.200), (0.875, 1.295), (1.00, 1.529)]),
    ("20k", [(0.45, 1.062), (0.60, 1.125), (0.75, 1.215), (0.90, 1.317), (1.00, 1.451)]),
    ("50k", [(0.45, 1.072), (0.60, 1.134), (0.75, 1.200), (0.90, 1.277), (1.00, 1.371)]),
    ("80k", [(0.45, 1.085), (0.60, 1.148), (0.75, 1.202), (0.90, 1.274), (1.00, 1.366)]),
]


# ---------------------------------------------------------------------------
# HELPERS
# ---------------------------------------------------------------------------

def decimals(n: int) -> FuncFormatter:
    """Tick labels with a fixed number of decimal places."""
    return FuncFormatter(lambda value, _position: f"{value:.{n}f}")


def read_rows(path: Path) -> list[dict]:
    if not path.exists():
        raise SystemExit(f"Missing data file: {path}")
    with open(path, encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def save(fig, stem: str) -> None:
    OUT.mkdir(exist_ok=True)
    for extension in ("pdf", "png"):
        fig.savefig(OUT / f"{stem}.{extension}", dpi=300,
                    bbox_inches="tight", pad_inches=0.03)
    plt.close(fig)
    print(f"  wrote thesis_figures/{stem}.pdf and .png")


# ---------------------------------------------------------------------------
# FIGURES
# ---------------------------------------------------------------------------

def fig_character_ablation(stem: str) -> None:
    """Share of Thai tokens that begin inside a character against tokens per character."""
    fig, ax = plt.subplots(figsize=(WIDTH, 3.6), layout="constrained")
    ax.set_xscale("log")
    for label, thai_tokens, suffix_tokens, dx, dy, ha, va in CHARACTER_ROWS:
        share = 100.0 * suffix_tokens / thai_tokens
        per_character = thai_tokens / THAI_CHARACTERS
        ax.plot(share, per_character, "o", color=BLUE, markersize=6,
                markeredgecolor="white", markeredgewidth=0.8)
        ax.annotate(label, xy=(share, per_character), xytext=(dx, dy),
                    textcoords="offset points", ha=ha, va=va,
                    fontsize=8, family="monospace", color=INK)
    ax.set_xlim(0.05, 100)
    ax.set_xticks([0.1, 1, 10, 100])
    ax.set_xticklabels(["0.1%", "1%", "10%", "100%"])
    ax.xaxis.set_minor_formatter(NullFormatter())
    ax.set_ylim(0.3476, 0.3496)
    ax.set_yticks([0.3478, 0.3482, 0.3486, 0.3490, 0.3494])
    ax.yaxis.set_major_formatter(decimals(4))
    ax.set_xlabel("Share of Thai tokens that begin inside a character (log scale)")
    ax.set_ylabel("Thai tokens per character")
    save(fig, stem)


def fig_grapheme_crossings(stem: str) -> None:
    """Cross-grapheme tokens before and after the relaxed grapheme check."""
    fig, ax = plt.subplots(figsize=(WIDTH, 3.3), layout="constrained")
    positions = list(range(len(CROSSING_ROWS)))
    series = [
        ("Byte constraint only", [row[1] for row in CROSSING_ROWS], -0.19, BLUE),
        ("With the relaxed grapheme check", [row[2] for row in CROSSING_ROWS], 0.19, ORANGE),
    ]
    for name, values, shift, colour in series:
        xs = [position + shift for position in positions]
        ax.bar(xs, values, width=0.36, color=colour, label=name)
        for x, value in zip(xs, values):
            ax.annotate(f"{value:.1f}", xy=(x, value), xytext=(0, 3),
                        textcoords="offset points", ha="center", va="bottom",
                        fontsize=8, color=INK_SOFT)
    ax.set_xticks(positions)
    ax.set_xticklabels([row[0] for row in CROSSING_ROWS])
    ax.tick_params(axis="x", length=0)
    ax.grid(False, axis="x")
    ax.set_ylim(0, 19)
    ax.set_ylabel("Crossings per 1,000 output tokens")
    ax.legend(loc="lower left", bbox_to_anchor=(0.0, 1.01), ncol=2, borderaxespad=0.0)
    save(fig, stem)


def fig_anatomy(stem: str) -> None:
    """Compression and disparity at the checkpoints of one 80k run."""
    rows = read_rows(ANATOMY_CSV)
    merges = [int(row["n_merges"]) for row in rows]
    phases = [row["phase"] for row in rows]
    t1 = max(m for m, phase in zip(merges, phases) if phase == "bpe")
    t2 = max(m for m, phase in zip(merges, phases) if phase == "classical-super")
    xs = [m / 1000 for m in merges]

    fig, (ax_top, ax_bottom) = plt.subplots(2, 1, figsize=(WIDTH, 4.8), sharex=True,
                                            layout="constrained")
    ax_top.plot(xs, [float(row["mean_bytes_per_token"]) for row in rows],
                "-o", color=BLUE, markersize=3.5)
    ax_bottom.plot(xs, [float(row["disparity_ratio"]) for row in rows],
                   "-o", color=BLUE, markersize=3.5)

    for ax in (ax_top, ax_bottom):
        for boundary, name in ((t1, "$t_1$"), (t2, "$t_2$")):
            ax.axvline(boundary / 1000, color=AXIS, linestyle="--", linewidth=0.9)
            ax.text(boundary / 1000 + 0.8, 0.97, name, transform=ax.get_xaxis_transform(),
                    ha="left", va="top", color=INK_SOFT)

    # The name of each phase, written above the upper panel.
    for start, end, name in ((0, t1, "BPE"), (t1, t2, "SuperBPE"),
                             (t2, merges[-1], "parity-super")):
        ax_top.text((start + end) / 2000, 1.03, name, transform=ax_top.get_xaxis_transform(),
                    ha="center", va="bottom", fontsize=8, color=INK_SOFT)

    ax_top.set_ylabel("Bytes per token")
    ax_bottom.set_ylabel("Disparity")
    ax_bottom.set_xlabel("Merges (thousands)")
    ax_bottom.set_xlim(0, 82)
    save(fig, stem)


def fig_superword_transition(stem: str) -> None:
    """Bytes per token against the start of superword merging, 8k and 80k."""
    fig, axes = plt.subplots(1, 2, figsize=(WIDTH, 2.8), layout="constrained")
    panels = ((axes[0], T1_8K, "8k vocabulary"), (axes[1], T1_80K, "80k vocabulary"))
    for ax, points, title in panels:
        ax.plot([p[0] for p in points], [p[1] for p in points], "-o", color=BLUE)
        ax.set_title(title)
        ax.set_xlim(0, 1)
        ax.xaxis.set_major_formatter(decimals(1))
        ax.yaxis.set_major_formatter(decimals(3))
        ax.set_xlabel("$t_1$ (start of superword merging)")
    axes[0].set_ylabel("Bytes per token")
    save(fig, stem)


def fig_frontier(stem: str) -> None:
    """Mean tokens per line against disparity in the 80k parity sweep."""
    fig, ax = plt.subplots(figsize=(WIDTH, 3.8), layout="constrained")
    with_parity = [row for row in FRONTIER_ROWS if row[0] < 1.0]
    ax.plot([row[1] for row in with_parity], [row[2] for row in with_parity],
            "-o", color=BLUE, label="Final parity phase (labels give $t_2$)")
    for t2, tokens, disparity, dx, dy, ha, va in FRONTIER_ROWS:
        if t2 < 1.0:
            text = f"$t_2$ = {t2:.2f}"
        else:
            text = "no parity"
            ax.plot(tokens, disparity, "x", color=INK_SOFT, markersize=7,
                    markeredgewidth=1.8, label="No parity phase")
        ax.annotate(text, xy=(tokens, disparity), xytext=(dx, dy),
                    textcoords="offset points", ha=ha, va=va, fontsize=8, color=INK)
    ax.set_xlim(33.5, 34.95)
    ax.set_ylim(1.04, 1.40)
    ax.xaxis.set_major_formatter(decimals(1))
    ax.yaxis.set_major_formatter(decimals(2))
    ax.set_xlabel("Mean tokens per line")
    ax.set_ylabel("Disparity")
    ax.legend(loc="upper right")
    save(fig, stem)


def fig_parity_scales(stem: str) -> None:
    """Disparity against the start of parity selection, four vocabulary sizes."""
    fig, ax = plt.subplots(figsize=(WIDTH, 3.6), layout="constrained")
    for (name, points), colour, marker in zip(DISPARITY_BY_VOCABULARY, BLUES_4, MARKERS_4):
        ax.plot([p[0] for p in points], [p[1] for p in points],
                marker=marker, color=colour, label=name)
    ax.set_xlim(0.41, 1.03)
    ax.set_xticks([0.45, 0.60, 0.75, 0.90, 1.00])
    ax.xaxis.set_major_formatter(decimals(2))
    ax.yaxis.set_major_formatter(decimals(1))
    ax.set_xlabel("$t_2$ (start of parity selection; 1.00 = no parity)")
    ax.set_ylabel("Disparity")
    ax.legend(title="Vocabulary", loc="upper left")
    save(fig, stem)


def fig_interaction(stem: str) -> None:
    """The 8k grid: one line per t1, disparity and tokens per line against t2."""
    by_t1: dict[float, list[tuple[float, float, float]]] = {}
    for row in read_rows(SURFACE_CSV):
        t1 = round(float(row["t1_frac"]), 2)
        by_t1.setdefault(t1, []).append((float(row["t2_frac"]),
                                         float(row["disparity_ratio"]),
                                         float(row["mean_tokens_per_line"])))
    t1_values = sorted(by_t1)
    if len(t1_values) != len(BLUES_5):
        raise SystemExit(f"Expected {len(BLUES_5)} values of t1 in {SURFACE_CSV.name}, "
                         f"found {len(t1_values)}: {t1_values}")

    fig, (ax_left, ax_right) = plt.subplots(1, 2, figsize=(WIDTH, 2.9), layout="constrained")
    for t1, colour in zip(t1_values, BLUES_5):
        points = sorted(by_t1[t1])
        t2s = [p[0] for p in points]
        ax_left.plot(t2s, [p[1] for p in points], "-o", color=colour,
                     markersize=3.5, linewidth=1.4, label=f"{t1:.2f}")
        ax_right.plot(t2s, [p[2] for p in points], "-o", color=colour,
                      markersize=3.5, linewidth=1.4)
    for ax in (ax_left, ax_right):
        ax.set_xticks([0.2, 0.4, 0.6, 0.8, 1.0])
        ax.xaxis.set_major_formatter(decimals(1))
        ax.set_xlabel("$t_2$ (start of parity selection)")
    ax_left.yaxis.set_major_formatter(decimals(1))
    ax_right.yaxis.set_major_formatter(decimals(1))
    ax_left.set_ylabel("Disparity")
    ax_right.set_ylabel("Mean tokens per line")
    ax_left.legend(title="$t_1$", loc="upper left")
    save(fig, stem)


# In the order in which the figures appear in the chapter.
FIGURES = [
    ("character_ablation", fig_character_ablation),
    ("grapheme_crossings", fig_grapheme_crossings),
    ("anatomy", fig_anatomy),
    ("superword_transition", fig_superword_transition),
    ("frontier", fig_frontier),
    ("parity_scales", fig_parity_scales),
    ("interaction", fig_interaction),
]


def pick(requests: list[str]) -> list[tuple[int, str, object]]:
    numbered = [(index + 1, name, draw) for index, (name, draw) in enumerate(FIGURES)]
    if not requests:
        return numbered
    chosen = []
    for request in requests:
        match = [item for item in numbered if request in (str(item[0]), item[1])]
        if not match:
            names = ", ".join(f"{number} {name}" for number, name, _ in numbered)
            raise SystemExit(f"Unknown figure '{request}'. Choose from: {names}")
        chosen.extend(match)
    return chosen


def main() -> None:
    parser = argparse.ArgumentParser(description="Draw the thesis figures, one file each.")
    parser.add_argument("which", nargs="*",
                        help="figure names or numbers; leave empty to draw all seven")
    args = parser.parse_args()

    apply_style()
    print(f"Writing figures to {OUT}")
    for number, name, draw in pick(args.which):
        draw(f"fig{number}_{name}")
    print("Done. The PNG files are for looking at, the PDF files are for Overleaf.")


if __name__ == "__main__":
    main()
