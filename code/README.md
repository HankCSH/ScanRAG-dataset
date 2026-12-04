# Code

Scripts that generate the point clouds and features of this dataset. Run them
from this folder. Paths are set in `common.py` relative to the repository;
intermediate files are written to `work/` in the repository (or to the folder
given by the environment variable `SCANRAG_WORK`) and are not part of the
release.

## Requirements

Python 3.10, `pip install -r requirements.txt`, and
- [HELIOS++](https://github.com/3dgeo-heidelberg/helios) for steps 1–2;
- [Utonia](https://github.com/Pointcept/Utonia) and a CUDA GPU for step 5;
- Vectorworks 2026 and Blender with the
  [Blender2Helios](https://github.com/neumicha/Blender2Helios) add-on to prepare the
  input of step 1.

## Pipeline

| Step | Script | Input → output |
|---|---|---|
| 0 | `vw_export_object_metadata.py` | Run inside Vectorworks: attributes of the selected objects → `<ID>.json` (`semantics/`) |
| 1 | `1_Helios_generate_xml.py` | Blender2Helios scene parts in `work/helios/data/sceneparts/` → HELIOS++ scene and survey XML per object |
| 2 | `2_Helios_run_xml.py` | Surveys → simulated scans `work/helios/output/<ID>/legXXX_points.las` |
| 3 | `3_Combine_Helios_scan_BIM_PCD.py` | Scans → merged scan without wall points, glass thinned to 2 % (`work/merged/`) |
| 4 | `4_weight_downsample.py` | Merged scan → aligned 1 cm point cloud (`work/pcd/`, same format as `pcd/`) |
| 5 | `5_utonia_extract_embedding.py` | `pcd/` → Utonia point features (`work/utonia_point_features/`) |
| 6 | `6_utonia_object_embedding.py` | Point features → 2,448-D max-mean embedding |
| 6 | `6_eigenvalue_generator.py` | `pcd/` → eigenvalue shape descriptor |
| 6 | `6_zf_generator.py` | `pcd/` → z-elevation features |
| 7 | `7_combined_feature_generator.py` | The three feature groups → `combined.csv`, `feature_groups.json` (format of `features/`) |

Steps 5–7 also accept other point clouds, e.g. your own segmented scans
(`--pcd-dir`), to compare them with the dataset in the same feature space.

## Reproducing the released files

- Steps 6–7 reproduce `features/` from `pcd/` and the Utonia point features
  (within the 9 significant digits stored in `combined.csv`).
- Step 4 estimates the rotation θ with a 1-D global optimizer whose objective
  repeats every 90°, so other versions of Open3D or NLopt may return θ rotated by
  a multiple of 90°. `python 4_weight_downsample.py --released-rotation` reads θ
  from `pcd/<ID>.ply` and reproduces the released point clouds exactly.
- The glass thinning of step 3 is random with a fixed seed (42), so its result
  depends on the order in which the objects are processed (sorted by ID).
