"""Draws the application icon (assets/icon.png, 1024 px). Run: python scripts/make_icon.py"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import to_rgb
from matplotlib.patches import FancyBboxPatch
from scipy.interpolate import CubicSpline

OUT = Path(__file__).resolve().parents[1] / "assets/icon.png"
N = 1024
# centerline of a stylized pancreas: uncinate process -> head -> neck -> body -> tail
P = np.array([[0.28, 0.41], [0.255, 0.50], [0.295, 0.595], [0.40, 0.635], [0.53, 0.635], [0.65, 0.665], [0.76, 0.715]])
s = np.linspace(0, 1, len(P))
t = np.linspace(0, 1, 800)
cx, cy = CubicSpline(s, P[:, 0])(t), CubicSpline(s, P[:, 1])(t)
r = np.interp(t, [0, 0.1, 0.3, 0.45, 0.6, 0.85, 1], [0.05, 0.075, 0.075, 0.055, 0.058, 0.048, 0.034])

# raster: inside the union of discs along the centerline; color by the nearest centerline position
g = (np.arange(N) + 0.5) / N
X, Y = np.meshgrid(g, g)
d = np.full(X.shape, np.inf)
near = np.zeros(X.shape)
for xi, yi, ri, ti in zip(cx, cy, r, t):
    di = np.hypot(X - xi, Y - yi) / ri
    better = di < d
    d[better], near[better] = di[better], ti
inside = d <= 1
rgba = np.zeros((N, N, 4))
for lo, hi, col in [(0, 0.40, "#3b75af"), (0.40, 0.70, "#ef8636"), (0.70, 1.01, "#519e3e")]:
    m = inside & (near >= lo) & (near < hi)
    rgba[m, :3], rgba[m, 3] = to_rgb(col), 1

fig = plt.figure(figsize=(4, 4), dpi=N / 4)
ax = fig.add_axes([0, 0, 1, 1])
ax.set(xlim=(0, 1), ylim=(0, 1))
ax.axis("off")
ax.add_patch(FancyBboxPatch((0.06, 0.06), 0.88, 0.88, boxstyle="round,pad=0,rounding_size=0.2", fc="#f7f4ee", ec="none"))
ax.imshow(rgba, extent=(0, 1, 0, 1), origin="lower", interpolation="antialiased", zorder=2)
m = (t > 0.16) & (t < 0.95)
ax.plot(cx[m], cy[m], color="#f2c80f", lw=5, solid_capstyle="round", zorder=3)
z = np.linspace(-3, 3, 200)
ax.fill_between(0.5 + z * 0.11, 0.17, 0.17 + 0.12 * np.exp(-z ** 2 / 2), color="#c9d8e8", lw=0)
ax.plot([0.5 + 1.5 * 0.11] * 2, [0.17, 0.30], color="#c0392b", lw=4, solid_capstyle="round")
fig.savefig(OUT, transparent=True)
print("Created", OUT)
