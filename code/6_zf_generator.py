"""Step 6c: z-elevation features of each point cloud.

Input : pcd/<ID>.ply                (or --pcd-dir)
Output: work/features/z_elevation.csv   id, class, ZF__zc, ZF__zh

  ZF__zc  object-centre height Z_C: the mean Z in the simulation frame (floor
          at Z = 0), i.e. the Z of the centroid stored in the PLY header (m);
  ZF__zh  object height Z_H: the range between the 5th and 95th percentiles
          of Z (m).
For a point cloud without the header (e.g. a new scan), Z_C is the median Z.

Usage: python 6_zf_generator.py [--pcd-dir pcd] [--out ...]
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from common import FEATURE_WORK_DIR, PCD_DIR, class_of, read_pcd

Z_LOW_PCT, Z_HIGH_PCT = 5, 95


def z_features(points, header):
    z = points[:, 2]
    zh = float(np.percentile(z, Z_HIGH_PCT) - np.percentile(z, Z_LOW_PCT))
    zc = float(header["center"][2]) if "center" in header else float(np.median(z))
    return zc, zh


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--pcd-dir", type=Path, default=PCD_DIR)
    parser.add_argument("--out", type=Path, default=FEATURE_WORK_DIR / "z_elevation.csv")
    args = parser.parse_args()

    rows = []
    for path in sorted(args.pcd_dir.glob("*.ply")):
        points, header = read_pcd(path)
        rows.append([path.stem, class_of(path.stem), *z_features(points, header)])
    df = pd.DataFrame(rows, columns=["id", "class", "ZF__zc", "ZF__zh"])
    args.out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(args.out, index=False)
    print(f"{len(df)} objects -> {args.out}")


if __name__ == "__main__":
    main()
