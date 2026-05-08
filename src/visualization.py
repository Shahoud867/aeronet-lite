import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ZONE_COLORS = {
    "Open Field": "#e5e7eb",
    "Residential": "#86efac",
    "Industrial": "#f59e0b",
    "Commercial": "#60a5fa",
    "Hospital": "#f87171",
    "School": "#facc15",
}

def build_zone_grid(grid):
    zone_names = [[cell.zone for cell in row] for row in grid]
    color_map = np.zeros((len(grid), len(grid[0]), 3))
    legend = []
    for r in range(len(grid)):
        for c in range(len(grid[0])):
            zone = zone_names[r][c]
            hex_color = ZONE_COLORS.get(zone, "#d1d5db")
            rgb = tuple(int(hex_color[i : i + 2], 16) / 255.0 for i in (1, 3, 5))
            color_map[r, c] = rgb
    for zone, color in ZONE_COLORS.items():
        legend.append((zone, color))
    return color_map, legend

def plot_zone_map(grid):
    color_map, legend = build_zone_grid(grid)
    fig, ax = plt.subplots(figsize=(6, 6))
    ax.imshow(color_map)
    ax.set_xticks([])
    ax.set_yticks([])
    for zone, color in legend:
        ax.scatter([], [], color=color, label=zone)
    ax.legend(loc="upper right", bbox_to_anchor=(1.4, 1.0))
    ax.set_title("Zone Map")
    return fig

def plot_demand_heatmap(grid):
    values = np.array([[cell.demand for cell in row] for row in grid], dtype=float)
    fig, ax = plt.subplots(figsize=(6, 5))
    heat = ax.imshow(values, cmap="YlOrRd")
    ax.set_xticks([])
    ax.set_yticks([])
    fig.colorbar(heat, ax=ax, fraction=0.046, pad=0.04)
    ax.set_title("Demand Heatmap")
    return fig

def plot_route_map(grid, deliveries):
    overlay = np.array([[1 if cell.no_fly else 0 for cell in row] for row in grid], dtype=int)
    fig, ax = plt.subplots(figsize=(6, 6))
    ax.imshow(overlay, cmap="Reds", alpha=0.35)
    ax.set_xticks([])
    ax.set_yticks([])

    for d in deliveries:
        route = d.get("route", [])
        if len(route) < 2:
            continue
        xs = [pos[1] for pos in route]
        ys = [pos[0] for pos in route]
        ax.plot(xs, ys, linewidth=2)
        ax.scatter(xs[0], ys[0], marker="s", color="black")
        ax.scatter(xs[-1], ys[-1], marker="o", color="black")

    ax.set_title("Route Map with No-Fly Overlay")
    return fig
