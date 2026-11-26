"""Build both Heritage Short exports from the storyboard."""
import argparse
import importlib.util
import os
from pathlib import Path
import shutil
import subprocess
import sys

from radio_cut import ROOT, load_storyboard

OUTPUTS = ROOT / "outputs"


def run_stage(name, *options):
    print(f"\nBuilding {name.removesuffix('.py')}", flush=True)
    subprocess.run([sys.executable, str(ROOT / "pipeline" / name), *map(str, options)],
                   cwd=ROOT, check=True)


def generate_frames(basket):
    # S04 must exist before its walking group can be used as the S02 reference.
    for shot in ("s01", "s03", "s04", "s02", "s05", "s06", "s07", "s08"):
        options = ["--shot", shot]
        if shot in {"s01", "s07"}:
            options += ["--basket", basket]
        if shot == "s02":
            options += ["--continuity-reference", OUTPUTS / "keyframes/s04.png"]
        run_stage("keyframes.py", *options)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--approved", action="store_true",
                        help="Rebuild from the approved stills and radio cut without model calls.")
    parser.add_argument("--basket", type=Path, default=ROOT / "references/taee.jpg",
                        help="Basket reference photo for generating S01 and S07.")
    parser.add_argument("--format", choices=("horizontal", "vertical", "both"), default="both")
    args = parser.parse_args()

    board = load_storyboard()
    if shutil.which("ffmpeg") is None or importlib.util.find_spec("PIL") is None:
        raise SystemExit("Install FFmpeg and Pillow before building.")
    if args.approved:
        needed = [OUTPUTS / "radio-cut.mp4"]
        needed.extend(OUTPUTS / "keyframes" / f"{shot['id']}.png"
                      for shot in board["shots"][:-1])
        missing = [str(path.relative_to(ROOT)) for path in needed if not path.is_file()]
        if missing:
            raise SystemExit("Missing approved assets:\n" + "\n".join(missing))
    else:
        basket = args.basket.resolve()
        if not basket.is_file():
            raise SystemExit(f"Basket reference missing: {basket}. Use --basket to point to it.")
        missing = [name for name in ("GEMINI_API_KEY", "CLOUDFLARE_ACCOUNT_ID",
                                     "CLOUDFLARE_API_TOKEN") if not os.environ.get(name)]
        if missing:
            raise SystemExit("Load these local environment variables: " + ", ".join(missing))
        expected_shots = [f"s{number:02}" for number in range(1, 10)]
        if [shot["id"] for shot in board["shots"]] != expected_shots:
            raise SystemExit("This build expects the nine Heritage Short shots S01 through S09.")
        run_stage("radio_cut.py")
        generate_frames(basket)
    run_stage("assemble.py", "--format", args.format)


if __name__ == "__main__":
    main()
