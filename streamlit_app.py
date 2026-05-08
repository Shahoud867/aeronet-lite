import streamlit as st
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import time

from src.simulation import run_simulation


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


def build_demand_heatmap(grid):
    values = np.array([[cell.demand for cell in row] for row in grid], dtype=float)
    return values


def build_no_fly_overlay(grid):
    overlay = np.array([[1 if cell.no_fly else 0 for cell in row] for row in grid], dtype=int)
    return overlay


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
    values = build_demand_heatmap(grid)
    fig, ax = plt.subplots(figsize=(6, 5))
    heat = ax.imshow(values, cmap="YlOrRd")
    ax.set_xticks([])
    ax.set_yticks([])
    fig.colorbar(heat, ax=ax, fraction=0.046, pad=0.04)
    ax.set_title("Demand Heatmap")
    return fig


def plot_route_map(grid, deliveries):
    values = build_no_fly_overlay(grid)
    fig, ax = plt.subplots(figsize=(6, 6))
    ax.imshow(values, cmap="Reds", alpha=0.35)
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


def deliveries_table(deliveries):
    rows = []
    for d in deliveries:
        rows.append({
            "Delivery": d["id"],
            "Hub": d.get("hub"),
            "Pickup": d.get("pickup"),
            "Dropoff": d.get("dropoff"),
            "Status": d.get("status"),
            "Delayed": d.get("delayed"),
            "Cost": round(d.get("route_cost", 0.0), 2),
        })
    return pd.DataFrame(rows)


def plot_live_map(sim_data, t):
    grid = sim_data["grid"]
    color_map, legend = build_zone_grid(grid)
    
    fig, ax = plt.subplots(figsize=(7, 7))
    ax.imshow(color_map)
    
    # Draw Grid Lines
    ax.set_xticks(np.arange(-0.5, len(grid[0]), 1), minor=True)
    ax.set_yticks(np.arange(-0.5, len(grid), 1), minor=True)
    ax.grid(which='minor', color='white', linestyle='-', linewidth=2)
    ax.tick_params(which="minor", bottom=False, left=False)
    ax.set_xticks([])
    ax.set_yticks([])
    
    # Legend manually 
    for zone, color in legend:
        ax.scatter([], [], color=color, label=zone)
    
    # Draw Hub / Base points
    for r in range(len(grid)):
        for c in range(len(grid[0])):
            cell = grid[r][c]
            if cell.is_hub:
                ax.text(c, r, 'H', ha='center', va='center', color='black', fontweight='bold', fontsize=12)
            if cell.is_charging:
                ax.text(c, r+0.25, 'C', ha='center', va='center', color='green', fontweight='bold', fontsize=8)
                
    # Draw Disruption
    if t >= sim_data.get("disruption_tick", 5):
        dr, dc = sim_data["disruption_cell"]
        ax.scatter(dc, dr, s=300, marker='X', color='red', label="No-Fly Zone Active")

    # Draw Drones & Routes
    colors = ['black', 'purple', 'blue', 'brown', 'gray', 'pink']
    
    for idx, d in enumerate(sim_data["deliveries"]):
        path = d.get("full_path", [])
        if not path:
            continue
            
        c_idx = idx % len(colors)
        color = colors[c_idx]
        
        curr_pos = path[min(t, len(path)-1)]
        past_path = path[:min(t+1, len(path))]
        
        # Line up to current time
        xs = [p[1] for p in past_path]
        ys = [p[0] for p in past_path]
        ax.plot(xs, ys, linewidth=3, alpha=0.6, color=color)
        
        # Drone Marker
        ax.scatter(curr_pos[1], curr_pos[0], s=120, marker='o', color=color, edgecolors='white', zorder=5)
        ax.text(curr_pos[1], curr_pos[0]-0.25, f"D{d['id']}", ha='center', fontsize=9, fontweight='bold')
    
    ax.legend(loc="upper left", bbox_to_anchor=(1.05, 1.0))
    ax.set_title(f"AeroNet Live Drone Tracking - Tick {t}")
    
    return fig


def render_dashboard(sim_data):
    st.title("AeroNet Lite - Simulation Dashboard")

    st.subheader("🎬 Live Animated Simulation")
    map_placeholder = st.empty()
    status_placeholder = st.empty()
    
    max_ticks = max([len(d.get("full_path", [])) for d in sim_data["deliveries"]] + [0])
    
    for t in range(max_ticks):
        fig = plot_live_map(sim_data, t)
        map_placeholder.pyplot(fig)
        status_placeholder.markdown(f"**Animating frame {t}/{max_ticks}** \n*(Rendering Drone Movements)*")
        time.sleep(0.4)
        plt.close(fig) # Prevent memory leaks
        
    status_placeholder.success("Simulation Complete! Scroll down for analysis metrics.")

    summary = sim_data["summary"]
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Completed", summary["completed"])
    col2.metric("Delayed", summary["delayed"])
    col3.metric("Failed", summary["failed"])
    col4.metric("Total", summary["total"])

    st.subheader("Zone Map")
    st.pyplot(plot_zone_map(sim_data["grid"]))

    st.subheader("Demand Heatmap")
    st.pyplot(plot_demand_heatmap(sim_data["grid"]))

    st.subheader("Route Map")
    st.pyplot(plot_route_map(sim_data["grid"], sim_data["deliveries"]))

    st.subheader("Fleet Selection")
    st.json(sim_data["fleet_result"])

    st.subheader("Demand Forecast")
    st.write(f"Predicted demand: {sim_data['demand']['value']} (normalized {sim_data['demand']['normalized']:.2f})")

    st.subheader("Anomaly Detection")
    st.write(sim_data["anomaly_label"])

    st.subheader("Deliveries")
    st.dataframe(deliveries_table(sim_data["deliveries"]))

    st.subheader("Event Log")
    st.dataframe(pd.DataFrame(sim_data["event_log"], columns=["Event"]))

    st.subheader("Step-by-Step Log")
    st.dataframe(pd.DataFrame(sim_data["step_log"]))


def main():
    st.sidebar.title("Simulation Controls")
    demand_hour = st.sidebar.slider("Demand hour", 0, 23, 12)
    demand_temp = st.sidebar.slider("Temperature", 0.0, 40.0, 20.0, 0.5)
    demand_humidity = st.sidebar.slider("Humidity", 10.0, 100.0, 65.0, 1.0)
    deliveries = st.sidebar.slider("Initial deliveries", 3, 10, 5)
    budget = st.sidebar.slider("Drone budget", 3000, 15000, 5000, 500)
    anomaly_battery = st.sidebar.slider("Battery drop", 0.0, 1.0, 0.9, 0.05)
    anomaly_speed = st.sidebar.slider("Speed", 0.0, 1.0, 0.5, 0.05)
    anomaly_route = st.sidebar.slider("Route deviation", 0.0, 1.0, 0.2, 0.05)

    if st.sidebar.button("Run Simulation"):
        sim_data = run_simulation(
            max_steps=20,
            num_deliveries=deliveries,
            budget=budget,
            demand_inputs={"hour": demand_hour, "temp": demand_temp, "humidity": demand_humidity},
            anomaly_inputs={
                "battery_drop": anomaly_battery,
                "speed": anomaly_speed,
                "route_deviation": anomaly_route,
            },
        )
        render_dashboard(sim_data)
    else:
        st.info("Set parameters and click Run Simulation")


if __name__ == "__main__":
    main()
