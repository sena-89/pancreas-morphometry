from pathlib import Path

import numpy as np
import pytest

from pancmorph import LabelMap, NormativeModel, load_labels, measure

EX = Path(__file__).resolve().parents[1] / "examples/synthetic_labels.nii.gz"
COV = dict(age=60, sex="F", liver_ml=1500, phase="Venous", slice_mm=2.0, study_type="abdomen / abdomen-pelvis")


def ball(r=10, sp=0.5):
    n = int(2 * r / sp) + 9
    x = (np.indices((n, n, n)) - n // 2) * sp
    d = np.sqrt((x ** 2).sum(0))
    lab = np.where(d < r, 19, 0)
    lab[(lab == 19) & (x[0] > 3)] = 20
    lab[(lab == 19) & (x[0] > -3)] = 18
    return lab, (sp, sp, sp), d


def test_sphere_geometry():
    lab, sp, _ = ball()
    m = measure(lab, sp).markers
    assert m["vol_whole"] == pytest.approx(4 / 3 * np.pi * 1.0, rel=0.02)   # 10 mm radius = 4.19 mL
    # marching cubes on an unsmoothed binary mask overestimates a sphere's area by about 8% (as in the study)
    assert 0.90 < m["sphericity"] < 0.95
    assert m["flatness"] == pytest.approx(1, abs=0.02)


def test_lesion_is_part_of_envelope():
    lab, sp, d = ball()
    a = measure(lab, sp)
    lab[d < 3] = 28
    b = measure(lab, sp)
    assert b.markers["vol_whole"] == pytest.approx(a.markers["vol_whole"])
    assert b.markers["edt_whole"] == pytest.approx(a.markers["edt_whole"])
    assert b.lesion_ml > 0 and b.parenchyma_ml < a.parenchyma_ml


def test_expected_value_gives_zero_z():
    nm = NormativeModel()
    rows, _, _ = nm.score({k: 1.0 for k in nm.markers}, **COV)
    rows, d2, _ = nm.score({r["key"]: r["expected"] for r in rows}, **COV)
    assert max(abs(r["z"]) for r in rows) < 1e-9 and d2 < 1e-9


def test_example_runs_end_to_end():
    r = measure(*load_labels(EX))
    assert r.duct_present and not r.warnings
    rows, d2, thr = NormativeModel().score(r.markers, 60, "F", r.liver_ml, "Venous", r.slice_mm, COV["study_type"])
    assert len(rows) == 16 and all(np.isfinite(x["z"]) for x in rows) and d2 > 0


@pytest.mark.parametrize("bad", [dict(age=12), dict(age=99), dict(phase="x"), dict(sex="U")])
def test_invalid_covariates(bad):
    with pytest.raises(ValueError):
        NormativeModel().score({}, **{**COV, **bad})


def test_missing_duct_and_bad_labels():
    lab, sp, _ = ball()
    r = measure(lab, sp)
    assert not r.duct_present and np.isnan(r.markers["duct"])
    with pytest.raises(ValueError):
        measure(np.zeros((9, 9, 9), int), sp)
    with pytest.raises(ValueError):
        LabelMap(head=1, body=1).validate()


def test_axis_order_does_not_change_results(tmp_path):
    """Files stored with slices on the first axis must give the same slice thickness and volume."""
    import nibabel as nib
    lab, _, _ = ball(sp=1.0)
    nib.save(nib.Nifti1Image(lab.astype(np.uint8), np.diag([1, 1, 3, 1.0])), tmp_path / "a.nii.gz")
    img = nib.load(tmp_path / "a.nii.gz").as_reoriented(np.array([[1, 1], [2, 1], [0, -1]]))
    nib.save(img, tmp_path / "b.nii.gz")
    a, b = (measure(*load_labels(tmp_path / f"{n}.nii.gz")) for n in "ab")
    assert a.slice_mm == b.slice_mm == 3
    assert b.markers["vol_whole"] == pytest.approx(a.markers["vol_whole"])
    assert b.markers["edt_whole"] == pytest.approx(a.markers["edt_whole"])


def test_warns_when_gland_is_cut_at_the_side():
    lab, sp, _ = ball()
    assert any("side edge" in w for w in measure(lab[:, 20:], sp).warnings)
