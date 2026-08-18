"""Download the FluidR3 GM+GS SoundFont used for piano playback.

The file is ~150MB and MIT-licensed (Frank Wen, hosted on archive.org),
so it is not committed to git; run this script once per environment.
"""

from __future__ import annotations

import sys
import urllib.request
from pathlib import Path

SOUNDFONT_URL = "https://archive.org/download/fluidr3-gm-gs/FluidR3_GM_GS.sf2"
DEST_DIR = Path(__file__).resolve().parent.parent / "assets" / "soundfonts"
DEST_PATH = DEST_DIR / "FluidR3_GM_GS.sf2"


def download() -> Path:
    if DEST_PATH.exists():
        print(f"Already downloaded: {DEST_PATH}")
        return DEST_PATH

    DEST_DIR.mkdir(parents=True, exist_ok=True)
    print(f"Downloading {SOUNDFONT_URL} -> {DEST_PATH}")

    def _progress(block_num: int, block_size: int, total_size: int) -> None:
        downloaded = block_num * block_size
        pct = min(downloaded / total_size * 100, 100) if total_size > 0 else 0
        sys.stdout.write(f"\r{pct:5.1f}% ({downloaded / 1e6:.1f}MB)")
        sys.stdout.flush()

    tmp_path = DEST_PATH.with_suffix(".sf2.part")
    urllib.request.urlretrieve(SOUNDFONT_URL, tmp_path, reporthook=_progress)
    print()
    tmp_path.rename(DEST_PATH)
    print(f"Done: {DEST_PATH}")
    return DEST_PATH


if __name__ == "__main__":
    download()
