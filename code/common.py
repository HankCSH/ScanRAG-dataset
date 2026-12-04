"""Shared paths and helpers for the dataset scripts.

All paths are relative to the repository root. Intermediate files (HELIOS++
output, merged scans, point-level embeddings) go to ``work/`` in the
repository, or to the folder given by the environment variable
``SCANRAG_WORK``.
"""
import json
import os
import re
from pathlib import Path

import numpy as np
from plyfile import PlyData

REPO = Path(__file__).resolve().parent.parent
WORK = Path(os.environ.get("SCANRAG_WORK", REPO / "work"))

# Released data
PCD_DIR = REPO / "pcd"
OBJ_DIR = REPO / "obj"
FEATURES_DIR = REPO / "features"
GT_FILE = REPO / "ground_truth" / "Similarity_GT.json"
TLS_DIR = REPO / "tls_configuration"

# Intermediate data (not part of the release)
HELIOS_DATA = WORK / "helios" / "data"          # sceneparts/, scenes/, surveys/, platforms.xml, scanners_tls.xml
HELIOS_OUTPUT = WORK / "helios" / "output"      # HELIOS++ output, one folder per object
MERGED_DIR = WORK / "merged"                    # <ID>/<ID>_AllScans.ply
POINT_FEATURES_DIR = WORK / "utonia_point_features"
FEATURE_WORK_DIR = WORK / "features"

CLASSES = ["Beam", "Column", "Door", "Window", "Chair", "Table", "Toilet", "Extinguisher"]
OBJECTS_PER_CLASS = 20

# Scanner positions per class (degrees, clockwise from +Y), see tls_configuration/scanner_positions.csv
SCANNER_ANGLES = {
    "Beam": [0, 90, 180, 270],
    "Column": [0, 90, 180, 270],
    "Door": [0, 180],
    "Window": [135, 180, 225],
    "Chair": [0, 90, 180, 270],
    "Table": [0, 90, 180, 270],
    "Toilet": [180],
    "Extinguisher": [90, 180, 270],
}


def object_ids(classes=None):
    """All object IDs, e.g. 'Beam_0', in class order."""
    return [f"{c}_{i}" for c in (classes or CLASSES) for i in range(OBJECTS_PER_CLASS)]


def class_of(object_id: str) -> str:
    """'Beam_0' -> 'Beam'."""
    name = object_id.split("_")[0]
    for c in CLASSES:
        if c.lower() == name.lower():
            return c
    return "Unknown"


def read_pcd(path):
    """Read a dataset PLY file.

    Returns (points, header) where points is an (N, 3) float64 array of the
    local coordinates and header holds 'center' (3,) and 'rotate' (float, rad)
    when the file has them.
    """
    ply = PlyData.read(str(path))
    v = ply["vertex"]
    points = np.column_stack([v["x"], v["y"], v["z"]]).astype(np.float64)
    header = {}
    names = [e.name for e in ply.elements]
    if "center" in names and "rotate" in names:
        c = ply["center"][0]
        header["center"] = np.array([c["x"], c["y"], c["z"]], dtype=np.float64)
        header["rotate"] = float(ply["rotate"][0]["z"])
    else:  # fall back to the JSON comment written with the points
        for comment in ply.comments + ply["vertex"].comments:
            m = re.match(r"conf\s*:\s*(\{.*\})", comment)
            if m:
                conf = json.loads(m.group(1))
                header["center"] = np.asarray(conf["center"], dtype=np.float64)
                header["rotate"] = float(conf["rot"])
    return points, header


def to_simulation_frame(points, header):
    """Rotate local coordinates by theta about Z and add the centroid (floor at Z = 0)."""
    t = header["rotate"]
    c, s = np.cos(t), np.sin(t)
    rot = np.array([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]])
    return points @ rot.T + header["center"]
