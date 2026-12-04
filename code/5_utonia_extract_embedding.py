"""Step 5: point-level features with the pretrained Utonia encoder (GPU).

Input : pcd/<ID>.ply                                   (or --pcd-dir)
Output: work/utonia_point_features/<ID>_utonia_embedding.pt   (N x 1224 tensor)

Requires the official Utonia implementation (https://github.com/Pointcept/Utonia)
and a CUDA GPU. The pretrained weights are downloaded from the Hugging Face
repository Pointcept/Utonia. The encoder is used as a frozen feature extractor
with its default transform; the features of the two coarsest decoding levels
are concatenated and mapped back to every input point.

Usage: python 5_utonia_extract_embedding.py [--pcd-dir pcd] [--out-dir work/utonia_point_features]
"""
import argparse
from pathlib import Path

import numpy as np
import open3d as o3d
import torch
import utonia
from tqdm import tqdm

from common import PCD_DIR, POINT_FEATURES_DIR


def load_point(path):
    """PLY -> Utonia point dict (coordinates, colours, normals)."""
    pcd = o3d.io.read_point_cloud(str(path))
    coord = np.asarray(pcd.points, dtype=np.float32)
    color = np.asarray(pcd.colors, dtype=np.float32) if pcd.has_colors() else np.zeros_like(coord)
    normal = np.asarray(pcd.normals, dtype=np.float32) if pcd.has_normals() else np.zeros_like(coord)
    return {"coord": coord, "color": color, "normal": normal}


@torch.no_grad()
def point_features(model, transform, path):
    point = transform(load_point(path))
    for k, v in point.items():
        if isinstance(v, torch.Tensor):
            point[k] = v.cuda(non_blocking=True)
    point = model(point)

    # concatenate the features of the two coarsest levels, then map back to the input resolution
    for _ in range(2):
        parent, inverse = point.pop("pooling_parent"), point.pop("pooling_inverse")
        parent.feat = torch.cat([parent.feat, point.feat[inverse]], dim=-1)
        point = parent
    while "pooling_parent" in point.keys():
        parent, inverse = point.pop("pooling_parent"), point.pop("pooling_inverse")
        parent.feat = point.feat[inverse]
        point = parent
    return point.feat[point.inverse].cpu()          # (N, 1224)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--pcd-dir", type=Path, default=PCD_DIR)
    parser.add_argument("--out-dir", type=Path, default=POINT_FEATURES_DIR)
    args = parser.parse_args()

    transform = utonia.transform.default(scale=1.0, apply_z_positive=True, normalize_coord=False)
    model = utonia.model.load("utonia", repo_id="Pointcept/Utonia").cuda().eval()

    args.out_dir.mkdir(parents=True, exist_ok=True)
    for path in tqdm(sorted(args.pcd_dir.glob("*.ply")), desc="Utonia"):
        torch.save(point_features(model, transform, path),
                   args.out_dir / f"{path.stem}_utonia_embedding.pt")


if __name__ == "__main__":
    main()
