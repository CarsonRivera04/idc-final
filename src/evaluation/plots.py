"""Charts for slides 6 and 7, built from the benchmark summary tables."""
from pathlib import Path

import matplotlib

# draw to files only, no window needed
matplotlib.use("Agg")
import matplotlib.pyplot as plt

PROJECT_ROOT = Path(__file__).resolve().parents[2]
FIGURE_DIR = PROJECT_ROOT / "reports" / "figures"

# same labels and colors as app.py so the slides match the map
ROUTE_LABELS = {
    "B1_Strava": "Original route",
    "B2_Shortest": "Shortest",
    "B3_Happy_Only": "Happy-only",
    "B4_Crime_Only": "Crime-only",
    "B5_Traffic_Only": "Crash-only",
    "Ours_RightOfWay": "Right-of-Way",
}
ROUTE_COLORS = {
    "B1_Strava": "#808080",
    "B2_Shortest": "#FF0000",
    "B3_Happy_Only": "#2ECC71",
    "B4_Crime_Only": "#9B59B6",
    "B5_Traffic_Only": "#E67E22",
    "Ours_RightOfWay": "#0066FF",
}
PANELS = [
    ("crime_per_km", "Crime incidents per km", "lower is better"),
    ("crash_per_km", "Pedestrian crashes per km", "lower is better"),
    ("qol_pct", "Length near park or restroom (%)", "higher is better"),
    ("detour_pct", "Detour vs. shortest (%)", "lower is better"),
]
TEXT_COLOR = "#333333"
GRID_COLOR = "#DDDDDD"


def style_axis(ax):
    # light grid and no box so the bars stand out
    ax.grid(axis="y", color=GRID_COLOR, linewidth=0.8)
    ax.set_axisbelow(True)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.tick_params(colors=TEXT_COLOR, length=0)


def plot_model_comparison(summary):
    # baselines first and Right-of-Way last so it stands apart
    models = [m for m in ROUTE_LABELS if m in summary.index]
    labels = [ROUTE_LABELS.get(m, m) for m in models]
    colors = [ROUTE_COLORS.get(m, "#808080") for m in models]

    fig, axes = plt.subplots(2, 2, figsize=(12, 7.5))
    for ax, (column, title, note) in zip(axes.flat, PANELS):
        values = summary.loc[models, column]
        bars = ax.bar(labels, values, color=colors, width=0.7, edgecolor="white", linewidth=2)
        ax.set_title(f"{title}\n({note})", color=TEXT_COLOR, fontsize=11, loc="left")
        ax.bar_label(bars, fmt="%.1f", color=TEXT_COLOR, fontsize=9, padding=2)
        ax.tick_params(axis="x", labelrotation=30, labelsize=9)
        style_axis(ax)
    fig.suptitle("Average over all test routes", color=TEXT_COLOR, fontsize=13, x=0.01, ha="left")
    fig.tight_layout()
    fig.savefig(FIGURE_DIR / "benchmark_comparison.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


def plot_lambda_sensitivity(sweep_summary):
    fig, ax = plt.subplots(figsize=(8, 5))
    detour = sweep_summary["detour_pct"]
    lines = [
        ("crime_reduction_pct", "Crime per km", ROUTE_COLORS["B4_Crime_Only"], "o"),
        ("crash_reduction_pct", "Crashes per km", ROUTE_COLORS["B5_Traffic_Only"], "s"),
    ]
    for column, label, color, marker in lines:
        ax.plot(detour, sweep_summary[column], color=color, linewidth=2, marker=marker, markersize=8, label=label)
        # direct label at the end of each line
        ax.annotate(label, (detour.iloc[-1], sweep_summary[column].iloc[-1]),
                    xytext=(8, 0), textcoords="offset points", color=TEXT_COLOR, va="center", fontsize=9)

    # write the lambda value above each point of the top line
    top = sweep_summary[["crime_reduction_pct", "crash_reduction_pct"]].max(axis=1)
    for lam, x, y in zip(sweep_summary.index, detour, top):
        ax.annotate(f"λ={lam:g}", (x, y), xytext=(0, 10), textcoords="offset points",
                    ha="center", color="#666666", fontsize=8)

    ax.axhline(0, color="#999999", linewidth=1)
    ax.set_xlabel("Average detour vs. shortest path (%)", color=TEXT_COLOR)
    ax.set_ylabel("Reduction vs. shortest path (%)", color=TEXT_COLOR)
    ax.set_title("Right-of-Way: safety gained for extra distance", color=TEXT_COLOR, loc="left")
    ax.legend(frameon=False, loc="upper left")
    # extra room above the points so the lambda labels are not cut off
    ax.margins(y=0.15)
    ax.grid(color=GRID_COLOR, linewidth=0.8)
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    fig.tight_layout()
    fig.savefig(FIGURE_DIR / "lambda_sensitivity.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


def make_all_plots(summary, sweep_summary):
    FIGURE_DIR.mkdir(parents=True, exist_ok=True)
    plot_model_comparison(summary)
    plot_lambda_sensitivity(sweep_summary)
    print(f"Saved charts to {FIGURE_DIR}")
