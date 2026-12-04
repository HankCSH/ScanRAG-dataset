"""Step 2: run HELIOS++ for each survey written by step 1.

Input : work/helios/data/surveys/<ID>.xml
Output: work/helios/output/<ID>/leg000_points.las, leg001_points.las, ...

HELIOS++ writes each run to <output>/<survey name>/<timestamp>/; this script
moves that folder to work/helios/output/<ID>/.

Usage: python 2_Helios_run_xml.py [--classes Door] [--helios helios]
"""
import argparse
import shutil
import subprocess
import time
from pathlib import Path

from common import CLASSES, HELIOS_DATA, HELIOS_OUTPUT, WORK

SURVEY_NAME = "BIM_Retrieval_Embedding"   # must match the survey name in step 1


def run_survey(survey: Path, helios_exe: str, raw_dir: Path):
    object_id = survey.stem
    target = HELIOS_OUTPUT / object_id
    if target.exists():
        print(f"{object_id}: output exists, skipped")
        return

    t_start = time.time()
    subprocess.run([helios_exe, survey.name, "--output", str(raw_dir), "--lasOutput"],
                   cwd=survey.parent, check=True)

    runs = [d for d in (raw_dir / SURVEY_NAME).iterdir()
            if d.is_dir() and d.stat().st_mtime >= t_start - 5]
    if not runs:
        raise RuntimeError(f"No HELIOS++ output found for {object_id}")
    latest = max(runs, key=lambda d: d.stat().st_mtime)
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(latest), str(target))
    print(f"{object_id}: {target}")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--classes", nargs="+", default=CLASSES, choices=CLASSES)
    parser.add_argument("--helios", default="helios", help="HELIOS++ executable")
    args = parser.parse_args()

    surveys = sorted(s for s in (HELIOS_DATA / "surveys").glob("*.xml")
                     if s.stem.split("_")[0] in args.classes)
    if not surveys:
        raise FileNotFoundError(f"No surveys in {HELIOS_DATA / 'surveys'}; run step 1 first")

    raw_dir = WORK / "helios" / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    for survey in surveys:
        run_survey(survey, args.helios, raw_dir)


if __name__ == "__main__":
    main()
