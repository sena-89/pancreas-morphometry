"""Morphometric markers from a multi-label segmentation (NIfTI).

Volume and thickness are measured on the gland envelope (parenchyma plus lesion); lesion voxels are assigned to the
nearest head, body, or tail voxel. Without a lesion, the envelope equals the parenchyma.
"""
from dataclasses import dataclass, field

import nibabel as nib
import numpy as np
from scipy import ndimage
from skimage import measure as skm


@dataclass
class LabelMap:
    """Integer labels of each structure. Defaults follow PanTS combined_labels.nii.gz. Use None if not available."""
    head: int = 19
    body: int = 18
    tail: int = 20
    pancreas_other: int | None = 17
    duct: int | None = 21
    lesion: int | None = 28
    liver: int | None = 14

    def validate(self):
        v = [x for x in vars(self).values() if x is not None]
        if len(v) != len(set(v)):
            raise ValueError("Each structure needs a different label number.")
        if 0 in v:
            raise ValueError("Label 0 is background and cannot be used for a structure.")


def load_labels(path):
    """Return (integer label array, voxel size in mm) with the slice direction on the third axis."""
    img = nib.load(str(path))
    if len(img.shape) != 3:
        raise ValueError(f"A 3D segmentation is required; this file has shape {img.shape}.")
    if nib.aff2axcodes(img.affine)[2] not in ("S", "I"):
        img = nib.as_closest_canonical(img)
    data = np.asanyarray(img.dataobj)
    lab = np.rint(data).astype(np.int32)
    if not np.allclose(data, lab, atol=1e-3):
        raise ValueError("The file contains non-integer values. Please load a segmentation, not a CT image.")
    return lab, tuple(float(z) for z in img.header.get_zooms()[:3])


def _crop(mask):
    idx = np.argwhere(mask)
    lo, hi = np.maximum(idx.min(0) - 1, 0), np.minimum(idx.max(0) + 2, mask.shape)
    return tuple(slice(a, b) for a, b in zip(lo, hi))


def _edt_index(mask, zooms):
    """Twice the 95th percentile of the interior Euclidean distance transform (mm)."""
    m = mask[_crop(mask)]
    return float(2 * np.percentile(ndimage.distance_transform_edt(m, sampling=zooms)[m], 95))


def _surface(mask, zooms):
    if mask.sum() < 8:
        return np.nan
    v, f, _, _ = skm.marching_cubes(np.pad(mask.astype(np.float32), 1), level=0.5, spacing=zooms)
    return float(skm.mesh_surface_area(v, f))


def _principal_axes(mask, zooms):
    idx = np.argwhere(mask)
    if len(idx) < 10:
        return np.nan, np.nan, np.nan
    pts = idx * np.array(zooms)
    pts = pts - pts.mean(axis=0)
    if len(pts) > 60000:
        pts = pts[:: len(pts) // 60000 + 1]
    ev = np.clip(np.sort(np.linalg.eigvalsh(np.cov(pts, rowvar=False)))[::-1], 1e-9, None)
    return float(2 * np.sqrt(ev[0])), float(np.sqrt(ev[1] / ev[0])), float(np.sqrt(ev[2] / ev[0]))


@dataclass
class Measurement:
    markers: dict                       # marker key -> value (NaN when it cannot be measured)
    duct_present: bool
    liver_ml: float | None
    lesion_ml: float
    parenchyma_ml: float
    slice_mm: float
    warnings: list = field(default_factory=list)


def measure(lab, zooms, labels=None):
    labels = labels or LabelMap()
    labels.validate()
    vox = float(np.prod(zooms)) / 1000.0
    sub = {"head": labels.head, "body": labels.body, "tail": labels.tail}
    panc_ids = [x for x in (labels.pancreas_other, *sub.values()) if x is not None]
    panc = np.isin(lab, panc_ids)
    if not panc.any():
        raise ValueError("No pancreas voxels were found. Please check the label numbers.")
    les = lab == labels.lesion if labels.lesion is not None else np.zeros(lab.shape, bool)
    env = panc | les
    sl = _crop(env)
    L, le, e = lab[sl].copy(), les[sl], env[sl]
    in_sub = np.isin(L, list(sub.values()))
    if le.any() and in_sub.any():
        ind = ndimage.distance_transform_edt(~in_sub, sampling=zooms, return_distances=False, return_indices=True)
        L[le] = L[tuple(ind)][le]

    m = {}
    vol = float(env.sum()) * vox
    m["vol_whole"] = vol
    m["edt_whole"] = _edt_index(e, zooms)
    for name, lid in sub.items():
        r = L == lid
        m[f"vol_{name}"] = float(r.sum()) * vox if r.any() else np.nan
        m[f"edt_{name}"] = _edt_index(r, zooms) if r.any() else np.nan
    area, mm3 = _surface(e, zooms), vol * 1000
    m["sv_ratio"] = area / mm3
    m["sphericity"] = np.pi ** (1 / 3) * (6 * mm3) ** (2 / 3) / area
    m["pca_ax1"], m["elongation"], m["flatness"] = _principal_axes(e, zooms)
    for name in ("head", "tail"):
        m[f"{name}_frac"] = float((L == sub[name]).sum()) * vox / vol
    duct = lab == labels.duct if labels.duct is not None else np.zeros(lab.shape, bool)
    m["duct"] = _edt_index(duct, zooms) if duct.any() else np.nan

    par = float(panc.sum()) * vox
    w = []
    if env[:, :, 0].any() or env[:, :, -1].any():
        w.append("The pancreas or lesion touches the first or last slice, so the gland may be incomplete.")
    if any(np.take(env, i, axis=ax).any() for ax in (0, 1) for i in (0, -1)):
        w.append("The pancreas or lesion touches the side edge of the image, so the gland may be incomplete.")
    if not 15 <= par <= 250:
        w.append(f"Parenchymal volume ({par:.1f} mL) is outside the study limits of 15–250 mL; check the segmentation.")
    if 1 - sum(float((lab == i).sum()) for i in sub.values()) / panc.sum() > 0.5:
        w.append("More than half of the pancreas is not assigned to the head, body, or tail.")
    if zooms[2] > 5:
        w.append(f"Slice thickness ({zooms[2]:.1f} mm) exceeds the study limit of 5 mm.")
    missing = [n for n, i in sub.items() if not (lab == i).any()]
    if missing:
        w.append("No voxels for: " + ", ".join(missing) + ". The combined deviation score cannot be calculated.")
    liver = float((lab == labels.liver).sum()) * vox if labels.liver is not None else 0.0
    return Measurement(m, bool(duct.any()), liver or None, float(les.sum()) * vox, par, zooms[2], w)
