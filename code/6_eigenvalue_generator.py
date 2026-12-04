"""Step 6b: eigenvalue shape descriptor of each point cloud.

Input : pcd/<ID>.ply                (or --pcd-dir)
Output: work/features/eigenvalue.csv   id, class, D01__eigval_1_norm ... D01__eigval_3_norm

The descriptor is the three eigenvalues lambda_1 >= lambda_2 >= lambda_3 of the
sample covariance matrix of the points (computed by SVD of the centred
coordinates), normalised by their sum.

Usage: python 6_eigenvalue_generator.py [--pcd-dir pcd] [--out ...]
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from common import FEATURE_WORK_DIR, PCD_DIR, class_of, read_pcd

EPS = 1e-12
COLUMNS = ["D01__eigval_1_norm", "D01__eigval_2_norm", "D01__eigval_3_norm"]


def normalized_eigenvalues(points):
    centered = points - points.mean(axis=0, keepdims=True)
    s = np.linalg.svd(centered, compute_uv=False)
    eig = np.zeros(3)
    eig[:min(3, s.size)] = s[:3] ** 2 / max(len(points) - 1, 1)
    eig = np.clip(eig, 0.0, None)
    return eig / (eig.sum() + EPS)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--pcd-dir", type=Path, default=PCD_DIR)
    parser.add_argument("--out", type=Path, default=FEATURE_WORK_DIR / "eigenvalue.csv")
    args = parser.parse_args()

    rows = []
    for path in sorted(args.pcd_dir.glob("*.ply")):
        points, _ = read_pcd(path)
        rows.append([path.stem, class_of(path.stem), *normalized_eigenvalues(points)])
    df = pd.DataFrame(rows, columns=["id", "class", *COLUMNS])
    args.out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(args.out, index=False)
    print(f"{len(df)} objects -> {args.out}")


if __name__ == "__main__":
    main()
