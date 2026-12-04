"""Step 7: combine the three feature groups into one table.

Input : work/features/utonia.csv, eigenvalue.csv, z_elevation.csv
Output: work/features/combined.csv          id, class, utonia__*, D01__*, ZF__*
        work/features/feature_groups.json   columns of each feature group

The released files features/combined.csv and features/feature_groups.json have
this format. Features are stored raw (not scaled).

Usage: python 7_combined_feature_generator.py [--dir work/features]
"""
import argparse
import json
from pathlib import Path

import pandas as pd

from common import FEATURE_WORK_DIR

GROUPS = {                       # group name -> (input file, column prefix)
    "embedding": ("utonia.csv", "utonia__"),
    "eigenvalue_descriptor": ("eigenvalue.csv", "D01__"),
    "z_elevation": ("z_elevation.csv", "ZF__"),
}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dir", type=Path, default=FEATURE_WORK_DIR)
    args = parser.parse_args()

    merged, columns = None, {}
    for group, (fname, prefix) in GROUPS.items():
        df = pd.read_csv(args.dir / fname)
        columns[group] = [c for c in df.columns if c.startswith(prefix)]
        merged = df if merged is None else merged.merge(df.drop(columns="class"), on="id", how="inner")
        print(f"{group:>22}: {len(df)} objects x {len(columns[group])} dims")

    merged = merged.sort_values("id", kind="stable")
    merged.to_csv(args.dir / "combined.csv", index=False)
    (args.dir / "feature_groups.json").write_text(json.dumps(columns, indent=1))
    print(f"{len(merged)} objects -> {args.dir / 'combined.csv'}")


if __name__ == "__main__":
    main()
