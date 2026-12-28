"""Create examples/synthetic_labels.nii.gz: an artificial gland (not derived from any patient), PanTS label numbers."""
from pathlib import Path

import nibabel as nib
import numpy as np
from scipy import ndimage

sp = np.array([2.0, 2.0, 2.0])
shape = (150, 100, 90)
g = np.stack(np.meshgrid(*[np.arange(n) * s for n, s in zip(shape, sp)], indexing="ij"), -1)
t = np.linspace(0, 1, 120)
line = np.c_[110 + 130 * t, 95 + 28 * np.sin(np.pi * t), 70 + 45 * t]
radius = 13.5 - 4.5 * t + 2.5 * np.exp(-((t - 0.05) / 0.12) ** 2)
part, depth = np.full(shape, -1.0), np.full(shape, -np.inf)
for ti, c, r in zip(t, line, radius):
    d = r - np.linalg.norm((g - c) * [1, 1, 0.9], axis=-1)
    hit = d > depth
    depth[hit], part[hit] = d[hit], ti
lab = np.zeros(shape, np.uint8)
inside = depth > 0
for lo, hi, v in ((-1, 0.36, 19), (0.36, 0.67, 18), (0.67, 2, 20)):
    lab[inside & (part >= lo) & (part < hi)] = v
core = np.zeros(shape, bool)
for c in line[8:112]:
    core[tuple(np.rint(c / sp).astype(int))] = True
lab[ndimage.binary_dilation(core) & inside] = 21
liver = (((g - [50, 110, 110]) / [48, 75, 68]) ** 2).sum(-1) < 1
lab[liver & ~inside] = 14
out = Path(__file__).resolve().parents[1] / "examples/synthetic_labels.nii.gz"
nib.save(nib.Nifti1Image(lab, np.diag([*sp, 1.0])), out)
print("wrote", out)
