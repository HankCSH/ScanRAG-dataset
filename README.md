# Dataset for Scan-to-BIM object retrieval

**BIM objects, simulated laser scans, and similarity annotations**

This dataset pairs 160 building information modeling (BIM) objects with simulated terrestrial laser scanning (TLS) point clouds and manually annotated similarity, to support the retrieval of BIM objects from scans in the Scan-to-BIM process. It covers eight classes (beams, columns, doors, windows, chairs, tables, toilets and fire extinguishers; 20 per class) from the Vectorworks object library, the NBS National BIM Library and BIMobject.

- Data article: S.-H. Chen, F. Xue, *Dataset for Scan-to-BIM object retrieval: BIM objects, simulated laser scans, and similarity annotations*, Data in Brief (submitted)
- Research article: S.-H. Chen, F. Xue, *ScanRAG: Automated BIM retrieval and creation from point clouds via hybrid 3D similarity*, Automation in Construction (submitted)
- Dataset: S.-H. Chen, F. Xue, HKU DataHub, The University of Hong Kong, V1 (2026), https://doi.org/10.25442/hku.35240563; GitHub: https://github.com/HankCSH/ScanRAG-dataset

![Overview of the dataset](docs/thumbnail.png)
*Overview: for each object, the dataset provides the BIM mesh, a simulated point cloud, semantics and features, and the ground-truth match groups support graded relevance (example: Door_17).*

![The 160 BIM objects, 20 per class](docs/bim_objects.jpg)
*The 160 BIM objects: (a) beam (cross-sections), (b) column, (c) door, (d) window, (e) chair, (f) table, (g) toilet, (h) fire extinguisher. Numbers are object IDs.*

![Example point clouds](docs/pcd_examples.jpg)
*One point cloud per class from `pcd/`, shown in the simulation frame and coloured by height.*

## Summary

| Class | Placement | Scanner angles (°) | Points: mean (min–max) | With GT match | Match groups |
|---|---|---|---|---:|---:|
| Beam | Centroid at 3.0 m | 0, 90, 180, 270 | 28,932 (5,687–65,218) | 19 | 8 |
| Column | On floor | 0, 90, 180, 270 | 39,998 (30,723–53,093) | 19 | 8 |
| Door | In wall, on floor | 0, 180 | 26,608 (12,882–60,730) | 16 | 7 |
| Window | In wall | 135, 180, 225 | 8,230 (2,713–17,617) | 20 | 8 |
| Chair | On floor | 0, 90, 180, 270 | 9,611 (4,648–30,130) | 16 | 7 |
| Table | On floor | 0, 90, 180, 270 | 11,946 (3,172–23,697) | 20 | 9 |
| Toilet | On floor or wall-hung | 180 | 1,636 (687–3,243) | 20 | 8 |
| Fire extinguisher | On floor | 90, 180, 270 | 2,347 (381–8,520) | 17 | 7 |
| **All** | | | **16,163 (381–65,218)** | **147** | **62** |

Scanner angles are measured clockwise from +Y on a circle of 3.5 m radius. Sources: Vectorworks (128 objects), BIMobject (22), NBS (10).

## Folder structure

| Folder / file | Content |
|---|---|
| `objects/<ID>.json` | Index of each object: its class, name, size, source library, and the paths (or links) of its PCD, OBJ and semantics, its GT matches and match group |
| `pcd/<ID>.ply` | Synthetic PCD of each object |
| `obj/<ID>/` | Mesh of each object (OBJ, MTL and textures; millimeters, Z up) |
| `semantics/<ID>.json` | Attributes of each object exported from Vectorworks (138 objects; not for BIMobject objects) |
| `ground_truth/Similarity_GT.json` | GT matches of each object, grouped by class |
| `ground_truth/match_groups.csv` | Match group of each object (empty: no GT match) |
| `features/combined.csv` | One row per object: Utonia embedding (2,448), eigenvalue shape descriptor (3), z-elevation features (2) |
| `features/feature_groups.json` | Columns of each feature group |
| `docs/` | Figures of this README, including the dataset thumbnail (`thumbnail.png`) |
| `tls_configuration/` | HELIOS++ scanner and platform files, material file, survey template, scanner positions per class |
| `code/` | Scripts for scanning simulation, post-processing and feature extraction (see `code/README.md`) |
| `object_list.csv` | One row per object, the same information as `objects/` |
| `LICENSE`, `CITATION.cff` | Licences and citation metadata |

`<ID>` is `<Class>_<number>`, e.g. `Beam_0`.

### Objects from BIMobject

For the 22 objects from BIMobject (Chair_14–19, Extinguisher_0–15), `obj` and `semantics` in `objects/<ID>.json` are links to the object's page on bimobject.com, where the original object can be downloaded under BIMobject's terms of use; their mesh and semantics files are not included.

### How the point clouds were made

Each object was scanned with a simulated Riegl VZ-400 terrestrial laser scanner in HELIOS++, from one to four positions per class (see `tls_configuration/scanner_positions.csv`). The scans were merged, the host wall removed, the glass returns thinned to 2 %, and each point cloud aligned and downsampled to 1 cm.

![Simulated scans before post-processing](docs/simulated_scans.jpg)
*Simulated scans of one object per class before post-processing: top view (left; the unscanned circles mark the scanner positions) and perspective view (right).*

### PLY fields

| Element / property | Type | Description |
|---|---|---|
| `vertex`: `x`, `y`, `z` | float | Point coordinates (m) in the local frame of the object |
| `vertex`: `red`, `green`, `blue` | uchar | Gray value of the simulated return amplitude |
| `vertex`: `Label` | int | 3: glass; 8: other surfaces |
| `vertex`: `instance` | int | ID of the mesh part hit by the laser beam |
| `center`: `x`, `y`, `z` | double | Centroid **c** in the simulation frame (m) |
| `rotate`: `z` | double | Rotation θ about the Z axis (rad) |

Coordinates in the simulation frame (floor at Z = 0): `[X, Y, Z] = Rz(θ) · [x, y, z] + c`.

## Quick start

```python
import json
import numpy as np
import pandas as pd
from plyfile import PlyData

# Object index
obj = json.load(open("objects/Chair_15.json", encoding="utf-8"))

# Point cloud (local frame) and its transform to the simulation frame
ply = PlyData.read(obj["pcd"])
v = ply["vertex"]
xyz = np.c_[v["x"], v["y"], v["z"]]
c = np.array([ply["center"][k][0] for k in "xyz"])
theta = ply["rotate"]["z"][0]
Rz = np.array([[np.cos(theta), -np.sin(theta), 0],
               [np.sin(theta),  np.cos(theta), 0],
               [0, 0, 1]])
xyz_sim = xyz @ Rz.T + c          # floor at Z = 0

# Ground truth and features
gt = json.load(open("ground_truth/Similarity_GT.json", encoding="utf-8"))
print(gt["Chair"]["queries"]["Chair_15"]["matches"])        # ['Chair_16']
feats = pd.read_csv("features/combined.csv").set_index("id")
groups = json.load(open("features/feature_groups.json"))
emb = feats.loc["Chair_15", groups["embedding"]].to_numpy()  # 2,448-D
```

## Evaluating retrieval

Use each of the 147 objects with at least one GT match as a query against the other 159 objects (excluding the query itself). The annotation is symmetric and supports graded relevance:

| Relevance | Candidate |
|---|---|
| 2 | GT match of the query |
| 1 | Another object of the same class |
| 0 | Object of another class |

Rankings can then be evaluated with, e.g., nDCG@k, Recall@k, same-class precision@k and Hit@k. Objects without a GT match (empty list) serve only as candidates.

## Limitations

The point clouds are simulated: they include occlusion and sparse returns on glass, but not clutter, registration error or material-dependent noise, and their colours are gray values of the return amplitude rather than RGB. Each object is scanned in isolation, as if perfectly segmented, and doors and windows only in the closed state. The GT annotation uses one typological criterion per class and is binary within a class. Links to BIMobject may change over time.

## Licence

- Data: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
- Code (`code/`): MIT

See [`LICENSE`](LICENSE). Objects from BIMobject are not redistributed and remain subject to BIMobject's terms of use.

## Citation

If you use this dataset, please cite the dataset, the data article and the research article (see also [`CITATION.cff`](CITATION.cff)):

```bibtex
@misc{chen2026data,
  author    = {Chen, Sou-Han and Xue, Fan},
  title     = {Dataset for Scan-to-{BIM} object retrieval: {BIM} objects, simulated laser scans, and similarity annotations},
  publisher = {HKU DataHub, The University of Hong Kong},
  version   = {V1},
  year      = {2026},
  doi       = {10.25442/hku.35240563}
}

@article{chen2026dib,
  author  = {Chen, Sou-Han and Xue, Fan},
  title   = {Dataset for Scan-to-{BIM} object retrieval: {BIM} objects, simulated laser scans, and similarity annotations},
  journal = {Data in Brief},
  year    = {2026},
  note    = {Submitted}
}

@article{chen2026scanrag,
  author  = {Chen, Sou-Han and Xue, Fan},
  title   = {{ScanRAG}: Automated {BIM} retrieval and creation from point clouds via hybrid {3D} similarity},
  journal = {Automation in Construction},
  year    = {2026},
  note    = {Submitted}
}
```

## Contact

Sou-Han Chen (hankchen@connect.hku.hk), Department of Real Estate and Construction, The University of Hong Kong. Corresponding author: Fan Xue (xuef@hku.hk).
