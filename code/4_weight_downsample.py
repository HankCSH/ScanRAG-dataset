"""Step 4: align each merged point cloud and downsample it to 1 cm.

Input : work/merged/<ID>/<ID>_AllScans.ply
Output: work/pcd/<ID>.ply            (same format as pcd/ in the repository)

For each object:
  1. downsample a copy to 5 cm (mean of each occupied voxel);
  2. estimate normals (radius 0.5 m, max. 50 neighbours), keep the points on
     near-vertical surfaces (|n_z| < sqrt(1 - 0.95^2)) and estimate their
     normals again;
  3. estimate the dominant horizontal direction theta: the rotation that
     brings the normal azimuths closest to multiples of 90 degrees, found with
     the DIRECT global optimizer of NLopt;
  4. centre the merged points at their centroid c, rotate them by -theta about
     Z, and downsample them to 1 cm by voxel-weighted averaging (coordinates:
     mean of the voxel, rounded to 1 mm; Label and instance: majority).
c and theta are stored in the PLY header (elements 'center' and 'rotate').

The objective of step 3 repeats every 90 degrees, so different versions of
Open3D or NLopt may return a theta that differs by a multiple of 90 degrees.
To reproduce the released point clouds exactly, use --released-rotation,
which reads theta from the PLY header of pcd/<ID>.ply.

Usage: python 4_weight_downsample.py [--classes Door] [--voxel 0.01] [--out work/pcd]
                                     [--released-rotation]
"""
import argparse
import json
from pathlib import Path

import nlopt
import numpy as np
import open3d as o3d
from plyfile import PlyData, PlyElement
from tqdm import tqdm

from common import CLASSES, MERGED_DIR, PCD_DIR, WORK, read_pcd

ORIENT_VOXEL_M = 0.05
NORMAL_RADIUS_M = 0.50
NORMAL_MAX_NN = 50
VERTICAL_THRESHOLD = 0.95


def voxel_groups(points_xyz, voxel):
    """Group points by voxel; groups are ordered by voxel (z, y, x) and keep the input order inside."""
    keys = np.floor_divide(points_xyz, voxel).astype(np.int32)
    order = np.lexsort((keys[:, 0], keys[:, 1], keys[:, 2]))
    sorted_keys = keys[order]
    starts = np.flatnonzero(np.any(np.diff(sorted_keys, axis=0) != 0, axis=1)) + 1
    return np.split(order, starts)


def downsample_mean(points, voxel):
    """Replace the points of each occupied voxel by their mean (all columns)."""
    return np.array([points[g].mean(axis=0) for g in voxel_groups(points[:, :3], voxel)])


def majority(values):
    vals, counts = np.unique(values, return_counts=True)
    return vals[np.argmax(counts)]


def read_merged(path):
    v = PlyData.read(str(path))["vertex"]
    names = v.data.dtype.names
    cols = [v["x"], v["y"], v["z"], v["red"], v["green"], v["blue"],
            v["Label"] if "Label" in names else np.zeros(len(v["x"])),
            v["instance"] if "instance" in names else np.zeros(len(v["x"]))]
    return np.column_stack(cols).astype(np.float64)


def estimate_rotation(points, work_dir, object_id):
    """Dominant horizontal direction (rad) from the normals of near-vertical surfaces."""
    coarse = downsample_mean(points[:, :6], ORIENT_VOXEL_M)
    vertex = np.empty(len(coarse), dtype=[("x", "f8"), ("y", "f8"), ("z", "f8"),
                                          ("red", "u1"), ("green", "u1"), ("blue", "u1")])
    for i, name in enumerate(vertex.dtype.names):
        vertex[name] = coarse[:, i]
    coarse_path = work_dir / f"{object_id}_5cm.ply"
    PlyData([PlyElement.describe(vertex, "vertex")], text=True).write(str(coarse_path))

    search = o3d.geometry.KDTreeSearchParamHybrid(radius=NORMAL_RADIUS_M, max_nn=NORMAL_MAX_NN)
    pcd = o3d.io.read_point_cloud(str(coarse_path))
    pcd.estimate_normals(search_param=search)
    nz = np.asarray(pcd.normals)[:, 2]
    limit = (1 - VERTICAL_THRESHOLD ** 2) ** 0.5
    vertical = (nz < limit) & (nz > -limit)

    pcd_v = o3d.geometry.PointCloud()
    pcd_v.points = o3d.utility.Vector3dVector(np.asarray(pcd.points)[vertical])
    pcd_v.colors = o3d.utility.Vector3dVector(np.asarray(pcd.colors)[vertical])
    pcd_v.estimate_normals(search_param=search)
    normals = np.asarray(pcd_v.normals)
    azimuth = np.arctan2(normals[:, 1], normals[:, 0])

    def fitness(x, grad):
        r = (azimuth - (x[0] - 0.5) * np.pi) * 2 / np.pi
        return float(np.sum(np.abs(r - np.round(r))))

    opt = nlopt.opt(nlopt.GN_DIRECT, 1)
    opt.set_lower_bounds(np.zeros(1))
    opt.set_upper_bounds(np.ones(1))
    opt.set_min_objective(fitness)
    opt.set_maxeval(2000)
    opt.set_xtol_rel(1e-6)
    x = opt.optimize(np.ones(1) / 2)
    return float((x[0] - 0.5) * np.pi)


def align_and_downsample(points, rot, voxel):
    """Centre at the centroid, rotate by -rot about Z, voxel-weighted downsampling."""
    center = points.mean(axis=0)[:3]
    pts = points.copy()
    pts[:, :3] -= center
    radius = np.sqrt(pts[:, 0] ** 2 + pts[:, 1] ** 2)
    azimuth = np.arctan2(pts[:, 1], pts[:, 0]) - rot
    pts[:, 0] = radius * np.cos(azimuth)
    pts[:, 1] = radius * np.sin(azimuth)

    out = []
    for g in voxel_groups(pts[:, :3], voxel):
        p = pts[g].mean(axis=0)
        p[:3] = np.round(p[:3], decimals=3)
        p[6] = majority(pts[g, 6])
        p[7] = majority(pts[g, 7])
        out.append(p)
    return np.array(out), center


def write_pcd(path, pts, center, rot):
    vertex = np.empty(len(pts), dtype=[("x", "f4"), ("y", "f4"), ("z", "f4"),
                                       ("red", "u1"), ("green", "u1"), ("blue", "u1"),
                                       ("Label", "i4"), ("instance", "i4")])
    vertex["x"], vertex["y"], vertex["z"] = pts[:, 0], pts[:, 1], pts[:, 2]
    vertex["red"], vertex["green"], vertex["blue"] = (pts[:, i].astype(np.uint8) for i in (3, 4, 5))
    vertex["Label"], vertex["instance"] = pts[:, 6].astype(np.int32), pts[:, 7].astype(np.int32)
    conf = json.dumps({"rot": rot, "center": [float(c) for c in center]}, separators=(",", ":"))
    cent = np.array([tuple(center)], dtype=[("x", "f8"), ("y", "f8"), ("z", "f8")])
    rotate = np.array([(0.0, 0.0, rot)], dtype=[("x", "f8"), ("y", "f8"), ("z", "f8")])
    path.parent.mkdir(parents=True, exist_ok=True)
    PlyData([PlyElement.describe(vertex, "vertex", comments=["conf : " + conf]),
             PlyElement.describe(cent, "center", comments=["Centroid in the simulation frame (m)"]),
             PlyElement.describe(rotate, "rotate", comments=["Rotation about Z (rad)"])]).write(str(path))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--classes", nargs="+", default=CLASSES, choices=CLASSES)
    parser.add_argument("--voxel", type=float, default=0.01, help="voxel size in metres (default 0.01)")
    parser.add_argument("--out", type=Path, default=WORK / "pcd")
    parser.add_argument("--released-rotation", action="store_true",
                        help="use theta stored in pcd/<ID>.ply instead of estimating it")
    args = parser.parse_args()

    work_dir = WORK / "orientation"
    work_dir.mkdir(parents=True, exist_ok=True)
    files = sorted(f for f in MERGED_DIR.glob("*/*_AllScans.ply") if f.name.split("_")[0] in args.classes)
    if not files:
        raise FileNotFoundError(f"No merged scans in {MERGED_DIR}; run step 3 first")

    for f in tqdm(files, desc="Aligning and downsampling"):
        object_id = f.name.replace("_AllScans.ply", "")
        points = read_merged(f)
        if args.released_rotation:
            rot = read_pcd(PCD_DIR / f"{object_id}.ply")[1]["rotate"]
        else:
            rot = estimate_rotation(points, work_dir, object_id)
        pts, center = align_and_downsample(points, rot, args.voxel)
        write_pcd(args.out / f"{object_id}.ply", pts, center, rot)


if __name__ == "__main__":
    main()
