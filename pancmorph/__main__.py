"""Command line: python -m pancmorph labels.nii.gz --age 64 --sex F --phase Venous --out report.csv"""
import argparse
import csv
import sys

from . import NormativeModel, load_labels, measure


def main():
    nm = NormativeModel()
    p = argparse.ArgumentParser(prog="pancmorph", description="Pancreatic morphometry and z-scores (research use only)")
    p.add_argument("segmentation")
    p.add_argument("--age", type=float, required=True)
    p.add_argument("--sex", choices=["F", "M"], required=True)
    p.add_argument("--phase", choices=nm.phases, required=True)
    p.add_argument("--study-type", choices=nm.study_types, default="abdomen / abdomen-pelvis")
    p.add_argument("--liver-ml", type=float, help="liver volume, if the liver is not in the segmentation")
    p.add_argument("--out", help="CSV file to write")
    a = p.parse_args()
    try:
        r = measure(*load_labels(a.segmentation))
        liver = a.liver_ml or r.liver_ml
        if liver is None:
            raise ValueError("Liver volume is needed: include a liver label or use --liver-ml.")
        rows, d2, thr = nm.score(r.markers, a.age, a.sex, liver, a.phase, r.slice_mm, a.study_type)
    except ValueError as e:
        sys.exit(f"Error: {e}")
    for w in r.warnings:
        print("Warning:", w)
    for x in rows:
        print(f"{x['marker']:<26}{x['measured']:>10.3f} {x['unit']:<5} expected {x['expected']:>8.3f}   z {x['z']:+.2f}")
    print(f"Duct mask: {'present' if r.duct_present else 'absent'}")
    print("Deviation score: " + ("not available" if d2 is None else f"{d2:.2f} (reference 95th percentile {thr:.2f})"))
    if a.out:
        with open(a.out, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, rows[0].keys()); w.writeheader(); w.writerows(rows)


if __name__ == "__main__":
    main()
