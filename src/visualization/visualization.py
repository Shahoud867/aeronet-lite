"""
Visualization Helpers
=====================

Reusable Matplotlib figure builders for the AeroNet dashboard.

All functions return a :class:`matplotlib.figure.Figure` object so that callers
(Streamlit, notebooks, tests) have full control over display and cleanup.

Remember to call ``plt.close(fig)`` after rendering to avoid memory leaks when
building many figures in a loop.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional, Tuple

import matplotlib.pyplot as plt
import numpy as np

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Zone colour palette
# ---------------------------------------------------------------------------

ZONE_COLORS: Dict[str, str] = {
    "Open Field":  "#e5e7eb",
    "Residential": "#86efac",
    "Industrial":  "#f59e0b",
    "Commercial":  "#60a5fa",
    "Hospital":    "#f87171",
    "School":      "#facc15",
}

_FALLBACK_COLOR = "#d1d5db"


def _hex_to_rgb(hex_color: str) -> Tuple[float, float, float]:
    """Convert a ``#RRGGBB`` hex string to a normalised (r, g, b) tuple."""
    h = hex_color.lstrip("#")
    return tuple(int(h[i : i + 2], 16) / 255.0 for i in (0, 2, 4))  # type: ignore[return-value]


# ---------------------------------------------------------------------------
# Grid colour-map builder (shared by zone map and live animation)
# ---------------------------------------------------------------------------


def build_zone_grid(
    grid: List[List[Any]],
) -> Tuple[np.ndarray, List[Tuple[str, str]]]:
    """
    Build an RGB colour array from the zone type of each cell.

    Args:
        grid: 2-D list of :class:`~src.core.grid_model.Cell` objects.

    Returns:
        A 2-tuple ``(color_map, legend)`` where *color_map* is a
        ``(rows, cols, 3)`` float32 array and *legend* is a list of
        ``(zone_name, hex_color)`` pairs.
    """
    rows = len(grid)
    cols = len(grid[0]) if rows else 0
    color_map = np.zeros((rows, cols, 3), dtype=np.float32)

    for r in range(rows):
        for c in range(cols):
            zone = grid[r][c].zone
            hex_color = ZONE_COLORS.get(zone, _FALLBACK_COLOR)
            color_map[r, c] = _hex_to_rgb(hex_color)

    legend = list(ZONE_COLORS.items())
    return color_map, legend


# ---------------------------------------------------------------------------
# Zone map
# ---------------------------------------------------------------------------


def plot_zone_map(grid: List[List[Any]]) -> plt.Figure:
    """
    Render a colour-coded zone map of the city grid.

    Args:
        grid: 2-D list of Cell objects.

    Returns:
        Matplotlib figure.
    """
    color_map, legend = build_zone_grid(grid)
    rows, cols = len(grid), len(grid[0]) if grid else 0

    fig, ax = plt.subplots(figsize=(6, 6))
    ax.imshow(color_map, interpolation="nearest")

    # Grid lines
    ax.set_xticks(np.arange(-0.5, cols, 1), minor=True)
    ax.set_yticks(np.arange(-0.5, rows, 1), minor=True)
    ax.grid(which="minor", color="white", linestyle="-", linewidth=1.5)
    ax.tick_params(which="minor", bottom=False, left=False)
    ax.set_xticks([])
    ax.set_yticks([])

    # Hub / Charging labels
    for r in range(rows):
        for c in range(cols):
            cell = grid[r][c]
            if cell.is_hub:
                ax.text(c, r, "H", ha="center", va="center",
                        color="black", fontweight="bold", fontsize=11)
            if cell.is_charging:
                ax.text(c, r + 0.3, "⚡", ha="center", va="center", fontsize=7)

    # Legend
    for zone, color in legend:
        ax.scatter([], [], color=color, label=zone, s=80)
    ax.legend(loc="upper right", bbox_to_anchor=(1.42, 1.02), framealpha=0.9,
              fontsize=8, title="Zone", title_fontsize=9)

    ax.set_title("City Zone Map", fontsize=13, fontweight="bold")
    fig.tight_layout()
    return fig


# ---------------------------------------------------------------------------
# Demand heatmap
# ---------------------------------------------------------------------------


def plot_demand_heatmap(grid: List[List[Any]]) -> plt.Figure:
    """
    Render a demand intensity heatmap.

    Args:
        grid: 2-D list of Cell objects.

    Returns:
        Matplotlib figure.
    """
    values = np.array([[cell.demand for cell in row] for row in grid], dtype=float)

    fig, ax = plt.subplots(figsize=(6, 5))
    heat = ax.imshow(values, cmap="YlOrRd", interpolation="nearest")
    ax.set_xticks([])
    ax.set_yticks([])
    cbar = fig.colorbar(heat, ax=ax, fraction=0.046, pad=0.04)
    cbar.set_label("Demand", fontsize=9)
    ax.set_title("Delivery Demand Heatmap", fontsize=13, fontweight="bold")
    fig.tight_layout()
    return fig


# ---------------------------------------------------------------------------
# Route map
# ---------------------------------------------------------------------------


def plot_route_map(
    grid: List[List[Any]],
    deliveries: List[Dict[str, Any]],
) -> plt.Figure:
    """
    Render planned drone routes overlaid on a no-fly zone heatmap.

    Args:
        grid:       2-D list of Cell objects.
        deliveries: List of delivery dicts (each must have a ``"route"`` key).

    Returns:
        Matplotlib figure.
    """
    overlay = np.array(
        [[1 if cell.no_fly else 0 for cell in row] for row in grid], dtype=int
    )

    fig, ax = plt.subplots(figsize=(6, 6))
    ax.imshow(overlay, cmap="Reds", alpha=0.35, interpolation="nearest")
    ax.set_xticks([])
    ax.set_yticks([])

    palette = plt.cm.get_cmap("tab10")
    for idx, d in enumerate(deliveries):
        route = d.get("route", [])
        if len(route) < 2:
            continue
        color = palette(idx % 10)
        xs = [pos[1] for pos in route]
        ys = [pos[0] for pos in route]
        ax.plot(xs, ys, linewidth=2, color=color, label=f"D{d.get('id', idx + 1)}", alpha=0.85)
        ax.scatter(xs[0], ys[0], marker="s", color=color, s=60, zorder=5)
        ax.scatter(xs[-1], ys[-1], marker="*", color=color, s=80, zorder=5)

    ax.legend(loc="upper right", bbox_to_anchor=(1.35, 1.02), fontsize=8,
              title="Drones", title_fontsize=9, framealpha=0.9)
    ax.set_title("Route Map with No-Fly Overlay", fontsize=13, fontweight="bold")
    fig.tight_layout()
    return fig
