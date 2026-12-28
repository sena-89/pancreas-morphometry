"""Local web interface: streamlit run app.py"""
import tempfile
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import streamlit as st

from pancmorph import LabelMap, NormativeModel, load_labels, measure

ROOT = Path(__file__).resolve().parent
PHASES = {"Non-contrast": "Non-contrast", "Arterial": "Arterial", "Venous": "Portal venous", "Delay": "Delayed"}

st.set_page_config(page_title="Pancreas morphometry", page_icon=str(ROOT / "assets/icon.png"), layout="wide")
st.title("Pancreas morphometry")
st.warning("Research use only. Not a medical device and not for clinical diagnosis.")


@st.cache_resource
def model():
    return NormativeModel()


@st.cache_data(show_spinner="Measuring the pancreas…")
def analyze(raw, suffix, labels):
    with tempfile.TemporaryDirectory() as t:
        p = Path(t) / f"seg{suffix}"
        p.write_bytes(raw)
        lab, zooms = load_labels(p)
    lm = LabelMap(**dict(labels))
    r = measure(lab, zooms, lm)
    view = np.zeros((lab.shape[0], lab.shape[2]), int)
    for code, i in enumerate((lm.pancreas_other, lm.head, lm.body, lm.tail, lm.duct, lm.lesion), 1):
        if i is not None:
            view[(lab == i).any(axis=1)] = code
    return vars(r), view, zooms


@st.cache_data(show_spinner="Loading the CT image…")
def load_view(seg_raw, seg_suffix, ct_raw, ct_suffix):
    """Segmentation and CT reoriented to RAS for display only (measurements use the original grid)."""
    import nibabel as nib
    out = []
    with tempfile.TemporaryDirectory() as t:
        for raw, suffix, name in ((seg_raw, seg_suffix, "seg"), (ct_raw, ct_suffix, "ct")):
            p = Path(t) / f"{name}{suffix}"
            p.write_bytes(raw)
            img = nib.as_closest_canonical(nib.load(str(p)))
            out.append((np.asanyarray(img.dataobj), tuple(float(z) for z in img.header.get_zooms()[:3])))
    (seg, zs), (ct, zc) = out
    if seg.shape != ct.shape:
        raise ValueError(f"The CT ({ct.shape}) and the segmentation ({seg.shape}) do not have the same size.")
    return np.rint(seg).astype(np.int16), ct.astype(np.int16), zs


nm = model()
with st.sidebar:
    st.header("1. Segmentation")
    up = st.file_uploader("Multi-label segmentation (.nii or .nii.gz)", type=["nii", "gz"])
    demo = st.checkbox("Use the synthetic example", value=False)
    ct_up = st.file_uploader("CT image (optional, for viewing; same grid as the segmentation)", type=["nii", "gz"])
    with st.expander("Label numbers (default: PanTS)"):
        st.caption("Use 0 for a structure that is not in the file.")
        d = LabelMap()
        labels = {k: int(st.number_input(k.replace("_", " ").capitalize(), 0, 9999, getattr(d, k)))
                  for k in ("head", "body", "tail", "pancreas_other", "duct", "lesion", "liver")}
        labels = {k: (v or None) if k not in ("head", "body", "tail") else v for k, v in labels.items()}
    st.header("2. Patient and scan")
    age = st.number_input("Age (years)", int(nm.age_range[0]), int(nm.age_range[1]), value=None)
    sex = st.selectbox("Sex", ["F", "M"], index=None, format_func={"F": "Female", "M": "Male"}.get)
    phase = st.selectbox("Contrast phase", list(PHASES), index=None, format_func=PHASES.get)
    stype = st.selectbox("Study type", nm.study_types, index=nm.study_types.index("abdomen / abdomen-pelvis"))
    manual_liver = st.number_input("Liver volume (mL), only if the liver is not segmented", 0, 6000, 0)

if not (up or demo):
    st.info("Load a segmentation on the left, or tick the synthetic example. Files stay on this computer.")
    st.stop()
name = "synthetic_labels.nii.gz" if demo else up.name
raw = (ROOT / "examples/synthetic_labels.nii.gz").read_bytes() if demo else up.getvalue()
try:
    r, view, zooms = analyze(raw, ".nii.gz" if name.endswith(".gz") else ".nii", tuple(labels.items()))
except Exception as e:  # shown to the user instead of a traceback
    st.error(f"This file could not be measured: {e}")
    st.stop()
for w in r["warnings"]:
    st.warning(w)
if None in (age, sex, phase):
    st.info("Segmentation loaded. Enter age, sex, and contrast phase to see the results.")
    st.stop()
liver = manual_liver or r["liver_ml"]
if not liver:
    st.error("Liver volume is needed as a body-size measure. Set the liver label or enter the volume.")
    st.stop()

cov = dict(sex=sex, liver_ml=liver, phase=phase, slice_mm=r["slice_mm"], study_type=stype)
rows, d2, thr = nm.score(r["markers"], age=age, **cov)
t = pd.DataFrame(rows)
t["outside"] = t.z.abs() > 1.96

a, b, c, e = st.columns(4)
a.metric("Whole-gland volume", f"{r['markers']['vol_whole']:.1f} mL")
b.metric("Duct mask", "Present" if r["duct_present"] else "Absent")
c.metric("Lesion volume", f"{r['lesion_ml']:.1f} mL" if r["lesion_ml"] else "No lesion label")
e.metric("Markers outside ±1.96 SD", f"{int(t.outside.sum())} of {int(t.z.notna().sum())}")
if d2 is None:
    st.info("The combined deviation score needs all 15 markers and is not available for this file.")
elif d2 > thr:
    st.error(f"**Combined shape deviation: above the reference range** (score {d2:.1f}; reference 95th percentile {thr:.1f}).")
else:
    st.success(f"**Combined shape deviation: within the reference range** (score {d2:.1f}; reference 95th percentile {thr:.1f}).")
st.caption("By definition, 5% of reference glands exceed this limit. Most glands with a lesion do not, "
           "so a result within range does not exclude disease.")

left, right = st.columns([3, 2])
with left:
    st.subheader("Measurements")
    show = t.assign(**{"Reference range": [f"{x.low:.3g} – {x.high:.3g}" for x in t.itertuples()],
                       "Marker": [f"{x.marker} ({x.unit})" if x.unit else x.marker for x in t.itertuples()],
                       "Measured": [f"{v:.3g}" if np.isfinite(v) else "—" for v in t.measured],
                       "Expected": [f"{v:.3g}" for v in t.expected],
                       "z-score": [f"{v:+.2f}" if np.isfinite(v) else "—" for v in t.z],
                       "Outside": np.where(t.outside, "Yes", "")})
    st.dataframe(show[["Marker", "Measured", "Expected", "Reference range", "z-score", "Outside"]],
                 hide_index=True, use_container_width=True, height=598)
    out = t.drop(columns="key").assign(deviation_score=d2, deviation_limit=thr, age=age, **cov)
    st.download_button("Download results (CSV)", out.to_csv(index=False).encode("utf-8-sig"), "pancreas_morphometry.csv")
with right:
    st.subheader("Position for age")
    key = st.selectbox("Marker", t.key, format_func=dict(zip(t.key, t.marker)).get)
    x = t.set_index("key").loc[key]
    ages = np.linspace(*nm.age_range, 100)
    mid, lo, hi = nm.curve(key, ages, **cov)
    fig, ax = plt.subplots(figsize=(5, 3.4))
    ax.fill_between(ages, lo, hi, color="#c9d8e8", label="Approx. 95% reference range")
    ax.plot(ages, mid, color="#1f4e79", label="Expected")
    if np.isfinite(x.measured):
        ax.plot(age, x.measured, "o", ms=9, color="#c0392b", label="This examination")
    ax.set(xlabel="Age (years)", ylabel=f"{x.marker}" + (f" ({x.unit})" if x.unit else ""))
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(fontsize=7, frameon=False)
    fig.tight_layout()
    st.pyplot(fig)
    with st.expander("How this z-score was calculated", expanded=True):
        mu, sd = (float(v[0]) for v in nm.expected(key, age, **cov))
        is_log = nm.markers[key]["log"]
        unit = f" {x.unit}" if x.unit else ""
        if not np.isfinite(x.measured):
            st.write("This marker could not be measured in this file.")
        else:
            y = np.log(x.measured) if is_log else x.measured
            st.markdown(
                f"1. **Expected value.** The reference model, fitted to {2830:,} examinations without a lesion, "
                f"predicts the value for a {age}-year-old {'woman' if sex == 'F' else 'man'} with this liver volume "
                f"({liver:,.0f} mL), contrast phase, slice thickness ({r['slice_mm']:.2f} mm), and study type: "
                f"**{x.expected:.3g}{unit}**.\n"
                f"2. **Expected spread.** For the same covariates, reference values typically lie within "
                f"**{x.low:.3g} – {x.high:.3g}{unit}** (approx. 95%).\n"
                f"3. **Measured value:** **{x.measured:.3g}{unit}**.\n"
                f"4. **z-score** = (measured − expected) / expected SD"
                + (" on the log scale, because volumes are skewed" if is_log else "")
                + f" = ({y:.3f} − {mu:.3f}) / {sd:.3f} = **{x.z:+.2f}**.")
            zz = np.linspace(-4, 4, 200)
            fig3, ax3 = plt.subplots(figsize=(5, 1.8))
            ax3.fill_between(zz, np.exp(-zz ** 2 / 2), color="#c9d8e8")
            ax3.fill_between(zz, np.exp(-zz ** 2 / 2), where=np.abs(zz) > 1.96, color="#e8c9c9")
            ax3.axvline(np.clip(x.z, -4, 4), color="#c0392b", lw=2)
            ax3.set(yticks=[], xlabel="z-score (reference examinations: mean 0, SD 1)")
            ax3.spines[["top", "right", "left"]].set_visible(False)
            fig3.tight_layout()
            st.pyplot(fig3)
            st.caption("Red areas: the 5% of reference examinations beyond ±1.96. The red line is this examination.")
    st.subheader("Segmentation check")
    from matplotlib.colors import ListedColormap
    from matplotlib.patches import Patch
    cols = ["white", "#bbbbbb", "#3b75af", "#ef8636", "#519e3e", "#f2c80f", "#c53a32"]
    names = ["", "Unassigned", "Head", "Body", "Tail", "Duct", "Lesion"]
    ix, iz = np.where(view)
    v = view[max(ix.min() - 3, 0):ix.max() + 4, max(iz.min() - 3, 0):iz.max() + 4]
    fig2, ax2 = plt.subplots(figsize=(5, 2.8))
    ax2.imshow(v.T, origin="lower", cmap=ListedColormap(cols), vmin=0, vmax=6, aspect=zooms[2] / zooms[0],
               interpolation="nearest")
    ax2.axis("off")
    ax2.legend(handles=[Patch(color=cols[i], label=names[i]) for i in np.unique(v) if i], fontsize=7, frameon=False,
               loc="center left", bbox_to_anchor=(1, 0.5))
    fig2.tight_layout()
    st.pyplot(fig2)
    st.caption("Projection along the second image axis. Check that the regions look right before using the results.")

if ct_up is not None and not demo:
    st.subheader("CT with segmentation")
    try:
        seg_v, ct_v, zv = load_view(raw, ".nii.gz" if name.endswith(".gz") else ".nii",
                                    ct_up.getvalue(), ".nii.gz" if ct_up.name.endswith(".gz") else ".nii")
    except Exception as e:
        st.error(f"The CT could not be shown: {e}")
        st.stop()
    from matplotlib.colors import ListedColormap
    codes = [(labels["pancreas_other"], "#bbbbbb", "Unassigned"), (labels["head"], "#3b75af", "Head"),
             (labels["body"], "#ef8636", "Body"), (labels["tail"], "#519e3e", "Tail"),
             (labels["duct"], "#f2c80f", "Duct"), (labels["lesion"], "#c53a32", "Lesion")]
    codes = [c for c in codes if c[0]]
    panc = np.isin(seg_v, [c[0] for c in codes])
    zs_with = np.where(panc.any(axis=(0, 1)))[0]
    if not len(zs_with):
        st.warning("No pancreas labels found for the CT view.")
        st.stop()
    best = int(panc.sum(axis=(0, 1)).argmax())
    c1, c2, c3 = st.columns([2, 1, 1])
    k = c1.slider("Axial slice", int(zs_with.min()), int(zs_with.max()), best)
    opacity = c2.slider("Mask opacity", 0.0, 1.0, 0.45)
    zoom = c3.checkbox("Zoom to the pancreas", value=True)
    win_lo, win_hi = 40 - 200, 40 + 200   # abdominal window, W400 / L40
    sl, ct_sl = seg_v[:, :, k], ct_v[:, :, k].astype(float)
    over = np.zeros(sl.shape, int)
    for i, (code, _, _) in enumerate(codes, 1):
        over[sl == code] = i
    figc, axc = plt.subplots(1, 2, figsize=(10, 5))
    for a, with_mask in zip(axc, (False, True)):
        a.imshow(ct_sl.T, cmap="gray", vmin=win_lo, vmax=win_hi, origin="lower", aspect=zv[1] / zv[0])
        if with_mask:
            a.imshow(np.ma.masked_equal(over, 0).T, cmap=ListedColormap([c[1] for c in codes]), vmin=1,
                     vmax=len(codes), alpha=opacity, origin="lower", aspect=zv[1] / zv[0], interpolation="nearest")
        a.invert_xaxis()    # radiological view: patient's right on the left of the screen
        if zoom:
            ix, iy = np.where(panc.any(axis=2))
            pad = 40
            a.set_xlim(min(ix.max() + pad, sl.shape[0] - 1), max(ix.min() - pad, 0))
            a.set_ylim(max(iy.min() - pad, 0), min(iy.max() + pad, sl.shape[1] - 1))
        a.axis("off")
    axc[0].set_title("CT (W400 / L40)", fontsize=9)
    axc[1].set_title("CT with segmentation", fontsize=9)
    from matplotlib.patches import Patch
    present = [c for i, c in enumerate(codes, 1) if (seg_v == c[0]).any()]
    axc[1].legend(handles=[Patch(color=c[1], label=c[2]) for c in present], fontsize=8, frameon=False,
                  loc="upper left", bbox_to_anchor=(1, 1))
    figc.tight_layout()
    st.pyplot(figc)
    inside = (seg_v != 0) & np.isin(seg_v, [labels[n] for n in ("head", "body", "tail", "pancreas_other") if labels[n]])
    st.caption(f"Slice {k}. Mean attenuation within the pancreatic parenchyma (all slices): "
               f"{ct_v[inside].mean():.0f} HU. Radiological view (patient's right on the left).")
