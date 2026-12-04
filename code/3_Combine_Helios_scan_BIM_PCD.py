"""Step 3: merge the simulated scans of each object.

Input : work/helios/output/<ID>/legXXX_points.las
Output: work/merged/<ID>/<ID>_AllScans.ply

For each object, all scans are merged and
  * points on the host wall (HELIOS++ classification 1) are removed;
  * points on glass (classification 3) are randomly thinned, keeping 2 %;
  * the return amplitude is mapped to a gray value (R = G = B) between its
    2nd and 98th percentiles over all objects.
The PLY fields are x, y, z, red, green, blue, Label (classification) and
instance (HELIOS++ hitObjectId).

Usage: python 3_Combine_Helios_scan_BIM_PCD.py [--classes Door]
"""
import argparse

import laspy
import numpy as np
from plyfile import PlyData, PlyElement
from tqdm import tqdm

from common import CLASSES, HELIOS_OUTPUT, MERGED_DIR

WALL_CLASS = 1
GLASS_CLASS = 3
GLASS_KEEP_RATE = 0.02
SEED = 42
MAX_LEGS = 16


def load_scan(path, rng):
    """Read one LAS scan; drop wall points and thin glass points."""
    las = laspy.read(path)
    cls = np.asarray(las["classification"])
    keep = cls != WALL_CLASS

    glass_idx = np.where((cls == GLASS_CLASS) & keep)[0]
    if glass_idx.size:
        keep_glass = rng.random(glass_idx.shape[0]) < GLASS_KEEP_RATE
        keep[cls == GLASS_CLASS] = False
        keep[glass_idx[keep_glass]] = True

    points = np.vstack((las.x, las.y, las.z)).T[keep].astype(np.float32)
    return (points,
            np.asarray(las["heliosAmplitude"])[keep],
            cls[keep].astype(np.int32),
            np.asarray(las["hitObjectId"])[keep].astype(np.int32))


def scan_files(object_dir):
    files = [object_dir / f"leg{i:03d}_points.las" for i in range(MAX_LEGS)]
    return [f for f in files if f.exists()]


def amplitude_range(object_dirs):
    """2nd and 98th percentiles of the amplitude over all objects."""
    rng = np.random.default_rng(SEED)
    amps = [load_scan(f, rng)[1] for d in tqdm(object_dirs, desc="Amplitude range") for f in scan_files(d)]
    amps = np.concatenate([a for a in amps if a.size])
    return float(np.percentile(amps, 2.0)), float(np.percentile(amps, 98.0))


def amplitude_to_gray(amp, a_min, a_max):
    norm = (np.clip(amp, a_min, a_max) - a_min) / (a_max - a_min) if a_max > a_min else np.zeros_like(amp)
    gray = (norm * 255.0).astype(np.uint8)
    return np.stack([gray, gray, gray], axis=1)


def write_ply(path, points, colors, labels, instances):
    vertex = np.empty(len(points), dtype=[("x", "f4"), ("y", "f4"), ("z", "f4"),
                                          ("red", "u1"), ("green", "u1"), ("blue", "u1"),
                                          ("Label", "i4"), ("instance", "i4")])
    vertex["x"], vertex["y"], vertex["z"] = points.T
    vertex["red"], vertex["green"], vertex["blue"] = colors.T
    vertex["Label"], vertex["instance"] = labels, instances
    path.parent.mkdir(parents=True, exist_ok=True)
    PlyData([PlyElement.describe(vertex, "vertex", comments=["vertices"])], text=True).write(str(path))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--classes", nargs="+", default=CLASSES, choices=CLASSES)
    args = parser.parse_args()

    object_dirs = sorted(d for d in HELIOS_OUTPUT.iterdir()
                         if d.is_dir() and d.name.split("_")[0] in args.classes)
    if not object_dirs:
        raise FileNotFoundError(f"No HELIOS++ output in {HELIOS_OUTPUT}; run step 2 first")

    a_min, a_max = amplitude_range(object_dirs)
    print(f"Amplitude range (2nd-98th percentile): {a_min:.3f} to {a_max:.3f}")

    rng = np.random.default_rng(SEED)
    for d in tqdm(object_dirs, desc="Merging"):
        scans = [load_scan(f, rng) for f in scan_files(d)]
        scans = [s for s in scans if s[0].size]
        if not scans:
            continue
        points, amp, labels, inst = (np.concatenate([s[i] for s in scans]) for i in range(4))
        write_ply(MERGED_DIR / d.name / f"{d.name}_AllScans.ply",
                  points, amplitude_to_gray(amp, a_min, a_max), labels, inst)


if __name__ == "__main__":
    main()
