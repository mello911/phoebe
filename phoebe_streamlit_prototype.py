import os
import sys
import subprocess

# ---------------------------
# Auto-launch Streamlit if run directly (VS Code "Run" button)
# ---------------------------
if not os.environ.get("STREAMLIT_RUN"):
    os.environ["STREAMLIT_RUN"] = "1"
    subprocess.run([sys.executable, "-m", "streamlit", "run", __file__])
    sys.exit()

# ---------------------------
# Imports
# ---------------------------
import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import numpy as np

# ---------------------------
# CSV auto-detect
# ---------------------------
script_dir = os.path.dirname(os.path.abspath(__file__))
csv_path = os.path.join(script_dir, "satellites.csv")

st.set_page_config(page_title="Phoebe — LEO Prototype", layout="wide")
st.title("🛰️ Phoebe: LEO Space Traffic Dashboard")

if not os.path.exists(csv_path):
    st.error(f"❌ satellites.csv not found at: {csv_path}")
    st.stop()
else:
    st.success(f"✅ satellites.csv found at: {csv_path}")
    data = pd.read_csv(csv_path)

# ---------------------------
# 3D positions calculation
# ---------------------------
def compute_position(row):
    radius_earth = 6371  # km
    orbit_radius = radius_earth + 400  # default altitude
    if row["OBJECT_NAME"] == "Hubble":
        orbit_radius = radius_earth + 540
    elif row["OBJECT_NAME"] == "Tiangong":
        orbit_radius = radius_earth + 410
    elif row["OBJECT_NAME"] == "ISS":
        orbit_radius = radius_earth + 420
    angle = np.deg2rad(row["MEAN_ANOMALY"])
    x = orbit_radius * np.cos(angle)
    y = orbit_radius * np.sin(angle)
    z = orbit_radius * np.sin(np.deg2rad(row["INCLINATION"]))
    return x, y, z

positions = np.array([compute_position(row) for idx, row in data.iterrows()])
x, y, z = positions[:,0], positions[:,1], positions[:,2]

# ---------------------------
# Simple collision/risk indicator
# ---------------------------
st.subheader("⚠️ Risk / Proximity Analysis")

def distance(p1, p2):
    return np.linalg.norm(np.array(p1)-np.array(p2))

risks = []
for i, row1 in data.iterrows():
    risk_level = 0
    pos1 = compute_position(row1)
    for j, row2 in data.iterrows():
        if i == j: continue
        pos2 = compute_position(row2)
        if distance(pos1, pos2) < 50:  # 50 km threshold
            risk_level += 1
    risks.append(risk_level)

data["Risk_Level"] = risks
st.dataframe(data[["OBJECT_NAME", "Risk_Level"]].sort_values(by="Risk_Level", ascending=False))

# ---------------------------
# Object Type Filter
# ---------------------------
st.subheader("🔍 Filter Objects by Type")
object_types = ["All", "High-Risk (>0)", "Major Satellites (ISS/Hubble/Tiangong)", "Debris/Other"]
selected_type = st.selectbox("Select type:", object_types)

if selected_type == "High-Risk (>0)":
    filtered_data = data[data["Risk_Level"] > 0]
elif selected_type == "Major Satellites (ISS/Hubble/Tiangong)":
    filtered_data = data[data["OBJECT_NAME"].isin(["ISS","Hubble","Tiangong"])]
elif selected_type == "Debris/Other":
    filtered_data = data[~data["OBJECT_NAME"].isin(["ISS","Hubble","Tiangong"])]
else:
    filtered_data = data

# Recompute positions for filtered data
positions_filtered = np.array([compute_position(row) for idx, row in filtered_data.iterrows()])
x_f, y_f, z_f = positions_filtered[:,0], positions_filtered[:,1], positions_filtered[:,2]

# ---------------------------
# Plotly 3D scatter with risk-based coloring/sizing
# ---------------------------
fig = go.Figure()

# Earth sphere
u, v = np.mgrid[0:2*np.pi:50j, 0:np.pi:25j]
xe = 6371*np.cos(u)*np.sin(v)
ye = 6371*np.sin(u)*np.sin(v)
ze = 6371*np.cos(v)
fig.add_trace(go.Surface(x=xe, y=ye, z=ze, colorscale='Blues', opacity=0.5, showscale=False))

# Satellites
marker_colors = []
marker_sizes = []
for idx, row in filtered_data.iterrows():
    if row["OBJECT_NAME"] in ["ISS", "Tiangong", "Hubble"]:
        color = "red"
        size = 8
    else:
        color = "yellow"
        size = 5
    if row["Risk_Level"] > 0:
        color = f"rgb({min(255,50+row['Risk_Level']*50)},0,0)"
        size = 5 + row["Risk_Level"]*2
    marker_colors.append(color)
    marker_sizes.append(size)

fig.add_trace(go.Scatter3d(
    x=x_f, y=y_f, z=z_f,
    mode='markers+text',
    marker=dict(size=marker_sizes, color=marker_colors),
    text=filtered_data["OBJECT_NAME"],
    textposition="top center"
))

fig.update_layout(
    scene=dict(
        xaxis_title='X (km)',
        yaxis_title='Y (km)',
        zaxis_title='Z (km)',
        aspectmode='data'
    ),
    margin=dict(l=0, r=0, b=0, t=50)
)

st.subheader("🌌 3D LEO Visualization")
st.plotly_chart(fig, use_container_width=True)

# ---------------------------
# Summary / Estimated Counts
# ---------------------------
total_objects = len(data)
high_risk_objects = len(data[data["Risk_Level"] > 0])

st.subheader("📊 LEO Summary")
st.markdown(f"""
- **Total tracked objects:** {total_objects}  
- **High-risk objects (close proximity):** {high_risk_objects}  
- **Estimated total satellites in LEO:** ~8000+ (including untracked debris)
""")

# ---------------------------
# Realistic Space Debris Info (Added)
# ---------------------------
st.subheader("🌍 Space Debris Overview")

st.markdown("""
The amount of space debris in orbit continues to rise quickly.  
About **40,000 objects** are now tracked by space surveillance networks, of which about **11,000 are active payloads**.  

However, the actual number of space debris objects larger than 1 cm in size – large enough to cause catastrophic damage – is estimated to be **over 1.2 million**, with over **50,000 objects larger than 10 cm**.
""")
