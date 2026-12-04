"""Step 6a: object-level embedding from the Utonia point features (max-mean pooling).

Input : work/utonia_point_features/<ID>_utonia_embedding.pt   (N x 1224)
Output: work/features/utonia.csv   id, class, utonia__dim_0 ... utonia__dim_2447

The embedding concatenates the channel-wise maximum and mean of the point
features: e = [max_i h_i ; mean_i h_i] (2,448 dimensions).

Usage: python 6_utonia_object_embedding.py [--in-dir ...] [--out ...]
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from tqdm import tqdm

from common import FEATURE_WORK_DIR, POINT_FEATURES_DIR, class_of

FEAT_DIM = 1224
SUFFIX = "_utonia_embedding"


def object_embedding(point_feat):
    """(N, 1224) or (1224, N) point features -> (2448,) max-mean embedding."""
    f = torch.as_tensor(point_feat).float()
    if f.shape[1] != FEAT_DIM:
        f = f.T
    x = f.T.unsqueeze(0)                              # (1, 1224, N)
    return torch.cat([x.max(dim=-1).values[0], x.mean(dim=-1)[0]]).numpy().astype(np.float32)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--in-dir", type=Path, default=POINT_FEATURES_DIR)
    parser.add_argument("--out", type=Path, default=FEATURE_WORK_DIR / "utonia.csv")
    args = parser.parse_args()

    files = sorted(args.in_dir.glob(f"*{SUFFIX}.pt"))
    if not files:
        raise FileNotFoundError(f"No *{SUFFIX}.pt files in {args.in_dir}; run step 5 first")

    ids = [f.stem.replace(SUFFIX, "") for f in files]
    emb = np.stack([object_embedding(torch.load(f, map_location="cpu")) for f in tqdm(files, desc="Pooling")])
    df = pd.DataFrame(emb, columns=[f"utonia__dim_{i}" for i in range(emb.shape[1])])
    df.insert(0, "class", [class_of(i) for i in ids])
    df.insert(0, "id", ids)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(args.out, index=False)
    print(f"{len(df)} objects x {emb.shape[1]} dims -> {args.out}")


if __name__ == "__main__":
    main()
