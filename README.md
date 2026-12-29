# Pancreas morphometry

Measures the size, thickness, and shape of the pancreas from a CT segmentation and compares them with the values expected for the patient's age, sex, liver volume, and scan characteristics.

**Research use only. This is not a medical device and must not be used for clinical diagnosis.**

![Interface with the synthetic example](examples/screenshot.png)

## Start the interface

1. Install Python 3.10 or later.
2. Download this repository.
3. Double-click `run_mac.command` (macOS) or `run_windows.bat` (Windows). The first start installs the requirements.

The interface opens in your browser but runs on your own computer. Segmentations are not uploaded anywhere. To try it, tick **Use the synthetic example**.

Manual start: `pip install -r requirements.txt`, then `streamlit run app.py`.

**Desktop window (macOS):** run `scripts/make_mac_app.sh` once. It creates `Pancreas Morphometry.app` in this folder, which opens the tool in its own window instead of the browser (it also installs `pywebview`). Because the app is not signed, macOS may block the first start: right-click the app and choose **Open**. Any other platform: `pip install pywebview`, then `python desktop.py`.

Optionally, load the CT image (NIfTI, same grid as the segmentation) to view the segmentation on the CT.

## What you need

- A **segmentation** in NIfTI format (`.nii` or `.nii.gz`) with separate labels for the pancreatic head, body, and tail. Duct, lesion, and liver labels are optional.
- Age (18–94 years), sex, contrast phase, and study type.
- Liver volume, used as a measure of body size. It is calculated if the liver is labeled; otherwise, enter it.

The default label numbers are those of `combined_labels.nii.gz` in [PanTS](https://github.com/MrGiovanni/PanTS): head 19, body 18, tail 20, unassigned pancreas 17, duct 21, lesion 28, liver 14. You can change them in the interface.

This version does not segment CT images.

## What you get

- 16 continuous markers: four volumes, four thickness (EDT) indices, duct caliber, five shape descriptors, and two volume fractions, plus whether a duct mask is present
- The expected value, approximate 95% reference range, and z-score of each marker
- A combined deviation score (Mahalanobis distance of 15 markers), compared with the 95th percentile of the reference group
- A CSV file with all results

Command line:

```
python -m pancmorph labels.nii.gz --age 64 --sex F --phase Venous --out report.csv
```

## How to read the results

- A z-score of +1 means one standard deviation above the value expected for a similar reference examination.
- With 16 markers, one or more values outside ±1.96 SD are common in reference glands.
- Most glands with a lesion fall within the combined reference range, so a result within range **does not exclude disease**.

## Reference group and limits

- The models were fitted to 2,830 CT examinations without a pancreatic lesion label from the public PanTS dataset. These were clinical examinations, not healthy volunteers.
- The reference range has not been validated externally.

## Contents

| Path | Purpose |
|---|---|
| `app.py` | Interface |
| `desktop.py` | Opens the interface in its own window |
| `pancmorph/` | Measurements, normative model, and command line |
| `pancmorph/normative_model.json` | Model coefficients; contains no patient-level data |
| `scripts/` | Code that fitted the model and created the synthetic example |
| `tests/` | Automated tests (`pip install pytest`, then `python -m pytest`) |

## License and citation

- Code: MIT License (`LICENSE`).
- Model coefficients (`pancmorph/normative_model.json`): estimated from PanTS; CC BY-NC-SA 4.0, non-commercial research use only, with attribution to PanTS (`MODEL_LICENSE.md`). No PanTS images, masks, or metadata are redistributed.

If you use this tool, please cite the PanTS dataset:

> Li W, Zhou X, Chen Q, Lin T, Bassi PRAS, Płotka S, Ćwikła JB, Chen X, Ye C, Zhu Z, Ding K, Li H, Wang K, Yang Y, Tang Y, Xu D, Yuille AL, Zhou Z. PanTS: The Pancreatic Tumor Segmentation Dataset. Advances in Neural Information Processing Systems (NeurIPS 2025), Datasets and Benchmarks Track; 2025. https://doi.org/10.48550/arXiv.2507.01291

The citation for the accompanying article will be added.
