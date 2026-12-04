# ScanRAG BIM object benchmark

Synthetic terrestrial laser scanning (TLS) point clouds, ground-truth similarity annotations and object-level features of 160 BIM objects in eight classes (beams, columns, doors, windows, chairs, tables, toilets and fire extinguishers; 20 per class), for evaluating BIM object retrieval from scans.

- Data article: S.-H. Chen, F. Xue, *[title]*, Data in Brief (TODO: DOI)
- Research article: S.-H. Chen, F. Xue, *ScanRAG: Automated BIM retrieval and creation from point clouds via hybrid 3D similarity*, Automation in Construction (TODO: DOI)
- Archived release: TODO: Zenodo DOI

![The 160 BIM objects, 20 per class](docs/bim_objects.jpg)
*The 160 BIM objects: (a) beam (cross-sections), (b) column, (c) door, (d) window, (e) chair, (f) table, (g) toilet, (h) fire extinguisher. Numbers are object IDs.*

![Example point clouds](docs/pcd_examples.jpg)
*One point cloud per class from `pcd/`, shown in the simulation frame and coloured by height.*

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
| `tls_configuration/` | HELIOS++ scanner and platform files, material file, survey template, scanner positions per class |
| `code/` | Scripts for scanning simulation, post-processing and feature extraction (see `code/README.md`) |
| `object_list.csv` | One row per object, the same information as `objects/` |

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

## Licence

TODO: data licence (e.g. CC BY 4.0) and code licence (e.g. MIT).

## Citation

See `CITATION.cff`.
